# Dynamo expression input

## Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Giải thích **DynamoDB expression** là gì, những điểm nó có thể nhận **cú pháp do client điều khiển** và vì sao đây là một dạng rủi ro **NoSQL injection**.
- Phân biệt `KeyConditionExpression`, `FilterExpression`, `ConditionExpression`, `UpdateExpression` và `ProjectionExpression` cùng tác động bảo mật của từng loại.
- Sử dụng `ExpressionAttributeNames` và `ExpressionAttributeValues` đúng vai trò: **tên thuộc tính được tham chiếu** và **giá trị được truyền riêng**, không lẫn với toàn bộ nội dung expression.
- Xây bộ lọc động từ **allowlist field/operator**, kiểm tra kiểu/độ dài/số điều kiện và **không ghép raw expression** từ HTTP, file, job hay AI.
- Hiểu giới hạn của parameterization: **không tự giải quyết phân quyền**, không thay thế chính sách trên từng thuộc tính, không bảo đảm một query rẻ hoặc an toàn về nghiệp vụ.
- Thiết kế kiểm thử cho injection, kiểm soát tenant, kiểm tra cập nhật có điều kiện, phân trang và các sink dữ liệu về sau.

Bài thuộc chương **NoSQL injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trọng tâm là cú pháp biểu thức của **Amazon DynamoDB**, không phải MongoDB query operators hay SQL thông thường. Nguyên tắc chung của module vẫn là: không để dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; phương pháp cụ thể phải phù hợp bộ diễn giải đang sử dụng.

## 1. DynamoDB expression là gì?

DynamoDB là cơ sở dữ liệu NoSQL dạng key-value/document. Trong nhiều thao tác, ứng dụng truyền cho DynamoDB một **expression string** mô tả cách đọc, lọc, điều kiện ghi, cập nhật hoặc chọn thuộc tính.

Ví dụ:

~~~js
const command = new QueryCommand({
  TableName: "Orders",
  KeyConditionExpression: "#pk = :pk AND begins_with(#sk, :prefix)",
  ExpressionAttributeNames: {
    "#pk": "PK",
    "#sk": "SK"
  },
  ExpressionAttributeValues: {
    ":pk": "TENANT#t-001",
    ":prefix": "ORDER#"
  }
});
~~~

Trong câu lệnh này:

- `KeyConditionExpression` là **cú pháp điều kiện khóa**, chẳng hạn `=`, `AND`, `begins_with`.
- `#pk` và `#sk` là **placeholder cho tên thuộc tính**.
- `:pk` và `:prefix` là **placeholder cho giá trị**.
- `ExpressionAttributeNames` và `ExpressionAttributeValues` là những cấu trúc đi kèm giúp tách tên/giá trị khỏi nội dung expression theo khả năng của DynamoDB.
- `TableName` là một lựa chọn tài nguyên riêng, **không được bảo vệ chỉ bằng expression placeholders**.

DynamoDB sử dụng một **ngôn ngữ biểu thức** của riêng nó. Nếu một phần expression string được tạo bằng cách ghép đầu vào không tin cậy, ứng dụng có thể để người gọi thay đổi ý nghĩa thao tác ngoài ý định. Đây là điều cần kiểm tra khi phòng tránh NoSQL injection.

**Không đánh đồng:** JSON request hợp lệ, code dùng AWS SDK hoặc thao tác qua một dịch vụ NoSQL **không mặc nhiên đồng nghĩa không thể có injection**.

## 2. Năm loại expression cần phân biệt

| Thành phần | Thường dùng trong thao tác | Tác dụng | Câu hỏi bảo mật |
| --- | --- | --- | --- |
| `KeyConditionExpression` | `Query` | Chọn phân vùng khóa và, nếu có, điều kiện sort key | Partition key có được xác định từ tenant/ngữ cảnh đã xác minh không? |
| `FilterExpression` | `Query`, `Scan` | Lọc item sau giai đoạn đọc ban đầu | Có cho client điều khiển predicate không? Có lầm filter là giới hạn quyền/chi phí không? |
| `ConditionExpression` | `PutItem`, `UpdateItem`, `DeleteItem` và thao tác tương ứng | Chỉ cho phép ghi nếu điều kiện đúng | Điều kiện phiên bản/quyền/trạng thái có bị bỏ qua hoặc thay đổi không? |
| `UpdateExpression` | `UpdateItem` | Mô tả thay đổi thuộc tính: `SET`, `REMOVE`, `ADD`, `DELETE` | Có cho phép cập nhật những trường không được cấp quyền không? |
| `ProjectionExpression` | `GetItem`, `Query`, `Scan` | Chọn thuộc tính trả về | Có để client yêu cầu thuộc tính nội bộ hoặc thông tin nhạy cảm không? |

Một số expression khác như `ProjectionExpression` hoặc điều kiện trong batch/transaction có cách dùng và giới hạn riêng. Cần đối chiếu tài liệu của thao tác SDK đang gọi. Mỗi expression có **ngữ pháp hợp lệ khác nhau**: một operator được phép trong filter chưa chắc được phép trong key condition.

### Key condition khác filter thế nào?

Với bảng dùng partition key `PK` và sort key `SK`:

~~~text
KeyConditionExpression: PK = tenantKey AND begins_with(SK, "ORDER#")
    → xác định các item theo key phù hợp trước khi lọc

FilterExpression: status = "PAID"
    → loại item không khớp sau bước đọc

ProjectionExpression: id, status, total
    → chọn thuộc tính có trong kết quả trả về
~~~

Đây là sự khác biệt quan trọng về **phạm vi đọc, chi phí và quyền**. Không nên dựa vào `FilterExpression` để thay thế điều kiện khóa hạn chế tenant, và không mặc định nó giảm chi phí đọc.

## 3. Threat model: dữ liệu trở thành expression syntax

Tưởng tượng API tìm đơn hàng nhận body:

~~~json
{
  "status": "PAID",
  "sort": "newest"
}
~~~

Ứng dụng muốn áp một điều kiện `status = :status`. Sai lầm là cho client gửi nguyên một đoạn biểu thức:

~~~json
{
  "filterExpression": "attribute_exists(#internalFlag) OR #status = :s"
}
~~~

Nếu backend chấp nhận nguyên chuỗi này, client có thể quyết định **toán tử, thuộc tính, thứ tự ưu tiên và điều kiện lọc**. Dù câu lệnh cuối cùng có thể bị từ chối do cú pháp/placeholder, cách thiết kế đã trao nhầm quyền điều khiển ngôn ngữ truy vấn.

~~~mermaid
flowchart TD
    A["HTTP / webhook / file / AI output"] --> B["Schema & allowlist phía server"]
    B --> C["Tạo expression text từ mảnh mã cố định"]
    B --> N["Tên thuộc tính từ tập được phép"]
    B --> V["Giá trị theo kiểu vào :placeholders"]
    C --> D["AWS SDK DynamoDB command"]
    N --> D
    V --> D
    P["Tenant / principal đã xác minh"] --> D
    D --> E[("DynamoDB")]
    A -. "Không truyền raw expression" .-> X["Expression string tùy ý"]
    X -. "Đường nguy hiểm cần loại bỏ" .-> D
~~~

Để review, hãy truy dấu từng byte có thể thay đổi của `*Expression`: nó đến từ **hằng số server** hay từ input ngoài? Trong trường hợp tên thuộc tính do client chọn, nó đã qua allowlist **và** kiểm tra quyền xem/sửa thuộc tính đó chưa?

## 4. Anti-pattern: nối input vào expression string

Đoạn code cố ý không an toàn:

~~~js
// KHÔNG AN TOÀN: client chọn một mảnh expression.
const filter = req.body.filterExpression;

const command = new ScanCommand({
  TableName: "Orders",
  FilterExpression: filter
});

const result = await ddb.send(command);
~~~

Một dạng khác nguy hiểm không kém:

~~~js
// KHÔNG AN TOÀN: field/op/value đều được nối thành cú pháp.
const { field, operator, value } = req.body;

const expression =
  field + " " + operator + " '" + value + "'";

await ddb.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: expression
}));
~~~

Ở DynamoDB, dấu nháy thủ công như ví dụ trên còn có thể không phù hợp cú pháp expression của thao tác cụ thể. Vấn đề nền tảng vẫn là **đầu vào được dùng để tự tạo ngôn ngữ truy vấn**.

Ngay cả khi ứng dụng đã bind value, vẫn có nguy cơ qua field/operator:

~~~js
// VẪN SAI: bind value nhưng field/operator là raw syntax.
const expression =
  req.body.field + " " + req.body.operator + " :v";

await ddb.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: expression,
  ExpressionAttributeValues: { ":v": req.body.value }
}));
~~~

Các placeholder không tự “rửa sạch” toàn bộ expression. Chúng chỉ tách những thành phần nằm ở **đúng vị trí được tham chiếu bằng placeholder**.

## 5. ExpressionAttributeNames và ExpressionAttributeValues

### 5.1. ExpressionAttributeNames dùng để làm gì?

DynamoDB hỗ trợ placeholder dạng `#name` cho tên thuộc tính, hữu ích khi:

- Tên thuộc tính trùng từ được dành riêng trong ngôn ngữ expression.
- Tên thuộc tính có ký tự đặc biệt hoặc dấu chấm cần được coi là **một segment tên**, không phải đường dẫn lồng.
- Ứng dụng cần ánh xạ nhiều tham chiếu đến cùng một tên.
- Tên thuộc tính do server chọn qua một bảng ánh xạ.

~~~js
const input = {
  FilterExpression: "#s = :expected",
  ExpressionAttributeNames: {
    "#s": "status"
  },
  ExpressionAttributeValues: {
    ":expected": "PAID"
  }
};
~~~

`#s` biểu thị **tên thuộc tính**, không phải một toán tử hoặc đoạn expression. Tuy nhiên, nếu server cho client chọn *bất kỳ* tên thuộc tính nào để đưa vào `"#s"`, ứng dụng vẫn có thể cho phép lọc/đọc trường ngoài hợp đồng.

**Quote/alias không thay thế authorization và allowlist.** Ví dụ cho một người dùng không đủ quyền yêu cầu `internalRiskScore` dưới dạng attribute name alias vẫn là vấn đề dù không phá cú pháp parser.

### 5.2. ExpressionAttributeValues dùng để làm gì?

Placeholder dạng `:value` đại diện cho **giá trị thuộc tính** trong expression.

~~~js
const input = {
  KeyConditionExpression: "#pk = :pk",
  ExpressionAttributeNames: { "#pk": "PK" },
  ExpressionAttributeValues: { ":pk": "TENANT#t-001" }
};
~~~

Không cần đưa một giá trị chuỗi vào `KeyConditionExpression` bằng nối chuỗi. Khi dùng `DynamoDBDocumentClient`, SDK chuyển các kiểu JavaScript tương ứng sang DynamoDB AttributeValue theo cấu hình marshalling. Với **low-level DynamoDBClient**, cần truyền AttributeValue được gắn kiểu, như `{ S: "..." }` hoặc `{ N: "123" }`.

**Giới hạn quan trọng:** `ExpressionAttributeValues` không phải chỗ để truyền tên bảng, tên thuộc tính, phần operator `AND/OR`, hàm `begins_with` hay mảnh `UpdateExpression`.

### 5.3. Đường dẫn thuộc tính lồng nhau

Một tên như `profile.city` có thể mang nghĩa **đường dẫn map nested** trong expression. Nếu muốn tham chiếu hai segment, cần tạo alias cho mỗi segment:

~~~js
const input = {
  FilterExpression: "#profile.#city = :city",
  ExpressionAttributeNames: {
    "#profile": "profile",
    "#city": "city"
  },
  ExpressionAttributeValues: {
    ":city": "Hanoi"
  }
};
~~~

Đừng để client gửi nguyên raw document path. Hợp đồng cần định nghĩa rõ path nào được phép và từng segment thuộc tính được hiểu ra sao. Việc escape hoặc alias một segment không tự cấp phép truy cập mọi property trong map.

## 6. Trường, toán tử, giá trị và quyền: ma trận allowlist

Một API lọc đơn hàng nên nhận **key nghiệp vụ** thay vì cú pháp DynamoDB. Ví dụ:

~~~json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "PAID" },
    { "field": "amountCents", "op": "gte", "value": 100000 }
  ]
}
~~~

Chính sách server:

| Field API | Attribute DynamoDB | Toán tử cho phép | Kiểu value | Giới hạn |
| --- | --- | --- | --- | --- |
| `status` | `status` | `eq`, `in` | Enum string | `PAID`, `PENDING`, `CANCELLED` |
| `amountCents` | `amountCents` | `gte`, `lte`, `between` | Số nguyên an toàn | 0 đến ngưỡng nghiệp vụ |
| `customerEmail` | `customerEmail` | `eq`, `beginsWith` | Chuỗi | 1–254 ký tự |
| `createdAt` | `createdAt` | `gte`, `lt` | Chuỗi timestamp UTC chuẩn | Giới hạn thời gian |
| `internalNotes` | Không mở API lọc | **Không toán tử nào** | Không áp dụng | Không được lộ |
| `PK`, `SK` | Key nội bộ | **Không chọn tùy ý trong filter** | Key từ server | Do điều kiện khóa kiểm soát |

Vì **cặp field/operator** là quyết định bảo mật và hiệu năng, không chỉ kiểm tra mỗi field hay mỗi op riêng lẻ. `amountCents + beginsWith` hoặc `status + gte` phải bị từ chối.

Cũng không tự cấp phép `ne`/`NOT`/`contains`/`OR` cho mọi trường. Có toán tử hợp lệ về cú pháp nhưng có thể dẫn tới quét lớn, lộ ngữ nghĩa dữ liệu hoặc vượt phạm vi sản phẩm.

## 7. Ví dụ SDK JavaScript v3: truy vấn theo tenant an toàn

Giả sử bảng `Orders` sử dụng:

- Partition key: `PK`, giá trị như `TENANT#t-001`.
- Sort key: `SK`, giá trị như `ORDER#o-101`.
- Thuộc tính khác: `status`, `amountCents`, `createdAt`, `customerEmail`.

Lược đồ này chỉ là mô hình để học. Quyền tenant phải được xác minh tại ứng dụng; nếu dùng GSI hay nhiều kiểu item trong một bảng, mọi đường truy vấn khác cũng cần giữ cùng chính sách.

~~~js
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  QueryCommand
} from "@aws-sdk/lib-dynamodb";

const lowLevel = new DynamoDBClient({});
const ddb = DynamoDBDocumentClient.from(lowLevel);

async function listTenantOrders(auth, status) {
  // auth.tenantId phải được xác minh trước khi gọi hàm.
  const statusSet = new Set(["PAID", "PENDING", "CANCELLED"]);
  if (typeof status !== "string" || !statusSet.has(status)) {
    throw new Error("Invalid status");
  }

  const pk = "TENANT#" + auth.tenantId;

  const result = await ddb.send(new QueryCommand({
    TableName: "Orders",
    KeyConditionExpression:
      "#pk = :pk AND begins_with(#sk, :orderPrefix)",
    FilterExpression: "#status = :status",
    ExpressionAttributeNames: {
      "#pk": "PK",
      "#sk": "SK",
      "#status": "status"
    },
    ExpressionAttributeValues: {
      ":pk": pk,
      ":orderPrefix": "ORDER#",
      ":status": status
    },
    Limit: 50
  }));

  return result;
}
~~~

Đoạn mã minh họa cách **cố định cấu trúc và binding**. Trong sản phẩm thực tế còn cần xác minh `auth`, kiểm tra quyền `orders:read`, kiểm soát dữ liệu item trả về, phân trang và giới hạn quota/cost.

### Vì sao ví dụ không ghép SQL-like expression từ client?

- Client chỉ cung cấp `status` ở vị trí **giá trị**.
- `PK` lấy từ tenant xác định bằng cơ chế xác thực và ánh xạ server.
- `KeyConditionExpression` và `FilterExpression` được viết như hằng số.
- Tên thuộc tính là hằng số server, dù được dùng qua `#placeholder`.
- Không nhận `filterExpression`, `operator` hoặc `tableName` raw từ request.

**Không suy luận quá mức:** Filter vẫn chạy sau bước đọc theo key condition; `Limit` và giá trị `LastEvaluatedKey` cần được hiểu đúng trước khi thiết kế API phân trang.

## 8. Xây FilterExpression động mà vẫn kiểm soát cú pháp

Nếu sản phẩm cần nhiều bộ lọc tùy chọn, server có thể tạo expression từ **những nhánh đã được kiểm tra**.

### 8.1. Hợp đồng request

~~~json
{
  "filters": [
    { "field": "status", "op": "in", "value": ["PAID", "PENDING"] },
    { "field": "amountCents", "op": "gte", "value": 100000 }
  ]
}
~~~

Chính sách mẫu:

- Tối đa **5 filter** trên một request.
- Mỗi filter có đúng ba key `field`, `op`, `value`.
- Chỉ hỗ trợ `status:eq/in`, `amountCents:gte/lte/between`, `customerEmail:eq/beginsWith`.
- Mọi filter trong ví dụ được kết hợp bằng `AND`. Client không được gửi logic `OR`, ngoặc hoặc mảnh expression tự do.
- `status:in` nhận từ 1–3 status thuộc enum.
- `amountCents:between` nhận đúng mảng hai số có thứ tự hợp lệ.
- Không cho phép lọc các trường khóa `PK/SK` trong phần FilterExpression; key scope được xác định riêng phía server.

### 8.2. Validator và expression builder

~~~js
const STATUS_SET = new Set(["PAID", "PENDING", "CANCELLED"]);

const FILTER_POLICY = Object.freeze({
  status: {
    attr: "status",
    ops: new Set(["eq", "in"])
  },
  amountCents: {
    attr: "amountCents",
    ops: new Set(["gte", "lte", "between"])
  },
  customerEmail: {
    attr: "customerEmail",
    ops: new Set(["eq", "beginsWith"])
  }
});

function isRecord(value) {
  return value !== null && typeof value === "object" &&
    !Array.isArray(value);
}

function isAllowedAmount(value) {
  return Number.isSafeInteger(value) &&
    value >= 0 && value <= 1000000000000;
}

function validateFilterTerm(term) {
  if (!isRecord(term) ||
      Object.keys(term).length !== 3 ||
      !["field", "op", "value"].every(k => Object.hasOwn(term, k))) {
    throw new Error("Invalid filter shape");
  }

  if (typeof term.field !== "string" ||
      typeof term.op !== "string" ||
      !Object.hasOwn(FILTER_POLICY, term.field) ||
      !FILTER_POLICY[term.field].ops.has(term.op)) {
    throw new Error("Field/operator not allowed");
  }

  if (term.field === "status") {
    if (term.op === "eq") {
      if (typeof term.value !== "string" ||
          !STATUS_SET.has(term.value)) {
        throw new Error("Invalid status");
      }
    } else {
      const values = term.value;
      if (!Array.isArray(values) ||
          values.length < 1 || values.length > 3 ||
          values.some(v => typeof v !== "string" ||
                           !STATUS_SET.has(v)) ||
          new Set(values).size !== values.length) {
        throw new Error("Invalid status list");
      }
    }
  }

  if (term.field === "amountCents") {
    if (term.op === "between") {
      if (!Array.isArray(term.value) || term.value.length !== 2 ||
          !term.value.every(isAllowedAmount) ||
          term.value[0] > term.value[1]) {
        throw new Error("Invalid amount range");
      }
    } else if (!isAllowedAmount(term.value)) {
      throw new Error("Invalid amount");
    }
  }

  if (term.field === "customerEmail") {
    if (typeof term.value !== "string" ||
        term.value.length < 1 || term.value.length > 254) {
      throw new Error("Invalid email");
    }
  }

  return term;
}

function buildAllowedFilter(filters) {
  if (!Array.isArray(filters) || filters.length > 5) {
    throw new Error("Invalid filter count");
  }

  const names = {};
  const values = {};
  const clauses = [];

  for (let i = 0; i < filters.length; i++) {
    const term = validateFilterTerm(filters[i]);

    const nameToken = "#f" + i;
    const valueToken = ":v" + i;

    // Attribute thực do FILTER_POLICY quy định.
    names[nameToken] = FILTER_POLICY[term.field].attr;

    if (term.op === "eq") {
      values[valueToken] = term.value;
      clauses.push(nameToken + " = " + valueToken);
    } else if (term.op === "gte" || term.op === "lte") {
      values[valueToken] = term.value;
      const operator = term.op === "gte" ? ">=" : "<=";
      clauses.push(nameToken + " " + operator + " " + valueToken);
    } else if (term.op === "beginsWith") {
      values[valueToken] = term.value;
      clauses.push(
        "begins_with(" + nameToken + ", " + valueToken + ")"
      );
    } else if (term.op === "between") {
      const lower = ":lower" + i;
      const upper = ":upper" + i;
      values[lower] = term.value[0];
      values[upper] = term.value[1];
      clauses.push(
        nameToken + " BETWEEN " + lower + " AND " + upper
      );
    } else if (term.op === "in") {
      const tokens = term.value.map((value, j) => {
        const token = ":in" + i + "_" + j;
        values[token] = value;
        return token;
      });
      clauses.push(nameToken + " IN (" + tokens.join(", ") + ")");
    }
  }

  return {
    expression: clauses.join(" AND "),
    names,
    values
  };
}
~~~

Điểm cần nhớ: `nameToken` và `valueToken` được server tạo theo **chỉ số vòng lặp nội bộ**. Không bao giờ chuyển `term.field`, `term.op` hoặc `term.value` thành một mảnh expression raw.

Hàm cố ý giới hạn các toán tử. Nếu một toán tử không được hỗ trợ lọt qua validation do lỗi refactor, cần bảo đảm **fail closed**: không bỏ qua im lặng hay thay bằng một toán tử có phạm vi rộng hơn. Một phiên bản production có thể dùng `switch` đầy đủ với `default: throw` để làm tính chất đó rõ ràng.

### 8.3. Kết hợp builder vào QueryCommand

~~~js
async function queryOrdersWithFilters(auth, filters) {
  const compiled = buildAllowedFilter(filters);

  const names = {
    "#pk": "PK",
    "#sk": "SK",
    ...compiled.names
  };

  const values = {
    ":pk": "TENANT#" + auth.tenantId,
    ":orderPrefix": "ORDER#",
    ...compiled.values
  };

  const input = {
    TableName: "Orders",
    KeyConditionExpression:
      "#pk = :pk AND begins_with(#sk, :orderPrefix)",
    ExpressionAttributeNames: names,
    ExpressionAttributeValues: values,
    Limit: 50
  };

  if (compiled.expression.length > 0) {
    input.FilterExpression = compiled.expression;
  }

  return ddb.send(new QueryCommand(input));
}
~~~

Cách này cho phép request có `filters: []`, nhưng luôn giữ điều kiện khóa theo tenant. Nếu sản phẩm không cho lọc rỗng, đặt `minItems: 1`; không tự suy diễn “không lọc nghiệp vụ” thành “đọc mọi tenant”.

Đây là mô hình thực hành, không phải một bộ SDK test đã được chạy trên tài khoản AWS. Cần thêm xử lý lỗi, kiểm soát schema, IAM và kiểm tra dữ liệu trả về theo môi trường triển khai.

## 9. Ràng buộc cú pháp: không phải operator nào cũng dùng được ở mọi expression

**DynamoDB không dùng một ngữ pháp expression duy nhất cho mọi chỗ.** Khi thiết kế code từ AST hoặc builder, cần xác định operator nào hợp lệ cho từng context.

| Context | Đặc điểm | Điều không nên suy diễn |
| --- | --- | --- |
| `KeyConditionExpression` | Partition key phải so sánh bằng; sort key dùng những điều kiện được hỗ trợ | Không dùng arbitrary `OR`, filter tùy ý trên bất kỳ non-key field nào |
| `FilterExpression` | Lọc item sau khi query/scan đọc; hỗ trợ nhiều condition function/operator | Không tự giảm RCU theo dữ liệu bị lọc; không thay phân quyền |
| `ConditionExpression` | Được đánh giá khi ghi, có thể ngăn ghi nếu không đạt | Không được để client sửa/loại bỏ điều kiện phiên bản/quyền |
| `UpdateExpression` | Dùng action như `SET`, `REMOVE`, `ADD`, `DELETE` | Không nhận toàn bộ update actions từ client nếu chỉ được đổi status |
| `ProjectionExpression` | Chọn những thuộc tính trả về | Không coi chọn ít thuộc tính là biện pháp giảm RCU hoặc lọc quyền hoàn chỉnh |

Ví dụ, với thao tác `Query`, điều kiện partition key là phần xác định phạm vi dữ liệu. Nếu người dùng muốn tìm theo một non-key attribute, `FilterExpression` có thể dùng, nhưng nó **không thay thế** yêu cầu partition key trong `KeyConditionExpression`.

Nếu cần tìm kiếm theo một field nằm ngoài key schema, cần thiết kế index hoặc access pattern phù hợp. Không chuyển sang `Scan` toàn bảng chỉ để đáp ứng một yêu cầu lọc động mà chưa đánh giá bảo mật và chi phí.

## 10. FilterExpression không phải điều kiện phân quyền và không giảm phí đọc

Trong `Query` và `Scan`, DynamoDB thực hiện đọc các item phù hợp phạm vi thao tác rồi mới áp dụng filter lên tập item đó. Vì vậy:

- `FilterExpression` không làm giảm dung lượng item mà hoạt động đọc đã xử lý cho mục đích tính read capacity.
- `ProjectionExpression` có thể giảm dữ liệu truyền về, nhưng tự nó cũng **không làm giảm chi phí đọc tính theo kích thước item**.
- Với một trang, filter có thể loại tất cả item đã đọc, khiến `Items` rỗng dù `LastEvaluatedKey` vẫn tồn tại.
- Dùng filter để “loại tenant khác” sau một `Scan` rộng không tương đương với mô hình cô lập tenant ở tầng khóa và quyền truy cập.

Ví dụ nguy hiểm về thiết kế quyền:

~~~js
// THIẾT KẾ KHÔNG PHÙ HỢP CHO CÔ LẬP TENANT:
await ddb.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: "#tenant = :tenant",
  ExpressionAttributeNames: { "#tenant": "tenantId" },
  ExpressionAttributeValues: { ":tenant": req.body.tenantId }
}));
~~~

Ở đây `tenantId` do client tự khai. Ngay cả khi giá trị đã bind, người dùng có thể chọn một tenant khác nếu backend không kiểm tra quyền. Scan còn có thể đọc phạm vi rộng và tiêu tốn tài nguyên đáng kể.

Tốt hơn là mô hình dữ liệu/khóa và API truy vấn được thiết kế để lựa chọn đúng **partition của tenant từ ngữ cảnh đã xác minh**, kết hợp quyền IAM/ứng dụng theo chính sách.

Một tình huống khác: GSI có partition key khác PK của bảng. Query trên GSI phải được review riêng; **điều kiện tenant ở base table không tự động áp dụng cho truy vấn index theo access pattern khác**.

## 11. ConditionExpression: điều kiện ghi là ranh giới quan trọng

`ConditionExpression` giúp bảo vệ thao tác ghi có điều kiện. Ví dụ chỉ sửa item khi version còn khớp và item thuộc chủ thể được phép.

~~~js
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

async function updateOrderStatus(auth, orderId, newStatus, expectedVersion) {
  const allowed = new Set(["PAID", "PENDING", "CANCELLED"]);

  if (typeof orderId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(orderId) ||
      !allowed.has(newStatus) ||
      !Number.isSafeInteger(expectedVersion) ||
      expectedVersion < 0) {
    throw new Error("Invalid update request");
  }

  const result = await ddb.send(new UpdateCommand({
    TableName: "Orders",
    Key: {
      PK: "TENANT#" + auth.tenantId,
      SK: "ORDER#" + orderId
    },
    UpdateExpression:
      "SET #status = :newStatus, " +
      "#version = #version + :one, #updatedAt = :now",
    ConditionExpression:
      "attribute_exists(#pk) AND #ownerId = :ownerId " +
      "AND #version = :expectedVersion",
    ExpressionAttributeNames: {
      "#pk": "PK",
      "#status": "status",
      "#version": "version",
      "#updatedAt": "updatedAt",
      "#ownerId": "ownerId"
    },
    ExpressionAttributeValues: {
      ":newStatus": newStatus,
      ":one": 1,
      ":now": new Date().toISOString(),
      ":ownerId": auth.userId,
      ":expectedVersion": expectedVersion
    },
    ReturnValues: "UPDATED_NEW"
  }));

  return result.Attributes;
}
~~~

Đoạn này minh họa **conditional update** và **optimistic concurrency**. Để dùng đúng thực tế, bảng phải có các thuộc tính `ownerId` và `version` phù hợp; `auth.tenantId` và `auth.userId` phải lấy từ principal đã xác minh. Kiểm tra vai trò `orders:update` và chính sách chuyển trạng thái (ví dụ chỉ từ PENDING sang PAID) có thể cần thêm, chứ không được suy ra từ `newStatus` thuộc enum.

Với item không tồn tại, `UpdateItem` thông thường có thể tạo item; `attribute_exists(#pk)` trong condition giúp từ chối trường hợp không có item trong ví dụ. Khi condition sai, DynamoDB báo lỗi điều kiện không đạt, ứng dụng cần chuyển thành phản hồi nghiệp vụ phù hợp (chẳng hạn conflict hoặc không tìm thấy theo chính sách), không trả stack trace.

### Nếu client điều khiển ConditionExpression?

Một API nhận:

~~~json
{
  "conditionExpression": "attribute_exists(PK) OR attribute_not_exists(version)"
}
~~~

và chuyển nguyên chuỗi này vào `UpdateCommand` đã cho client khả năng làm yếu điều kiện version/owner. Đây là một lỗi thiết kế nghiêm trọng dù một số chuỗi cụ thể có thể bị DynamoDB từ chối. Điều kiện ghi phải được tạo từ **chính sách server**, còn phần client kiểm soát chỉ là giá trị được validate.

## 12. UpdateExpression và mass assignment

`UpdateExpression` mô tả **thuộc tính nào được thay đổi** và cách thay đổi. Nếu API chỉ được đổi trạng thái đơn hàng, client không nên được phép cập nhật tùy ý các field như `ownerId`, `role`, `amountCents` hoặc cờ nội bộ.

Ví dụ sai:

~~~js
// KHÔNG PHÙ HỢP: client chọn raw expression và giá trị tương ứng.
await ddb.send(new UpdateCommand({
  TableName: "Orders",
  Key: { PK: tenantKey, SK: orderKey },
  UpdateExpression: req.body.updateExpression,
  ExpressionAttributeNames: req.body.names,
  ExpressionAttributeValues: req.body.values
}));
~~~

Vấn đề gồm:

1. Client có thể lựa chọn **thuộc tính được cập nhật** ngoài hợp đồng.
2. Client có thể yêu cầu operator/action không mong muốn.
3. Điều kiện phân quyền hoặc kiểm tra version có thể bị thiếu.
4. Chuỗi expression do client quyết định bị đưa trực tiếp tới parser.

Hướng an toàn: định nghĩa DTO như:

~~~json
{
  "newStatus": "PAID",
  "expectedVersion": 3
}
~~~

Sau khi validation và authorization, server sử dụng `UpdateExpression` cố định, `ConditionExpression` cố định và những giá trị đã bind. Đây là biện pháp tránh **mass assignment** và giảm bề mặt NoSQL expression injection.

### Trường hợp cập nhật nhiều field hợp lệ

Nếu sản phẩm thật sự cho phép chỉnh nhiều field:

- Tạo allowlist từng field được phép cập nhật theo vai trò.
- Định nghĩa action hỗ trợ cho từng field (`SET`, `REMOVE`...) chứ không cho client gửi raw update syntax.
- Đặt giới hạn số field, độ dài value, kiểu dữ liệu và concurrency.
- Kết hợp condition quyền/version bắt buộc **không thể bị client thay thế**.
- Cân nhắc chỉ cho các trạng thái hợp lệ hoặc dùng các endpoint chuyên biệt thay vì PATCH tổng quát.

## 13. ProjectionExpression: giới hạn trường trả về, không phải cơ chế phân quyền

Ứng dụng có thể muốn trả về `orderId`, `status`, `amountCents` thay vì toàn bộ item. Một projection do server chọn giúp thu hẹp payload:

~~~js
const input = {
  TableName: "Orders",
  KeyConditionExpression:
    "#pk = :pk AND begins_with(#sk, :prefix)",
  ProjectionExpression: "#id, #status, #amount",
  ExpressionAttributeNames: {
    "#pk": "PK",
    "#sk": "SK",
    "#id": "orderId",
    "#status": "status",
    "#amount": "amountCents"
  },
  ExpressionAttributeValues: {
    ":pk": tenantKey,
    ":prefix": "ORDER#"
  }
};
~~~

Nếu client tự chọn `ProjectionExpression`, nó có thể yêu cầu những thuộc tính không được công khai. Dù alias đúng cú pháp, dữ liệu có thể bị lộ.

**Phòng vệ:** Dùng các projection profile do server định nghĩa; kiểm tra quyền theo tài nguyên và thuộc tính; áp dụng response DTO/serialization phù hợp. Với hệ thống có yêu cầu bảo mật cao, cân nhắc tách dữ liệu nhạy cảm sang item/bảng hoặc quyền truy cập khác theo mô hình dữ liệu.

**Không nhầm projection với read-capacity optimization:** Chọn ít trường thường giảm payload mạng, không làm giảm số read-capacity units dựa trên kích thước item đã đọc.

## 14. Phân trang: Limit, LastEvaluatedKey và token phía client

Một lỗi thiết kế phổ biến là xem `Limit: 50` nghĩa là **luôn trả 50 bản ghi sau filter**. Với DynamoDB:

- `Limit` thường giới hạn **số item được đánh giá** trong thao tác, không đảm bảo số item còn lại sau `FilterExpression`.
- DynamoDB có giới hạn dữ liệu đọc/xử lý theo trang (ví dụ ngưỡng 1 MB đối với `Query/Scan`) trước khi trả trang.
- `LastEvaluatedKey` biểu thị có thể còn trang tiếp; một trang có **0 item sau filter** vẫn có thể có key tiếp tục.
- Client phải lặp theo `LastEvaluatedKey` nếu cần thu thập thêm dữ liệu, nhưng phải có **ngân sách trang/chi phí** và xử lý timeout để không quét vô hạn.

Ví dụ logic đơn giản:

~~~js
async function readOnePage(auth, exclusiveStartKey) {
  const input = {
    TableName: "Orders",
    KeyConditionExpression:
      "#pk = :pk AND begins_with(#sk, :prefix)",
    ExpressionAttributeNames: {
      "#pk": "PK",
      "#sk": "SK"
    },
    ExpressionAttributeValues: {
      ":pk": "TENANT#" + auth.tenantId,
      ":prefix": "ORDER#"
    },
    Limit: 50
  };

  if (exclusiveStartKey) {
    input.ExclusiveStartKey = exclusiveStartKey;
  }

  return ddb.send(new QueryCommand(input));
}
~~~

Đây là hàm nội bộ minh họa cách dùng API. **Không nên đưa nguyên `LastEvaluatedKey` do client tùy ý gửi thành quyền truy cập.** Trong API công khai, có thể đóng gói cursor thành token **không thể bị sửa** (chữ ký/MAC hoặc bảo vệ tương đương) và gắn nó với tenant, operation, index và bộ lọc tương ứng. Hãy kiểm tra hạn dùng, cấu trúc và phạm vi trước khi đưa thành `ExclusiveStartKey`.

Một cursor được bảo vệ **không thay thế** key condition hoặc authorization. Nó hỗ trợ duy trì tính nhất quán của request và hạn chế thao tác pagination tùy tiện. Dữ liệu gốc trong key có thể nhạy cảm nên tránh tiết lộ raw key không cần thiết.

## 15. Scan, Query, index và chi phí: vấn đề ngoài injection

Ngay cả expression được xây an toàn cũng có thể tạo truy vấn tốn tài nguyên hoặc tiền:

| Access pattern | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| `Scan` trên bảng lớn | Đọc phạm vi rộng rồi mới filter | Ưu tiên key-based Query hoặc index phù hợp |
| Query partition quá lớn | Nhiều trang, high RCU, hotspot | Chọn key/index theo access pattern, pagination và quota |
| Filter quá nhiều điều kiện | Tăng complexity và lượng dữ liệu đã đọc | Giới hạn số điều kiện, xem xét access pattern riêng |
| Tìm kiếm chuỗi bất kỳ | `contains` thường không thay thế search engine chuyên dụng | Quy định use case và index; giới hạn độ dài |
| GSI thiếu tenant scope | Truy vấn index có thể có key khác base table | Review lại quyền và mô hình khóa/index |
| Projection ít thuộc tính | Có thể giảm payload nhưng không giảm RCU item đọc | Dùng đúng mục tiêu, không dựa vào projection để tiết kiệm RCU |
| Nhiều batch nhỏ | Vẫn gây tải lớn khi gọi đồng thời | Rate limit, quota theo tenant, timeout |

Trong một API multi-tenant, thiết kế khóa dạng `TENANT#id` chỉ có giá trị bảo mật khi mọi thao tác trên bảng/index và cả write path đều kiểm soát đúng định danh tenant. Với một số thiết kế, IAM có thể hỗ trợ hạn chế quyền theo leading key bằng condition key phù hợp như `dynamodb:LeadingKeys`; khả năng áp dụng phụ thuộc access pattern và IAM policy thực tế. **Không xem điều kiện IAM là lớp duy nhất** nếu ứng dụng sử dụng một role chung cho nhiều tenant.

## 16. NoSQL injection, authorization failure và business logic abuse

Ba lỗi khác nhau thường bị lẫn:

| Hiện tượng | Loại vấn đề | Ví dụ |
| --- | --- | --- |
| Client quyết định raw `FilterExpression`/`UpdateExpression` hoặc mảnh operator | NoSQL expression injection / unsafe query construction | Backend chuyển nguyên expression string client vào SDK |
| Client chọn `tenantId` hoặc `orderId` không thuộc quyền, nhưng query vẫn đúng cú pháp | Authorization failure (BOLA/IDOR) | Server dùng key từ request mà không kiểm tra phạm vi |
| Client gửi filter hợp lệ nhưng rộng, lặp vô hạn hoặc chọn update trạng thái nghiệp vụ không được phép | Resource/business logic abuse | Scan lớn, đổi trạng thái sai quy trình |

Một hệ thống có thể bị **nhiều vấn đề đồng thời**. Ví dụ dùng `ExpressionAttributeValues` đúng cách nhưng vẫn lấy `tenantId` từ HTTP body. Lúc này không cần injection để truy cập dữ liệu ngoài quyền.

Bộ kiểm tra nên độc lập:

1. **Validation:** hình dạng JSON, kiểu field, enum, chiều dài, min/max và toán tử hỗ trợ.
2. **Expression safety:** cấu trúc expression do server tạo; tên thuộc tính được map và values được bind.
3. **Authorization:** principal có quyền đọc/sửa tài nguyên/tenant/field được chọn.
4. **Cost control:** query access pattern, giới hạn trang, timeout, quota và rate limit.
5. **Output safety:** không tiết lộ thuộc tính nhạy cảm hoặc diễn giải nội dung thành HTML/template/AI instruction ở sink tiếp theo.

## 17. Dữ liệu đã lưu và đường đi qua AI vẫn không đáng tin

Một chuỗi lưu trong DynamoDB không tự động trở thành một đoạn expression an toàn để tái sử dụng.

~~~text
Người dùng nhập bộ lọc trong ứng dụng
    → API lưu bộ lọc bằng PutCommand an toàn
    → Job nền đọc bộ lọc từ DynamoDB
    → Job nối bộ lọc vào FilterExpression
    → Lỗi NoSQL expression injection xuất hiện ở lần dùng sau
~~~

Đây là **second-order injection**: ban đầu dữ liệu được lưu như value, nhưng ở lần dùng tiếp theo lại được đưa thành cú pháp.

Cách phòng vệ:

- Lưu filter dưới dạng DTO hẹp như `{field, op, value}` hoặc AST được giới hạn, **không lưu raw DynamoDB expression do client tạo**.
- Khi job đọc lại, vẫn dùng **validator và builder server** để dịch DTO thành expression.
- Xác định tenant/quyền ở ngữ cảnh job thực thi; không giả định quyền khi tạo filter vẫn còn mãi.
- Version hóa schema filter nếu định dạng thay đổi.
- Khi một mô hình AI đề xuất filter, coi kết quả là **dữ liệu không tin cậy**; công cụ truy vấn chỉ chấp nhận schema/allowlist và kiểm tra quyền.

Prompt injection trong tài liệu, email hoặc kết quả tìm kiếm có thể khiến mô hình đề xuất truy vấn ngoài nhiệm vụ. Nhưng ranh giới quyết định an toàn là **backend công cụ không cho phép thực thi raw expression, truy cập bảng/field ngoài quyền hoặc thao tác ghi trái chính sách**.

## 18. DynamoDB PartiQL: thêm một ngôn ngữ có thể bị ghép chuỗi

Ngoài expression API, DynamoDB có khả năng thực thi các câu lệnh theo **PartiQL**, một ngôn ngữ truy vấn khác. Nếu ứng dụng cho client cung cấp raw statement, đây là một ranh giới code/data riêng cần bảo vệ.

Sai:

~~~js
// KHÔNG AN TOÀN: customerId được ghép vào PartiQL statement.
const statement =
  'SELECT * FROM "Orders" WHERE customerId = \'' +
  req.body.customerId +
  '\'';
~~~

Hướng tốt hơn là statement cố định cùng parameter binding theo API hỗ trợ. Ví dụ low-level SDK v3:

~~~js
import {
  DynamoDBClient,
  ExecuteStatementCommand
} from "@aws-sdk/client-dynamodb";

const client = new DynamoDBClient({});

// customerId đã được validate theo hợp đồng; quyền truy cập cần kiểm tra riêng.
const result = await client.send(new ExecuteStatementCommand({
  Statement:
    'SELECT * FROM "Orders" WHERE PK = ? AND SK = ?',
  Parameters: [
    { S: verifiedTenantPartitionKey },
    { S: validatedOrderSortKey }
  ]
}));
~~~

Cú pháp `?` và danh sách `Parameters` thuộc **PartiQL API**; đây không phải `ExpressionAttributeValues` của `QueryCommand`. Tên bảng và phần statement vẫn do server cố định. Nếu ứng dụng cho phép chọn table name hoặc operator động, chúng phải được allowlist hoặc thay bằng API chức năng hẹp.

**Không coi PartiQL là cách “bỏ qua” giới hạn của DynamoDB expression**. Lựa chọn API nào cũng cần hợp đồng, binding, phân quyền, giới hạn tài nguyên và kiểm thử tương ứng.

## 19. Test matrix cho Dynamo expression input

Khi đánh giá một API nhận dữ liệu lọc hoặc cập nhật DynamoDB, cần kiểm thử trong môi trường được phép, với dữ liệu mẫu ở **ít nhất hai tenant** và các vai trò khác nhau.

| Trục kiểm thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Sai kiểu | `filter` là chuỗi, `null` hoặc object lồng không đúng schema | Từ chối trước SDK |
| Field ngoài allowlist | `internalNotes`, `PK` hoặc path lồng chưa cấp phép | Từ chối |
| Operator ngoài allowlist | `raw`, `ne`, chuỗi mang cú pháp expression | Từ chối |
| Value đặc biệt | Dấu nháy, chuỗi trông như expression, Unicode | Vẫn là value; expression text không đổi |
| Enum sai | Status khác `PAID/PENDING/CANCELLED` | Từ chối |
| Sai kiểu số | `"100"`, số âm, float, số quá lớn | Từ chối theo hợp đồng |
| Mảng IN | Rỗng, 1 phần tử, max, max+1, phần tử trùng | Tuân thủ limit, các value được bind |
| BETWEEN | Hai số đảo thứ tự, số ngoài range | Từ chối |
| Nested path | `profile.city` hoặc ký tự chấm trong attribute | Chỉ path do server định nghĩa, segment aliases đúng |
| Raw FilterExpression | Client cố gửi biểu thức nguyên văn | Không được chuyển vào SDK |
| Raw UpdateExpression | Client yêu cầu sửa `ownerId` hoặc `role` | Bị chặn, không side effect |
| Condition version | Version không khớp | Update không thực hiện |
| Condition owner | Người không có quyền sửa | Update bị từ chối |
| Tenant khác | User A đưa key tenant B | Không đọc/ghi ngoài quyền |
| GSI khác access pattern | Query theo index partition không chứa tenant | Chính sách quyền vẫn được bảo đảm |
| Filter rỗng | Không có filter nghiệp vụ | Không mở phạm vi khỏi tenant |
| Pagination | Trang rỗng sau filter nhưng có cursor | Không bỏ sót trang; giới hạn số vòng |
| Scan lớn | Request tìm kiếm rộng hoặc dồn dập | Giới hạn quota và chi phí |
| Stored filter | DTO được lưu và tải lại | Revalidate và build expression tại lần dùng |
| AI-generated filter | JSON do model đề xuất trường nhạy cảm | Không được cấp quyền vượt contract |
| PartiQL | Value chứa cú pháp ngôn ngữ truy vấn | Chỉ nằm trong Parameters, không đổi Statement |

### Ví dụ unit test trên builder

~~~js
import { test } from "node:test";
import assert from "node:assert/strict";

test("giữ input ở ExpressionAttributeValues", () => {
  const value = "x OR attribute_exists(secret)";

  const result = buildAllowedFilter([
    { field: "customerEmail", op: "eq", value }
  ]);

  assert.equal(result.expression, "#f0 = :v0");
  assert.deepEqual(result.names, { "#f0": "customerEmail" });
  assert.equal(result.values[":v0"], value);
  assert.equal(result.expression.includes(value), false);
});

test("từ chối operator và attribute không hợp lệ", () => {
  assert.throws(() => buildAllowedFilter([
    { field: "status", op: "raw", value: "PAID" }
  ]));

  assert.throws(() => buildAllowedFilter([
    { field: "internalNotes", op: "eq", value: "secret" }
  ]));
});

test("từ chối quá nhiều filter và sai kiểu", () => {
  const filters = Array.from({ length: 6 }, () => ({
    field: "status", op: "eq", value: "PAID"
  }));

  assert.throws(() => buildAllowedFilter(filters));
  assert.throws(() => buildAllowedFilter([
    { field: "amountCents", op: "gte", value: "1000" }
  ]));
});
~~~

Các đoạn test mang tính minh họa, không thay cho kiểm thử tích hợp với cấu hình SDK, IAM, bảng/index và dữ liệu thực. Một test “payload không nằm trong expression text” là hữu ích nhưng **chưa chứng minh quyền hoặc chi phí**.

## 20. Quy trình code review và vận hành

Khi thấy một command của DynamoDB trong source, làm theo quy trình:

1. **Xác định sink:** `QueryCommand`, `ScanCommand`, `UpdateCommand`, `PutCommand`, `DeleteCommand`, `ExecuteStatementCommand` hoặc helper gọi chúng.
2. **Liệt kê mọi trường động:** `TableName`, `IndexName`, `Key`, các `*Expression`, name/value maps, `Limit` và cursor.
3. **Truy nguồn:** mỗi trường lấy từ hằng số, authenticated context, client JSON, file, webhook, database hay output AI?
4. **Phân loại vai trò:** tên tài nguyên, tên thuộc tính, toán tử, value, điều kiện quyền, điều kiện chống ghi đè hay projection.
5. **Kiểm tra cấu trúc:** expression text chỉ được tạo từ hằng số/allowlist; value được truyền riêng; không có raw snippet.
6. **Kiểm tra phân quyền:** tenant, role, item, field, điều kiện ghi, IAM/table/index access pattern.
7. **Kiểm tra chi phí:** Query/Scan, RCU, Limit trước filter, LastEvaluatedKey, số điều kiện, rate/quota.
8. **Kiểm tra đầu ra:** projection, response DTO, không render raw HTML hoặc đưa metadata thành chỉ thị AI.
9. **Viết test hồi quy:** test không chỉ lỗi cú pháp mà cả truy cập ngoài quyền và side effect.
10. **Ghi nhận phát hiện:** source, sink, tác động, bằng chứng, hướng sửa, trạng thái kiểm thử.

### Bảng dấu hiệu cảnh báo trong code

| Mẫu cần nhìn | Vì sao đáng kiểm tra? |
| --- | --- |
| `FilterExpression: req.body.filter` | Client có thể điều khiển cú pháp expression |
| `UpdateExpression: payload.expression` | Client quyết định thao tác cập nhật |
| `ExpressionAttributeNames: req.body.names` | Có thể cho phép tham chiếu field ngoài quyền |
| `Key: { PK: req.body.tenantId }` | Có khả năng tenant scope không đến từ auth context |
| `TableName: req.query.table` | Client có thể chọn tài nguyên không được cấp quyền |
| `ScanCommand` cho chức năng tenant search | Có nguy cơ đọc rộng, chi phí lớn |
| `ProjectionExpression` từ input client | Có thể trả field nhạy cảm |
| `ExclusiveStartKey` raw từ query string | Cần kiểm tra phạm vi và tính toàn vẹn cursor |
| `Statement: "SELECT ... " + input` | PartiQL injection qua statement text |
| Stored filter được nối vào expression ở worker | Nguy cơ second-order injection |

## 21. Tình huống tự luyện

**Tình huống A — Có ExpressionAttributeValues nhưng nhận raw operator.** API tạo `FilterExpression = field + " " + op + " :v"` và bind `:v`. Có an toàn?

**Phân tích:** Chưa. Value đã tách, nhưng field/op do client tự điều khiển trở thành cú pháp. Cần allowlist cặp field/operator, ánh xạ attribute tên do server sở hữu và tạo expression từ mảnh cố định.

**Tình huống B — Query theo tenant nhưng tenant ID từ request.** Backend dùng `PK = :pk` và placeholder an toàn, trong đó `:pk` đến từ `req.body.tenantId`. Có lỗi injection?

**Phân tích:** Có thể không có NoSQL injection ở chỗ binding, nhưng có **authorization failure** nếu client chọn được tenant ngoài quyền. Tenant phải được xác định từ auth context/chính sách.

**Tình huống C — FilterExpression trên Scan toàn bảng.** Backend Scan rồi Filter theo `tenantId`. Tại sao chưa phải giải pháp cô lập tenant tốt?

**Phân tích:** Filter được áp sau khi đọc và không giảm read cost; nếu tenant ID do client khai, quyền còn có thể sai. Ưu tiên access pattern/query key phù hợp, IAM và authorization server.

**Tình huống D — Attribute names được alias.** Một API cho client tự chọn bất kỳ thuộc tính làm `#f0`, nhưng đã dùng `ExpressionAttributeNames`. Có thể kết luận an toàn?

**Phân tích:** Alias giữ đúng cú pháp tên, không quyết định thuộc tính ấy có được phép đọc/lọc/sửa không. Cần allowlist và chính sách quyền ở cấp field.

**Tình huống E — UpdateExpression từ JSON.** User chỉ có quyền đổi trạng thái nhưng API nhận `updateExpression` tùy ý. Vấn đề nào xuất hiện?

**Phân tích:** Raw expression có thể cho người dùng chọn thêm thuộc tính và update action; đây là unsafe expression construction/mass assignment. Dùng DTO hẹp và update expression cố định cùng condition quyền/version.

**Tình huống F — Query trả mảng rỗng nhưng vẫn có LastEvaluatedKey.** Client bỏ cuộc vì không có item ở trang đầu. Có đúng không?

**Phân tích:** Chưa. Filter có thể loại toàn bộ item trong trang đã đọc trong khi DynamoDB vẫn còn trang. Cần xử lý cursor đúng, đồng thời giới hạn số trang và cost.

**Tình huống G — PartiQL được tạo bằng string concat.** Ứng dụng dùng `ExecuteStatementCommand`, lấy nguyên từ khóa search để ghép vào `Statement`. Có được bảo vệ vì đây là NoSQL?

**Phân tích:** Không. PartiQL là ngôn ngữ truy vấn có cú pháp; giá trị phải được truyền qua `Parameters` phù hợp, còn statement/tài nguyên/toán tử giữ dưới kiểm soát server.

**Tình huống H — AI tạo filter hợp lệ về JSON.** Một trợ lý đề xuất `{"field":"internalNotes","op":"eq","value":"x"}`. Có nên đưa thẳng vào API query?

**Phân tích:** Không. Output của AI vẫn phải qua schema, allowlist field/op, quyền theo người dùng và giới hạn chi phí, không được coi là câu truy vấn có đặc quyền.

## 22. Checklist cuối bài

- [ ] Mọi `KeyConditionExpression`, `FilterExpression`, `ConditionExpression`, `UpdateExpression`, `ProjectionExpression` đều được xem xét nguồn input.
- [ ] Không chấp nhận **raw expression string** do client, webhook, file hoặc AI tạo nếu hợp đồng chỉ cần dữ liệu nghiệp vụ.
- [ ] `ExpressionAttributeNames` trỏ tới thuộc tính được **server cho phép**, không phải bất kỳ field tùy ý.
- [ ] `ExpressionAttributeValues` được dùng cho **giá trị**, với kiểu, length, range và collection-size được validate.
- [ ] Mọi field/operator động đi qua ma trận allowlist; không có đường nối raw syntax vào expression.
- [ ] Key condition giữ **phạm vi tenant** dựa trên principal đã xác minh; mỗi GSI/access pattern cũng được review.
- [ ] `ConditionExpression` trên write bảo vệ tồn tại, version và chính sách thực thi phù hợp.
- [ ] `UpdateExpression` chỉ thay đổi field và hành động được cấp phép; không có mass assignment.
- [ ] `ProjectionExpression` và response DTO không lộ field nhạy cảm.
- [ ] Query/Scan có giới hạn chi phí; không nhầm filter/projection với giảm RCU.
- [ ] Pagination xử lý `LastEvaluatedKey` kể cả khi page rỗng sau filter; cursor công khai có phạm vi và tính toàn vẹn phù hợp.
- [ ] Table/index names, role, tenant ID, key và PartiQL Statement không bị client kiểm soát ngoài hợp đồng.
- [ ] Có unit/integration test: payload đặc biệt, quyền multi-tenant, update trái quyền, lỗi condition và cost.
- [ ] Dữ liệu được lưu hoặc output AI vẫn được **validate lại** khi đi vào expression ở sink mới.
- [ ] Mọi lớp phòng vệ giữ đúng vai trò: **validation**, **expression construction**, **authorization**, **resource limits** và **output safety**.

## 23. Ghi nhớ

- **DynamoDB expression là ngôn ngữ có cú pháp**; ghép đầu vào không tin cậy vào `*Expression` có thể tạo rủi ro NoSQL expression injection.
- **ExpressionAttributeNames** đại diện tên thuộc tính; **ExpressionAttributeValues** đại diện giá trị. Không cái nào tự cho phép client gửi expression tùy ý.
- Mỗi field/operator phải được **allowlist và ánh xạ tại server**; dữ liệu được kiểm tra đúng kiểu và truyền dưới dạng value placeholders.
- `KeyConditionExpression` xác định phạm vi đọc theo khóa; `FilterExpression` lọc sau bước đọc, **không thay thế phân quyền hoặc giảm RCU**.
- `ConditionExpression` và `UpdateExpression` là điểm nhạy cảm của thao tác ghi; phải bảo vệ quyền, phiên bản và field được sửa.
- Partition key/tenant, IAM, projections, indexes, pagination, query cost và quyền ở sink tiếp theo là **các lớp bảo vệ độc lập** với chống injection.
- Nếu dùng DynamoDB PartiQL, hãy giữ **Statement** dưới quyền điều khiển của server và dùng **Parameters** cho giá trị; tiếp tục kiểm tra authorization và resource budget.
