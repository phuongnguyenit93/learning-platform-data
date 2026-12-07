# Đánh giá giới hạn truy vấn GraphQL và lạm dụng tài nguyên có kiểm soát

Một API GraphQL có thể chỉ có một đường dẫn HTTP `POST /graphql` nhưng cho phép client mô tả **nhiều cấu trúc truy vấn rất khác nhau**. Một truy vấn ngắn có thể đọc ba đơn hàng; một truy vấn khác, vẫn gọi cùng URL và có token hợp lệ, có thể mở nhiều danh sách lồng nhau, lặp trường qua alias, hoặc kích hoạt hàng loạt lời gọi tới database và dịch vụ phụ.

Vấn đề bảo mật không chỉ nằm ở việc **endpoint có hoạt động không**, mà còn ở câu hỏi: *ai được yêu cầu công việc nào, hệ thống đánh giá công việc đó tốn bao nhiêu tài nguyên, giới hạn được áp vào thời điểm nào và kết quả kiểm thử có chứng minh rào chắn hoạt động không?*

Bài học **“Đánh giá giới hạn truy vấn GraphQL và lạm dụng tài nguyên có kiểm soát”** thuộc chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, người học phối hợp **SAST** (Semgrep, CodeQL) để tìm cấu hình, resolver và đường dữ liệu rủi ro với **DAST** (OWASP ZAP hoặc API test client) để xác minh hành vi triển khai. Phần kiểm thử sử dụng **ngưỡng nhỏ, dữ liệu giả và phép kiểm có điểm dừng**; không yêu cầu tạo truy vấn gây kiệt tài nguyên hay quét không giới hạn.

> **Nguyên tắc chính:** giới hạn **độ sâu**, **chi phí**, **số lượng kết quả**, **số request** và **thời gian thực thi** là các lớp bảo vệ khác nhau. Phải đánh giá cả cách chúng kết hợp, cùng với phân quyền, khả năng hủy tác vụ và quan sát tải thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao GraphQL cần kiểm soát tài nguyên **theo operation và resolver**, không chỉ theo URL hoặc HTTP status.
2. Phân biệt query depth, complexity/cost, số alias, số field, fragment, batching, pagination, concurrency và backend fan-out.
3. Ước lượng chi phí một query có danh sách lồng nhau từ trọng số field và giới hạn kích thước danh sách; nhận ra các giả định của phép tính.
4. Mô tả các cơ chế phòng vệ: **schema/argument limits, validation trước execution, persisted-operation allowlist, rate limiting, timeout, budget theo principal/tenant, DataLoader và query optimization**.
5. Xây **ma trận kiểm thử an toàn** gồm truy vấn hợp lệ, truy vấn ngay dưới/vượt ngưỡng, sai quyền và backend chậm giả lập.
6. Hiểu sự khác nhau giữa từ chối tại GraphQL validation, lỗi resolver, HTTP 429 và timeout; không đánh giá kết quả chỉ từ HTTP 200.
7. Triaging finding từ Semgrep/CodeQL/ZAP, phân biệt lạm dụng tài nguyên với lỗi phân quyền hay truy vấn DB chưa tối ưu.
8. Đưa kiểm thử giới hạn vào CI/CD và thiết lập điều kiện dừng khi phát hiện bất thường.

## 1. Vì sao GraphQL tạo bài toán tài nguyên đặc biệt?

Trong REST, `GET /api/orders/A1` và `GET /api/orders/A1/items` có thể là hai operation riêng. Với GraphQL, client thường chủ động chọn **độ sâu và bề rộng dữ liệu** trong một document.

Ví dụ tối giản:

```graphql
query MyOrders {
  orders(first: 2) {
    id
    totalCents
  }
}
```

Cùng endpoint, client cũng có thể chọn thêm trường lồng nhau:

```graphql
query MyOrdersWithItems {
  orders(first: 2) {
    id
    items(first: 2) {
      sku
      priceCents
    }
  }
}
```

Truy vấn thứ hai **không nhất thiết nguy hiểm**. Nhưng nó có thể thực hiện thêm công việc tại resolver và database. Nếu schema có nhiều danh sách và quan hệ nối tiếp, mức tiêu thụ CPU, I/O, memory hoặc downstream service calls có thể tăng đáng kể.

### 1.1. Mô hình xử lý một request

```mermaid
flowchart TD
    A["Client + access token"] --> B["HTTP gateway /graphql"]
    B --> C["Parse document + chọn operation"]
    C --> D["Validate schema, auth context và limits"]
    D -- "Vượt ngân sách / cú pháp sai" --> X["Từ chối trước execution"]
    D -- "Hợp lệ" --> E["Execute root resolver"]
    E --> F["Resolver trường con / DataLoader"]
    F --> G["DB, cache, message bus, service ngoài"]
    G --> H["Serialize data + GraphQL errors"]
    H --> I["HTTP response + telemetry"]
```

Đường từ **parse** tới **resolver** chứa nhiều điểm có thể kiểm soát:
- Số byte, node và độ phức tạp của tài liệu.
- Quyền của principal và operation.
- Chi phí ước lượng trước execution.
- Số item tối đa của pagination.
- Thời hạn và số tác vụ concurrent.
- Giới hạn truy vấn tại database và dịch vụ phụ.
- Kích thước response/streaming và khả năng backpressure.

Một giới hạn ở tầng HTTP **không thay thế** giới hạn theo resolver.

### 1.2. Các loại tài nguyên bị ảnh hưởng

| Tài nguyên | Đường tiêu thụ | Triệu chứng khi thiếu kiểm soát |
| --- | --- | --- |
| CPU của GraphQL server | Parse, validation, execution, serialize | Thời gian phản hồi tăng, CPU bận |
| Memory | AST, context, kết quả list, cache theo request | Bộ nhớ tăng, GC thường xuyên |
| Database | Query/joins, N+1 queries, sort/filter lớn | Connection pool đầy, DB latency cao |
| Network nội bộ | Resolver fan-out tới microservices | Hàng loạt RPC từ một request |
| Third-party API | Field gọi đối tác ngoài | Chạm quota/giới hạn đối tác, chi phí vận hành |
| Message queue | Mutation hoặc field khởi tạo công việc | Tạo job ngoài ý muốn |
| HTTP connection pool | Nhiều request in-flight hoặc stream dài | Tăng hàng đợi, timeout |
| Băng thông/response | Truy vấn nhiều trường/danh sách | Response quá lớn, chi phí truyền tải |
| Billing/quota | Mỗi resolver có chi phí hoặc đơn vị tính tiền | Tăng chi phí không tương xứng với request |

**Chỉ đếm số request trên giây không phản ánh đủ chi phí**, vì hai request GraphQL có thể tạo lượng công việc chênh nhau rất lớn.

## 2. Định nghĩa “lạm dụng tài nguyên” trong phạm vi phòng vệ

Trong OWASP API Security Top 10 2023, nhóm **API4:2023 — Unrestricted Resource Consumption** mô tả rủi ro khi API không giới hạn thích hợp việc sử dụng tài nguyên. Với GraphQL, rủi ro có thể đến từ **một truy vấn đắt**, **nhiều truy vấn nhỏ**, hoặc **tác vụ dài tồn tại cùng lúc**.

Một yêu cầu không tự là tấn công chỉ vì phức tạp. Ví dụ quản trị viên được xuất báo cáo lớn có thể là use case hợp lệ. Cần đánh giá:
- Người gọi có được phép chạy loại công việc đó không?
- Giá trị business có tương xứng chi phí dự kiến?
- Có giới hạn cụ thể trong API contract/SLA không?
- Có cách giới hạn, chia trang, bất đồng bộ hóa hoặc xếp hàng không?
- Có cô lập tenant và quota theo tenant không?
- Tác vụ vượt giới hạn có bị từ chối hoặc hủy an toàn không?

**Mục tiêu kiểm thử là chứng minh hệ thống thực thi chính sách giới hạn**, không phải cố làm sập hệ thống.

### 2.1. Ba cấp bằng chứng

| Cấp | Bằng chứng | Có thể kết luận |
| --- | --- | --- |
| **Configured** | File cấu hình hoặc source có `maxDepth`/`maxCost` | Có một ý định đặt giới hạn; chưa biết runtime đã áp chưa |
| **Enforced** | Truy vấn vượt ngưỡng bị từ chối **trước resolver**, truy vấn hợp lệ đi tiếp | Rào chắn hoạt động trong trường hợp đã kiểm |
| **Effective under load** | Giới hạn thực sự bảo vệ CPU/DB/latency khi có request đồng thời theo mô hình được phép | Cần thử nghiệm hiệu năng/rủi ro có giám sát riêng |

Một unit test xác nhận `cost > 30` bị từ chối chỉ chứng minh **logic của bộ kiểm tra**, không chứng minh toàn bộ hệ thống có khả năng chống DoS ở production.

## 3. Các phép đo cần tách riêng

| Chỉ số | Ý nghĩa | Rủi ro nếu chỉ dựa vào chỉ số này |
| --- | --- | --- |
| **Document size** | Số byte/ký tự của document nhận được | Query nhỏ vẫn có thể gây backend fan-out lớn |
| **AST node count** | Số node sau parse | Không phản ánh chi phí của resolver đắt |
| **Depth** | Số tầng selection field lồng nhau | Query nông nhưng có rất nhiều alias vẫn tốn |
| **Breadth/field count** | Số selection hoặc field được yêu cầu | Field count không xét cardinality danh sách |
| **Alias count** | Số tên alias trong document/operation | Không phân biệt alias đơn giản và resolver đắt |
| **Fragment expansion** | Các field từ fragment khi thực thi | Đếm fragment definition thuần có thể sai với field thực |
| **Estimated complexity** | Chi phí dự báo theo trọng số và kích thước danh sách | Trọng số sai hoặc dữ liệu lớn sẽ lệch chi phí thật |
| **Pagination limit** | Số node/edge tối đa cho một danh sách | Danh sách con lồng nhau có thể nhân chi phí |
| **Request rate** | Số HTTP request theo thời gian | Không xét cost của từng request |
| **Concurrency/in-flight** | Số công việc đang thực thi đồng thời | Không có global cost budget nếu mỗi request tự đắt |
| **Execution time** | Tổng thời gian thực thi | Timeout có thể không hủy DB/RPC đang chạy |
| **Backend fan-out** | Số DB queries/RPC trong một GraphQL operation | Khó thấy từ HTTP nếu thiếu tracing |
| **Response size** | Số byte trả về | Có thể hết tài nguyên trước khi serialize response |

Mỗi chỉ số là một **lăng kính**, không phải chuẩn bảo đảm độc lập.

## 4. Query depth: độ sâu của selection set

**Query depth** thường là số tầng field lồng nhau trên đường đi dài nhất trong selection tree, theo cách tính của thư viện kiểm tra cụ thể. Ví dụ:

```graphql
query Orders {
  orders(first: 2) {        # Tầng 1
    id                        # Tầng 2
    items(first: 2) {         # Tầng 2
      sku                     # Tầng 3
    }
  }
}
```

Nếu quy ước **không tính root `query`**, đường `orders → items → sku` có độ sâu **3**. Một thư viện khác có thể đếm root hoặc xử lý introspection/fragment khác; phải **công bố quy ước đo**.

### 4.1. Vì sao depth giúp giảm một số rủi ro?

GraphQL schema có thể chứa quan hệ quay lại: user có orders, order có buyer, buyer lại có orders. Client có thể viết nhiều lớp selection nối tiếp trong **một query document hữu hạn**, dù schema tự tham chiếu.

Giới hạn depth có thể loại những truy vấn quá lồng nhau **trước khi resolver chạy**. Tuy nhiên:
- Depth thấp **không ngăn** hàng trăm field/alias ở cùng tầng.
- Depth không tự giới hạn pagination.
- Một field đơn như `reportPdf` có thể rất tốn, dù chỉ sâu 1–2.
- Một số query hợp lệ có depth lớn nhưng nhẹ vì chỉ truy cập object nhỏ.
- Fragments và inline fragments phải được triển khai đúng trước khi tính.

### 4.2. Cần xử lý fragment đúng

```graphql
fragment ItemFields on OrderItem {
  sku
  priceCents
}

query OrderPreview {
  orders(first: 2) {
    id
    items(first: 2) {
      ...ItemFields
    }
  }
}
```

Giới hạn depth/cost phải tính **field thực được tham chiếu**, không chỉ thấy một node fragment spread rồi dừng. GraphQL validation có cơ chế phát hiện fragment cycle không hợp lệ theo spec; bộ tính cost tự viết cũng cần tránh đếm sai hoặc lặp vô tận khi xử lý fragment graph.

## 5. Query breadth và aliases

Alias giúp client đặt tên khác cho field:

```graphql
query TwoOrders {
  first: order(id: "A1") {
    id
    status
  }
  second: order(id: "A2") {
    id
    status
  }
}
```

Hai alias ở ví dụ là chức năng GraphQL bình thường. Nhưng nếu chỉ giới hạn depth, nhiều alias hoặc field selection có thể làm hệ thống chạy nhiều resolver.

### 5.1. Phân biệt alias, field response và chi phí thực

Một số GraphQL executor có thể **gộp field selections** theo response name theo semantics nhất định; không được mặc định mỗi đoạn văn bản tạo chính xác một lời gọi DB. Dù vậy:
- Các alias khác nhau có thể yêu cầu cùng resolver với argument khác.
- Một alias có thể được gọi qua fragment ở vị trí khác.
- Caching/DataLoader có thể giảm số backend calls cho cùng key.
- Client vẫn có thể yêu cầu nhiều dữ liệu trong **một HTTP request**.

Cần kiểm **chi phí sau field collection/expansion** và đo resolver/DB thực tế. Không cộng máy móc mỗi dòng source thành một query database.

### 5.2. Bảo vệ

- Giới hạn số alias/field hoặc AST nodes nếu phù hợp.
- Có cost weight cho những field đắt.
- Có quota theo **tổng chi phí** chứ không chỉ số alias.
- Không cho phép operation đã vượt ngân sách đi tới resolver.
- Lưu tên field và count trong telemetry đã lọc; không cần lưu dữ liệu bí mật.

## 6. Pagination: giới hạn cardinality ở mọi danh sách

Một truy vấn hoàn toàn hợp lệ có thể trở nên đắt nếu client được yêu cầu quá nhiều bản ghi.

```graphql
query SmallPage {
  orders(first: 3) {
    id
    items(first: 2) {
      sku
    }
  }
}
```

Khi một danh sách orders có tối đa 3 item và mỗi order trả tối đa 2 order items, số item trả từ nhánh lồng nhau có thể lên đến **3 × 2 = 6** trong ví dụ.

### 6.1. Các nguyên tắc cần áp

1. **Mỗi trường danh sách có cap** (`first`/`last` hoặc limit tương ứng), không chỉ root field.
2. **Có default nhỏ** khi client không đưa pagination argument; không mặc định trả toàn bộ.
3. **Không cho giá trị âm, sai kiểu, vô hạn hoặc vượt cap** đi tới backend.
4. **Giới hạn pagination lồng nhau** theo chiều rộng/cardinality.
5. **DB query thật phải LIMIT tương ứng** hoặc có cơ chế giới hạn trước khi nạp toàn bộ rows lên memory.
6. **Trả field/pageInfo và cursor** phù hợp contract; không giả định cursor tự giảm tải mọi truy vấn.
7. **Kiểm `totalCount`, sort và filter** riêng nếu chúng có chi phí lớn.
8. Với dữ liệu rất lớn, cân nhắc **export async có quota** thay vì cho một query đồng bộ tải hết.

### 6.2. Vì sao cap ở giao diện không đủ?

Frontend có thể giới hạn `first` bằng 20, nhưng client GraphQL khác vẫn có thể gửi giá trị lớn hơn. Resolver/server **phải tự kiểm giới hạn**. Một validation directive hoặc GraphQL schema type `Int` không tự giới hạn `Int` ở mức 20.

### 6.3. Query trả ít item vẫn có thể đắt

```graphql
query Statistics {
  orders(first: 1, sortBy: MOST_EXPENSIVE) {
    id
  }
}
```

Dù `first: 1`, backend có thể phải scan/sort nhiều dữ liệu nếu thiếu index hoặc query không tối ưu. Đây là ví dụ cho việc **row count trả về không bằng DB work thực tế**.

Cần đo database query plan/latency và bổ sung **DB statement timeout, index, query optimization** khi cần.

## 7. Định lượng complexity: trọng số field và nhân theo danh sách

Một bộ ước lượng cost đơn giản có thể dùng công thức:

\[
C(f)=w(f)+m(f)\sum_{c\in children(f)}C(c)
\]

Trong đó:
- \(w(f)\) là trọng số cơ bản của field.
- \(m(f)\) là hệ số cardinality dự báo: **1 với field đơn**, hoặc số item tối đa cho field list theo `first`/`limit`.
- \(children(f)\) là các field con.

Đây chỉ là **một mô hình**, không phải thuật toán GraphQL tiêu chuẩn bắt buộc. Thư viện cost analysis có thể dùng quy tắc khác, ví dụ connection weight, object complexity, query-level weights và dynamic cost.

### 7.1. Ví dụ tính tay

Giả định:
- `orders`: \(w=2\), tối đa 3 phần tử.
- `items`: \(w=2\), tối đa 2 phần tử trên mỗi order.
- `id`, `totalCents`, `sku`, `priceCents`: mỗi field \(w=1\).
- Không tính root `query`.

Query:

```graphql
query OrderCostExample {
  orders(first: 3) {
    id
    totalCents
    items(first: 2) {
      sku
      priceCents
    }
  }
}
```

Tính:
- Hai scalar trong `items`: \(1+1=2\).
- Chi phí `items(first:2)`: \(2 + 2\times2=6\).
- Chi phí cho một order: \(1+1+6=8\).
- Chi phí toàn `orders(first:3)`: \(2+3\times8=26\).

Nếu **budget = 30** và depth tối đa **3**, truy vấn này đạt các điều kiện minh họa (giả sử các cap/list khác cũng đạt).

### 7.2. Vì sao cần dùng cardinality tối đa thay vì số bản ghi hiện tại?

Nếu lúc test database chỉ có một đơn, chi phí thực tế có thể thấp; nhưng client có thể gửi cùng query khi dữ liệu tăng lên hàng nghìn đơn. Validation **trước khi execution** không nên phụ thuộc duy nhất vào số bản ghi tình cờ trong fixture nhỏ.

Tùy thiết kế, có thể dùng:
- Cap được API cưỡng chế như `first ≤ 3`.
- Một **assumed maximum list size** khi không có pagination.
- Chi phí theo thông số argument hoặc estimator.
- Cost động theo dữ liệu dự báo, kèm hard cap.
- Điều chỉnh/quan sát chi phí thực sau execution.

Nếu estimator tính mặc định 1 cho một list không giới hạn, nó có thể **đánh giá thấp nghiêm trọng** một query.

### 7.3. Cần thận trọng với multiplier

Hệ số cost không phải luôn bằng `first`:
- Resolver có thể trả ít hơn, nhưng vẫn dùng DB sort đắt.
- Một field có thể gọi service ngoài và bị rate limit.
- DataLoader có thể batch nhiều lookup.
- Cache có thể giảm cost của query lặp.
- Các field/fragment có thể được collect/merge theo semantics GraphQL.
- Nullability, directives `@skip`/`@include` và selection condition ảnh hưởng execution.

Vì vậy **estimated cost là policy dự báo**, cần hiệu chỉnh theo metrics thực tế.

## 8. Một truy vấn được phép và các truy vấn vượt ngưỡng an toàn

Giả sử lab có chính sách:
- `maxDepth = 3`.
- `maxEstimatedCost = 30`.
- `orders.first ≤ 3`.
- `items.first ≤ 2`.
- `maxAliases = 2`.
- `maxBatchOperations = 1` (không chấp nhận JSON-array batching).
- Tất cả chỉ là **ngưỡng ví dụ trong lab**, không phải khuyến nghị mặc định cho hệ thống thật.

Bảng test:

| Case | Ý định | Expected từ chối/cho phép |
| --- | --- | --- |
| Q1 | 2 orders, mỗi order 1 item, depth 3 | Cho phép nếu auth/object policy hợp lệ |
| Q2 | 3 orders, mỗi order 2 items, cost 26 | Cho phép trong giới hạn lab |
| Q3 | `orders(first:4)` | **Từ chối sớm** do list cap 3 |
| Q4 | `items(first:3)` | Từ chối sớm do list cap 2 |
| Q5 | Document có depth 4 trong schema lab | Từ chối do depth |
| Q6 | Hai alias cùng yêu cầu nhánh cost 26, tổng dự báo 52 | Từ chối nếu cost calculator tính đúng |
| Q7 | Ba alias nhỏ | Từ chối do alias cap 2 |
| Q8 | Hai operations trong một JSON batch envelope | Từ chối nếu policy không cho batching |
| Q9 | Chỉ một field đắt với chi phí >30 | Từ chối theo cost dù depth thấp |
| Q10 | Principal thiếu quyền dùng trường report | Từ chối do authorization, độc lập với cost |

**Không cần gửi query “cực lớn” để kiểm Q3–Q9.** Mỗi case chỉ vượt giới hạn **một đơn vị nhỏ** trong lab. Tốt hơn nữa, phần validation có thể kiểm bằng **unit tests thuần**, không gửi HTTP.

## 9. Lab Python: mô phỏng budget validation không chạy query thật

Bộ test sau **không tạo tải lên GraphQL server**. Nó mô phỏng policy trên một cấu trúc query đã được parser **chuẩn hóa** để minh họa thứ tự kiểm tra: pagination cap → depth/alias/batch → estimated cost.

**Đây không phải GraphQL parser thực tế**. Trong sản phẩm, đừng dùng tham số do client tự khai về `depth` hoặc `aliases`; phải **parse document phía server** và tính từ AST/operation thật.

```python
# training_query_budget.py
# Lab thuần tính toán, không có network/database.
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class OperationShape:
    orders_first: int
    items_first: int
    depth: int
    aliases: int = 1
    batch_operations: int = 1


MAX_DEPTH = 3
MAX_COST = 30
MAX_ORDERS_FIRST = 3
MAX_ITEMS_FIRST = 2
MAX_ALIASES = 2
MAX_BATCH_OPERATIONS = 1


def estimate_cost(q: OperationShape) -> int:
    # Một nhánh orders: w(orders)=2
    # Mỗi order: id(1) + totalCents(1)
    #   + items(2) + items_first * [sku(1)+priceCents(1)]
    one_branch = 2 + q.orders_first * (
        1 + 1 + 2 + q.items_first * (1 + 1)
    )
    return q.aliases * one_branch


def validate_shape(q: OperationShape) -> tuple[bool, str]:
    if q.batch_operations < 1 or q.batch_operations > MAX_BATCH_OPERATIONS:
        return False, "BATCH_LIMIT"
    if q.aliases < 1 or q.aliases > MAX_ALIASES:
        return False, "ALIAS_LIMIT"
    if q.depth < 1 or q.depth > MAX_DEPTH:
        return False, "DEPTH_LIMIT"
    if q.orders_first < 1 or q.orders_first > MAX_ORDERS_FIRST:
        return False, "ORDERS_PAGE_LIMIT"
    if q.items_first < 1 or q.items_first > MAX_ITEMS_FIRST:
        return False, "ITEMS_PAGE_LIMIT"
    if estimate_cost(q) > MAX_COST:
        return False, "COST_LIMIT"
    return True, "ALLOWED"


class QueryBudgetTests(unittest.TestCase):
    def test_small_query_allowed(self):
        q = OperationShape(orders_first=2, items_first=1, depth=3)
        self.assertEqual(validate_shape(q), (True, "ALLOWED"))

    def test_cost_calculation_on_boundary(self):
        q = OperationShape(orders_first=3, items_first=2, depth=3)
        self.assertEqual(estimate_cost(q), 26)
        self.assertEqual(validate_shape(q), (True, "ALLOWED"))

    def test_orders_page_cap(self):
        q = OperationShape(orders_first=4, items_first=1, depth=3)
        self.assertEqual(validate_shape(q)[1], "ORDERS_PAGE_LIMIT")

    def test_nested_page_cap(self):
        q = OperationShape(orders_first=2, items_first=3, depth=3)
        self.assertEqual(validate_shape(q)[1], "ITEMS_PAGE_LIMIT")

    def test_depth_cap(self):
        q = OperationShape(orders_first=2, items_first=1, depth=4)
        self.assertEqual(validate_shape(q)[1], "DEPTH_LIMIT")

    def test_aliases_can_exceed_cost(self):
        q = OperationShape(
            orders_first=3, items_first=2, depth=3, aliases=2
        )
        self.assertEqual(estimate_cost(q), 52)
        self.assertEqual(validate_shape(q)[1], "COST_LIMIT")

    def test_alias_count_limit(self):
        q = OperationShape(
            orders_first=1, items_first=1, depth=3, aliases=3
        )
        self.assertEqual(validate_shape(q)[1], "ALIAS_LIMIT")

    def test_batch_limit(self):
        q = OperationShape(
            orders_first=1, items_first=1, depth=3, batch_operations=2
        )
        self.assertEqual(validate_shape(q)[1], "BATCH_LIMIT")


if __name__ == "__main__":
    unittest.main()
```

Lệnh dành cho người học chạy **trong môi trường lab riêng** sau khi tự lưu file:

```bash
python -m unittest -v training_query_budget
```

**Chưa chạy mã trong bước soạn bài này.** Test nhằm minh họa ranh giới, không xác nhận hiệu năng, khả năng chống tấn công hoặc syntax của GraphQL server thật.

### 9.1. Những điều lab cố ý không mô phỏng

- AST parsing, field collection, fragments, directives và schema validation thực.
- Query aliases có thể bị gộp/khác nhau về resolver cost.
- Dynamic cost của database hoặc service.
- Authentication, authorization và tenant isolation.
- Batching ở cấp HTTP transport.
- Query plans, DataLoader cache và transaction.
- Concurrent requests, memory, network và queue backpressure.
- Error propagation, deadlines và cancellation.

Để đưa vào production phải dùng **validator/cost analyzer thích hợp cho GraphQL framework đang chạy**, thêm kiểm thử tích hợp và quan sát runtime.

## 10. N+1 resolver: cost ước tính chưa kể hết backend work

N+1 là mẫu truy cập dữ liệu trong đó hệ thống gọi một lần để lấy danh sách, rồi **mỗi item** lại gọi thêm một lần/nhóm lần riêng cho dữ liệu liên quan.

```mermaid
flowchart TD
    Q["orders(first: 3)"] --> L["DB: SELECT orders LIMIT 3"]
    L --> O1["Order A1"]
    L --> O2["Order A2"]
    L --> O3["Order A3"]
    O1 --> D1["DB query items của A1"]
    O2 --> D2["DB query items của A2"]
    O3 --> D3["DB query items của A3"]
```

Trong ví dụ, một request có thể tạo **1 + 3 = 4** query DB thay vì một số nhỏ truy vấn được batch, tùy cách resolver triển khai. Với nested lists hoặc nhiều relation, số query có thể lớn hơn dự báo.

### 10.1. DataLoader và batching

Một cách khắc phục là tập hợp những khóa cần lấy trong **request scope**, gửi một batch lookup và ánh xạ kết quả về từng key.

```mermaid
flowchart TD
    Q["orders(first: 3)"] --> L["DB: lấy tối đa 3 orders"]
    L --> A1["items key A1"]
    L --> A2["items key A2"]
    L --> A3["items key A3"]
    A1 --> B["DataLoader batch keys A1/A2/A3"]
    A2 --> B
    A3 --> B
    B --> DB["Một truy vấn phù hợp để lấy items"]
```

**DataLoader không tự xử lý bảo mật**:
- Cache phải có scope phù hợp, thường theo request/principal; không để dữ liệu tenant A rơi vào cache dùng chung cho tenant B khi chưa có isolation.
- Batching lớn không giới hạn cũng có thể gây áp lực DB.
- Nếu DB thiếu index hoặc truy vấn vẫn sort/filter lớn, batch không bảo đảm nhanh.
- Backend có thể tự gọi nhiều microservice bên dưới.
- Resolver phải kiểm quyền object/tenant trước khi trả kết quả.

### 10.2. Đo cái gì?

- Tổng SQL queries/RPC mỗi GraphQL operation.
- Thời gian tổng và thời gian từng resolver.
- Pool connections và số query đồng thời.
- DB slow query log hoặc trace đã redaction.
- Kích thước tập dữ liệu trước/sau filter.
- Cache hit/miss trong request, không lưu identity nhạy cảm.
- Độ lệch giữa **estimated query cost** và **actual compute/DB cost**.

Không mặc định “cost=26” nghĩa “chỉ có 26 lời gọi DB”.

## 11. Batching: nhiều operations trong một HTTP request

GraphQL document có thể chứa nhiều operation definitions, nhưng theo luồng GraphQL thông thường, server **chọn một operation** để thực thi dựa trên `operationName` khi có nhiều operation. Điều này khác với **HTTP batching extension**, nơi một HTTP request có thể mang **mảng nhiều yêu cầu GraphQL** và server thực thi lần lượt hoặc song song tùy implementation.

Ví dụ JSON array batching chỉ để minh họa cấu trúc, **không phải yêu cầu chuẩn bắt buộc mọi server GraphQL phải hỗ trợ**:

```json
[
  {
    "operationName": "OrderA",
    "query": "query OrderA { order(id: \"A1\") { id } }"
  },
  {
    "operationName": "OrderB",
    "query": "query OrderB { order(id: \"A2\") { id } }"
  }
]
```

Nếu một server hỗ trợ batching và **rate limit chỉ đếm HTTP requests**, nhiều operations có thể đi qua một lần tính quota. Policy nên cân nhắc:
- Từ chối batching nếu sản phẩm không cần.
- Giới hạn số operations mỗi batch.
- Tính **tổng estimated cost** của cả batch.
- Tính quota theo operation và principal/tenant.
- Giới hạn số operations thực thi đồng thời.
- Đảm bảo auth context và lỗi được tách đúng cho từng operation.
- Ghi telemetry về số operations, không chỉ request count.

### 11.1. Một HTTP 200 có thể chứa nhiều trạng thái nghiệp vụ

Ngay cả khi transport trả HTTP 200, response GraphQL có thể có `errors` và `data` hoặc `data: null`. Khi batching, mỗi phần tử trong response có thể có lỗi khác nhau. Test harness phải kiểm **payload GraphQL**, không chỉ HTTP status của envelope.

### 11.2. Alias không phải batching

- **Alias:** nhiều field selections trong **một operation GraphQL**.
- **HTTP batching:** nhiều GraphQL request/operation trong **một HTTP request envelope** nếu server hỗ trợ.
- **Multiple operation definitions:** document định nghĩa nhiều operations; client lựa chọn operation theo GraphQL semantics.

Ba cơ chế này tạo bài toán chi phí khác nhau, cần tránh nhầm khi đặt limit.

## 12. Query depth và complexity phải được tính sau parse/validation

Một hệ thống không nên tin client tự khai:
- `estimatedCost`.
- `depth`.
- `isSafeQuery`.
- `userRole` trong request body.
- `maxResults` mà không cưỡng chế ở resolver.

Các giá trị đó có thể là metadata debug, **không phải nguồn kiểm soát bảo mật**.

### 12.1. Quy trình validation đề xuất

1. Giới hạn **HTTP body size** và phương thức được hỗ trợ.
2. Kiểm nội dung có đúng định dạng GraphQL transport.
3. Parse GraphQL document, áp standard validation/schema rules.
4. Xác định operation được chọn.
5. Expand/collect fragments và field selections theo công cụ được dùng.
6. Tính độ sâu/alias/nodes/field complexity trên operation thật.
7. Kiểm pagination arguments và biến sau khi coercion.
8. Kiểm ngân sách cost, auth và những chính sách operation được phép.
9. **Từ chối trước resolver** nếu vượt giới hạn không được chấp nhận.
10. Khi execution bắt đầu, vẫn áp timeout, concurrency, DB query guard và telemetry.

**Lưu ý:** thứ tự chi tiết parse, authenticate, authorization và validation tùy framework và rủi ro endpoint; điều cốt lõi là **không cho truy vấn vượt ngân sách thực thi trước khi nhận diện và áp chính sách**.

### 12.2. Directives và variables có ảnh hưởng

```graphql
query OptionalItems($includeItems: Boolean!, $pageSize: Int!) {
  orders(first: $pageSize) {
    id
    items(first: 2) @include(if: $includeItems) {
      sku
    }
  }
}
```

Cost analyzer phải chọn cách tính rõ ràng:
- **Worst-case** với nhánh có thể được include.
- Hoặc **dynamic cost** theo variables đã được validate.
- Không được bỏ qua các giới hạn của biến chỉ vì query text không chứa hằng số `first: 100`.

Nếu `pageSize` lớn, cần từ chối theo cap/cost trước khi resolver chạy. **Một query với variables có thể đắt hơn lần chạy trước dù document hash giống nhau**.

## 13. Persisted queries và allowlist: giảm bề mặt nhưng không thay budget

Một số hệ thống dùng **persisted queries**: client gửi ID/hash tham chiếu tới query text đã được server biết, hoặc dùng **Automatic Persisted Queries (APQ)** với một quy trình đăng ký/cache document.

Cần phân biệt:

| Cơ chế | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Trusted persisted-operation allowlist** | Server chỉ cho thực thi những operation đã phê duyệt | Cần duyệt query + variables/arguments + auth + cost |
| **APQ cache/hashing** | Tránh gửi lại query text, tối ưu network/cache | Không tự là security allowlist nếu client vẫn có thể đăng ký query tùy ý |
| **GraphQL schema validation** | Kiểm query hợp lệ theo schema | Không chứng minh query nhẹ, đúng quyền hoặc giá trị business |
| **Depth/complexity validation** | Loại một số query vượt budget | Không thay DB timeout, rate limiting và authorization |
| **Operation-level auth** | Ai được gọi operation/field | Không tự giới hạn tài nguyên của operation hợp lệ |

Nếu một operation đã được phê duyệt nhưng dùng biến `first` không giới hạn, **persisted query allowlist vẫn có lỗ hổng tiêu thụ tài nguyên**. Cần giới hạn variables, cardinality và backend cost.

## 14. Rate limiting, quotas và ngân sách theo chi phí

### 14.1. Rate limit đơn thuần

Một gateway có thể giới hạn “60 HTTP requests/phút/user”. Đó là một lớp hữu ích, nhưng:
- Một request phức tạp có thể tốn hơn nhiều request nhẹ.
- Batch envelope có thể mang nhiều operations.
- User có thể có nhiều token/session trong cùng tenant.
- Anonymous traffic cần key khác để hạn chế khi chưa có principal.
- Truy vấn tồn tại lâu có thể tích lũy concurrent work ngay cả khi request rate thấp.

### 14.2. Cost-aware quota

Một mô hình minh họa:
- Mỗi operation có estimated cost `C`.
- Token bucket theo principal/tenant có budget `B` trong khoảng thời gian.
- Khi request đến, trừ `C` nếu còn budget; nếu không, từ chối hoặc trì hoãn theo policy.
- Vẫn có hard cap cho `maxCostPerOperation` và `maxConcurrentOperations`.

```text
Ví dụ lab:
  maxCostPerOperation = 30
  tenantBudgetPerWindow = 100 cost units
  Query A estimated cost = 26

A được phép nếu:
  - principal được xác thực/ủy quyền,
  - depth/page/alias đạt,
  - query cost 26 <= 30,
  - tenant còn >= 26 units,
  - còn chỗ trong concurrent limit.
```

**Không dùng các số trên như cấu hình production khuyến nghị.** Một cost unit là khái niệm do sản phẩm định nghĩa; phải hiệu chỉnh theo workload và hạ tầng.

### 14.3. Thứ tự áp limit theo tầng

| Tầng | Kiểm soát | Không thay được |
| --- | --- | --- |
| Edge/gateway | Body size, request rate, connection limit, auth basic | Field cost, DB fan-out |
| GraphQL validation | Depth, alias, AST nodes, complexity, pagination arguments | DB plan và side effect thực |
| Operation/session | Per-user/tenant cost budget, role/scope | Query optimization |
| Execution | Timeout, concurrency, cancellation | Phòng ngừa query đắt từ đầu |
| Resolver/service | Batching, cache, request budget, circuit breaker | Data permission/tenant guard |
| Database | Index, statement timeout, resource quotas | API-level abuse prevention |
| Monitoring | Latency, DB queries, cost distribution, alerts | Preventive enforcement |

**Phòng vệ nhiều lớp** là cách giảm rủi ro một bộ cost estimator bị thiếu mô hình.

## 15. Timeouts, cancellation và resource cleanup

Giới hạn thời gian thực thi GraphQL có thể giúp giảm tác động của công việc chậm, nhưng **HTTP timeout không tự hủy** mọi query đang chạy phía DB hoặc downstream service.

### 15.1. Các timeout khác nhau

- **Client timeout:** client không đợi response nữa.
- **Gateway timeout:** proxy ngừng đợi upstream.
- **GraphQL execution deadline:** server đặt hạn xử lý request.
- **Per-resolver/per-service timeout:** một field gọi downstream phải có deadline.
- **Database statement timeout:** DB hủy query theo cơ chế riêng.
- **Queue/job deadline:** tác vụ bất đồng bộ có giới hạn và cleanup.
- **Subscription lifetime:** kết nối/luồng dài có policy riêng.

Một request trả HTTP 504 trong khi database vẫn làm việc nhiều phút là **một giới hạn chưa hiệu quả**.

### 15.2. Điều kiện hủy và khôi phục

Khi backend vượt hạn:
1. Ngừng nhận thêm công việc thuộc request nếu có thể.
2. Truyền tín hiệu cancel/deadline tới resolver và downstream.
3. Hủy truy vấn DB theo cơ chế được hỗ trợ.
4. Giải phóng connection/thread/buffer.
5. Không để request đã lỗi tiếp tục tạo side effect.
6. Ghi trace và metric, **không ghi token hoặc dữ liệu nhạy cảm**.
7. Có circuit breaker/bulkhead cho dịch vụ phụ chịu tải.
8. Kiểm retry/backoff để không nhân số lời gọi không chủ ý.

Khả năng cancel thật phụ thuộc driver, async runtime, framework và DB. **Không đánh giá “đã có timeout” chỉ từ một dòng cấu hình**.

## 16. Authorization và rate limit: hai giới hạn độc lập

GraphQL field có thể có quyền khác nhau:

```graphql
type Query {
  order(id: ID!): Order
  reports(first: Int): [Report!]!
}

type Mutation {
  exportReports: ExportJob!
}
```

Ví dụ:
- Buyer được `order(id:...)` nhưng chỉ với object thuộc quyền.
- Support có thể xem `reports` trong tenant được cấp.
- Admin test có thể có quyền tạo export job theo policy.
- Không ai được phép yêu cầu vô hạn report hoặc tạo job không quota.

**Một user có quyền không tự được cấp quyền tiêu thụ tài nguyên vô hạn.**

### 16.1. Từ chối đúng thời điểm

Với trường cần quyền admin:
- Kiểm authentication/authorization trước khi thực hiện resolver đắt.
- Không query DB lớn rồi mới phát hiện user không có quyền.
- Cache DataLoader phải tôn trọng tenant/principal.
- Quota theo tenant và scope phải tránh việc dùng nhiều account cùng tenant để lách budget.

### 16.2. Có thể có BOLA dù cost rất nhỏ

```graphql
query ReadOneOrder {
  order(id: "B2") {
    id
    status
  }
}
```

Query chỉ đòi ít dữ liệu nhưng vẫn có thể là **BOLA** nếu Alice đọc được B2 của Bob trái policy. Ngược lại, một query lớn được trả về đúng quyền vẫn có thể vượt **resource consumption policy**.

Đừng gộp hai findings thành một:
- **Authorization:** principal có quyền đọc/thao tác field/object không?
- **Resource budget:** request có vượt giới hạn công việc đã được cấp không?

## 17. GraphQL errors và HTTP status: đọc kết quả đúng

GraphQL server có thể trả response chứa `data` và `errors`. Quy tắc HTTP status phụ thuộc **GraphQL-over-HTTP implementation, content type, phiên bản và loại lỗi**. Không giả định mọi limit violation phải trả đúng một status.

### 17.1. Phản hồi minh họa khi từ chối cost

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": null,
  "errors": [
    {
      "message": "Query exceeds configured cost budget",
      "extensions": {"code": "QUERY_COST_LIMIT"}
    }
  ]
}
```

Đây là **format minh họa** cho một implementation có thể trả 200 với GraphQL errors; những server khác có thể trả HTTP 400 cho lỗi validation trước execution. `QUERY_COST_LIMIT` không phải mã lỗi chuẩn bắt buộc của GraphQL.

### 17.2. Phản hồi minh họa khi quota theo HTTP bị chặn

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{"error":"rate_limited"}
```

Gateway có thể trả 429; GraphQL layer cũng có thể dùng 200 với `errors[*].extensions.code` tùy kiến trúc. Một integration test cần xác định **contract của ứng dụng**, không ép mọi thành phần trả giống nhau.

### 17.3. Những dấu hiệu cần xem khi test

| Quan sát | Diễn giải có thể | Kiểm tra thêm |
| --- | --- | --- |
| HTTP 200 + `data` | Operation có thể đã chạy | Kiểm errors, size, quyền, cost |
| HTTP 200 + `errors` | Có lỗi GraphQL dù transport thành công | Mã/loại lỗi, resolver có chạy không |
| HTTP 400 | Có thể là parse/validation error | Operation có vượt budget không? |
| HTTP 401/403 | Auth hoặc policy từ chối | Có đang test cost hay chưa tới được resolver? |
| HTTP 429 | Quota/rate limit hoặc gateway | Đúng user/tenant và window? |
| HTTP 502/503/504 | Gateway/backend gặp trục trặc | **Không tự gọi là phòng vệ cost thành công** |
| Chậm nhưng trả 200 | Có thể có query đắt nhưng vẫn trong policy | Cost prediction, backend metrics |
| Query bị từ chối nhưng DB vẫn tải cao | Cancellation/side effect chưa đầy đủ | Trace resource consumption |

**Một `504 Gateway Timeout` không chứng minh hệ thống đã chống lạm dụng tài nguyên hiệu quả**.

## 18. Thiết kế bài kiểm thử có kiểm soát: không tạo tải phá hoại

Nguyên tắc quan trọng của bài học: **kiểm giới hạn bằng dữ liệu/giá trị ở sát ngưỡng**, không dùng payload cực sâu, lặp alias lớn hoặc flood requests.

### 18.1. Môi trường và phê duyệt

Trước khi gửi GraphQL request:
- Có **chủ sở hữu target** phê duyệt rõ host, operation, phương thức và mức tác động.
- Ưu tiên **local integration test hoặc staging cô lập**, không production.
- Dữ liệu test nhỏ và có thể reset, không liên quan khách hàng thật.
- Có **access token test**, role/tenant đúng và không dùng quyền rộng quá nhu cầu.
- Có health monitor: CPU/DB/queue/latency; giới hạn request/concurrency.
- Có người có thể dừng scan và điều kiện dừng được biết trước.
- Các phép thử query cost chỉ dùng **truy vấn đọc** với hệ thống không có read-side effect ngoài ý muốn.
- Không để email, payment, webhook hay export thật được kích hoạt.
- Không ghi toàn bộ response chứa PII hoặc Authorization vào report.

### 18.2. Bộ test nhỏ theo ngưỡng

| Case | Input | Expected | Tác động kỳ vọng |
| --- | --- | --- | --- |
| T1 | Query đơn giản dưới ngưỡng | Cho phép, đúng quyền | Nhỏ |
| T2 | Cost bằng hoặc sát dưới max | Cho phép nếu policy dùng `≤` | Nhỏ, có fixture |
| T3 | Cost vượt max **một đơn vị** | Từ chối **trước resolver** | Nhỏ nếu validation đúng |
| T4 | Depth vượt max một tầng | Từ chối trước resolver | Nhỏ |
| T5 | `first` vượt cap một phần tử | Từ chối sớm | Nhỏ |
| T6 | Alias count vượt cap một alias | Từ chối sớm | Nhỏ |
| T7 | Batch gồm hai operations khi cap=1 | Từ chối nếu server bật batching | Nhỏ |
| T8 | Một field đắt được mock thành cost cao | Từ chối theo estimator | Không cần gọi downstream |
| T9 | Resolver chậm **giả lập** | Deadline/cancellation được quan sát | Chỉ local lab |
| T10 | Buyer thiếu quyền gọi field report | Từ chối do authz, không kích hoạt resolver | Nhỏ |
| T11 | Nhiều principal trong cùng tenant | Quota tenant độc lập với số accounts | Mô phỏng bằng unit tests |
| T12 | Query hợp lệ sau request vượt budget | Vẫn hoạt động bình thường | Nhỏ |

Không thực hiện T3–T9 bằng cách nhân độ sâu hoặc yêu cầu số lượng thật lớn trên staging chung. Một số trường hợp nên **kiểm ở unit/integration level với mock resolvers**, sau đó dùng một smoke test duy nhất trên staging.

### 18.3. Điều kiện dừng

**Dừng phép thử** nếu:
- Request vượt danh sách host/operation đã duyệt.
- API tạo dữ liệu, event hoặc side effect không dự kiến.
- CPU, DB latency, connection pool hoặc queue tăng bất thường.
- Có tỷ lệ lỗi 5xx/timeout bất thường.
- Session hết hạn hoặc principal không đúng.
- Không thể xác nhận request chỉ dùng test data.
- Thời gian/công việc vượt ngân sách kiểm thử.
- Có dấu hiệu tác động tới người dùng thật.

Kết quả khi dừng là **inconclusive/incomplete** cho phần chưa kiểm, không phải “pass”.

## 19. GraphQL HTTP request an toàn: ví dụ từng phép thử

Một request đơn, có giới hạn nhỏ:

```http
POST /graphql HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <redacted-test-token>

{
  "operationName": "SmallOrders",
  "query": "query SmallOrders($n: Int!) { orders(first: $n) { id } }",
  "variables": {"n": 2}
}
```

Để kiểm page cap 3 trong lab, giữ nguyên document và đổi `n` thành `4`:
- Nếu server thực thi validation sớm, nó nên từ chối trước khi tải danh sách.
- Nếu resolver silently clamps 4→3 theo **API contract được phê duyệt**, test cần kiểm cách xử lý đó; không tự gọi clamp là lỗi.
- Nếu client nhận 200, cần xem `data`, `errors`, số rows và backend metrics.

### 19.1. Chỉ sửa một biến một lần

Khi test depth, giữ pagination, alias count, user và dữ liệu giống control. Khi test role, giữ query và budget giống nhau nhưng đổi principal. Điều này giúp loại nhiễu do:
- Session/token hết hạn.
- Role không có quyền.
- Dữ liệu fixture bị thiếu.
- Cache/warm-up làm latency thay đổi.
- API schema thay đổi giữa hai lần thử.

### 19.2. Không kết luận từ 401/403

Nếu test cost nhận 401 vì token hết hạn, **cost validator có thể chưa chạy**. Phải sửa auth/healthcheck trong scope rồi kiểm lại; không gọi 401 là “đã chặn query sâu”.

### 19.3. Không dùng raw client để chứng minh mọi hành vi browser

ZAP/HTTP client có thể gửi JSON tới GraphQL API, phù hợp test backend cost. Nếu cần kiểm CORS, cookie session hoặc CSRF trong SPA, phải có **browser-based test** riêng; các cơ chế browser không tự được mô phỏng đầy đủ bởi script gửi request trực tiếp.

## 20. ZAP và GraphQL: khả năng scanner khác độ bao phủ đã thực thi

**OWASP ZAP** có thể được dùng như HTTP proxy, passive scanner, công cụ gửi request có kiểm soát, và tùy phiên bản/add-ons có hỗ trợ khám phá hoặc kiểm tra một số API GraphQL. Không được mặc định một baseline scan trên `/graphql` đã kiểm độ sâu, cost, alias/batch, phân quyền và resource limits.

### 20.1. Vì sao đếm URL không có ý nghĩa?

Một API chỉ có `POST /graphql` nhưng chứa:
- `query orders`.
- `query reports`.
- `mutation updateOrder`.
- `mutation exportReports`.
- Nhiều fields/resolvers và subscriptions nếu dùng.

“Đã crawl 1/1 URL” không nói rằng các operation nói trên đã được xác minh. Đơn vị phù hợp hơn là **operation × field/resolver × principal × arguments × limit type**.

### 20.2. Kế hoạch dùng ZAP

1. Xác định **Context/host allowlist** đúng staging.
2. Cấp tài khoản thử có quyền tối thiểu, không dùng token thật.
3. Dùng request fixture hoặc GraphQL schema/operation examples được phép để lấy operation đúng.
4. Ghi một control query nhỏ như `SmallOrders(n=2)` qua proxy.
5. Nếu cần, gửi một truy vấn **vượt ngưỡng một đơn vị** đã được phê duyệt.
6. Đối chiếu GraphQL response `data/errors` và backend metrics.
7. Không bật generic active scan không kiểm soát trên mutations, subscriptions hoặc expensive resolvers.
8. Redact `Authorization`, session cookie, variables nhạy cảm và response data.
9. Ghi test scope và những field chưa kiểm.

### 20.3. Baseline ZAP không phải complexity test

```bash
# Lệnh minh họa cho staging có quyền kiểm thử.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-api-baseline.json
```

Baseline/passive-oriented scan hữu ích cho một số dấu hiệu HTTP trên traffic thu thập được, **không phải bài test đủ để khẳng định GraphQL query budget hoạt động**. Một số trường GraphQL không có link HTML để spider khám phá; cần request/schema/workflow riêng.

### 20.4. Tại sao không active-scan mọi mutation?

Một mutation có thể:
- Ghi/xóa dữ liệu.
- Tạo export jobs.
- Gửi email/SMS.
- Thực hiện thanh toán.
- Kích hoạt webhook.
- Gửi message vào queue.
- Gây tác động bất đồng bộ sau khi HTTP trả response.

Chỉ thực hiện những mutation đã **được duyệt và cô lập tác dụng phụ**. Để kiểm resource limits, ưu tiên **validation tests và query đọc nhỏ** thay vì biến mutations thành bài kiểm sức chịu tải.

## 21. SAST: tìm nơi không giới hạn truy vấn hoặc backend fan-out

SAST không tương tác với server, nên có thể phát hiện:
- Resolver nhận pagination arguments nhưng không áp cap.
- Controller/GraphQL middleware không có validation rule/budget.
- List resolver gọi repository không có limit phù hợp.
- N+1 query pattern hoặc nhiều RPC trong vòng lặp.
- Mutation tạo tác vụ nặng mà không có quota/permission.
- Cache có phạm vi quá rộng làm lộ dữ liệu tenant.
- Thiếu deadline/cancellation/timeout ở downstream.
- User-provided `first`/`limit` được đưa thẳng vào truy vấn DB.
- Global cost budget có nhưng một loại field không được tính trọng số.

Không thể dùng một rule SAST đơn giản để chứng minh toàn bộ GraphQL schema đã được bảo vệ. **Resolver wrapper, middleware và API gateway** có thể thực hiện giới hạn ngoài file đang review.

### 21.1. Sơ đồ source–sink tài nguyên

```mermaid
flowchart TD
    U["GraphQL variables: first, filter, sort"] --> V["GraphQL validation / auth"]
    V --> R["Resolver orders()"]
    R --> S{"Có cap + budget + permission?"}
    S -- "Có" --> DB["Bounded DB query / DataLoader"]
    S -- "Không" --> P["Unbounded query / expensive fan-out"]
    DB --> O["Bounded result"]
    P --> W["Latency, memory, connection usage tăng"]
```

Điểm cần xác minh trong code review:
- `first` có default và max không?
- Có con đường nào không truyền `first` nhưng trả toàn bộ?
- Pagination cap được kiểm **trước truy vấn** hay chỉ cắt mảng sau khi đã tải?
- Resolver field con có cap và batching không?
- Có quyền của principal/tenant trong DB query không?
- Cost analyzer có phản ánh chi phí thật của field không?

## 22. Semgrep: rule review pagination không có cap là heuristic

Giả sử một codebase Python dùng `graphene` hoặc decorator resolver theo một style riêng. Một **rule cấu trúc** có thể tìm những hàm gọi `repository.list_orders(first=first)` để đưa vào danh sách cần review, nhưng bản thân lời gọi không chứng minh bị thiếu giới hạn.

```yaml
rules:
  - id: training.graphql.review-unbounded-pagination
    languages: [python]
    severity: WARNING
    message: >-
      Kiểm tra giới hạn pagination và complexity trước khi
      truyền first vào repository; xác minh auth và tenant scope.
    metadata:
      category: security
      cwe:
        - "CWE-400"
      confidence: LOW
    pattern: $REPO.list_orders(first=$FIRST)
```

Đây là **pattern minh họa**, cần test với Semgrep version và code thật. Nó có giới hạn:
- Không biết `$FIRST` đã được clamp ở middleware chưa.
- Không theo được wrapper hoặc resolver dạng khác.
- Không thấy SQL `LIMIT` trong repository nếu không có dataflow/call modeling.
- Có thể flag code an toàn và bỏ sót query vô hạn không dùng tên `list_orders`.
- Không tự đo CPU/DB latency hoặc xác nhận độ nặng của query.

### 22.1. Test rule và triage

| Trường hợp | Mã | Cách xử lý finding |
| --- | --- | --- |
| H1 | Resolver truyền `first` thẳng vào DB | Xác minh validator/cap và path tới DB |
| H2 | Resolver kiểm `1 ≤ first ≤ MAX_PAGE` trước gọi repo | Heuristic có thể false positive |
| H3 | Service bỏ qua `first` và tải toàn bộ rows | Có khả năng vấn đề dù validator ở controller |
| H4 | DataLoader batch IDs với cap và tenant key | Xem rủi ro N+1 đã giảm, kiểm cache scope |
| H5 | GraphQL field export chạy job với quota riêng | Đánh giá business approval và job cost |
| H6 | Rule không nạp được/scope file sai | **Scanner failure**, không báo 0 findings |

Số cảnh báo là **đầu vào cho review**, không phải số lần resource abuse được xác nhận.

## 23. CodeQL: kiểm tra đường dữ liệu và vòng gọi resolver

CodeQL có thể hỗ trợ phân tích code của backend theo ngôn ngữ được hỗ trợ, truy vết argument từ entrypoint đến DB/service calls, phát hiện một số query/control-flow patterns và dùng custom queries theo framework. Không mặc định query pack mặc định có sẵn **rule GraphQL complexity đầy đủ** cho mọi schema/driver.

Ví dụ CLI minh họa cho codebase Java/Kotlin đã có build tương ứng:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-graphql-review.sarif
```

Lệnh chỉ có ý nghĩa khi CLI và build hợp lệ; **không khẳng định** `codeql/java-queries` sẽ sinh finding về query depth, alias hay cost. Để phát hiện rủi ro đặc thù, có thể cần custom query, mô hình library và review thủ công.

### 23.1. Checklist khi xem code Java/Spring GraphQL

- Schema và resolver mapping: `@QueryMapping`, `@SchemaMapping`, `@BatchMapping`, `@MutationMapping` tùy Spring GraphQL.
- Arguments `first`, `after`, filters, sort hoặc search text.
- Instrumentation/validation về depth/cost, nếu có; đúng version và thứ tự áp?
- Data fetching/BatchLoader có được request scope?
- Repository có `Pageable`/limit và index phù hợp?
- Cơ chế authorization trên query/mutation và field nhạy cảm?
- Timeout cho JPA/JDBC, HTTP clients và DB queries?
- Exception/GraphQL error handler có leak thông tin hay không?
- Controller HTTP và GraphQL cùng dùng một service nhưng áp quota khác nhau?
- Profile cấu hình runtime có thực sự bật giới hạn ở production?

### 23.2. SAST không nhìn thấy toàn bộ runtime cost

Một truy vấn có thể chậm do:
- Dữ liệu DB nhiều hơn dự kiến.
- Index không có, stats cũ hoặc query plan khác.
- Kết nối tới đối tác chậm.
- Cache cold hoặc contention.
- Tăng fan-out qua service mesh.
- Một tenant có cardinality lớn hơn tenant khác.

Do đó cần **DAST/integration tests và metrics** để hiệu chỉnh cost model. Nhưng một test trong staging nhỏ cũng không tự mô phỏng đủ production scale; phải diễn giải giới hạn bằng chứng.

## 24. Nên đưa những giới hạn nào vào thiết kế API?

Đề xuất một **hợp đồng kiểm soát** thay vì chỉ một cờ `maxDepth`.

| Lớp | Ví dụ policy | Phương pháp xác minh |
| --- | --- | --- |
| Input document | Max request body, parser/AST node budget | Unit test trước execution |
| Selection tree | Max depth, alias/field count | AST-based validator tests |
| Complexity | Weighted field cost, nested list multiplier | Cost estimator unit tests |
| List pagination | Default + max cho mọi collection | Resolver/integration tests |
| HTTP batching | Disable hoặc cap operations và aggregate cost | Transport tests |
| Authz | Operation/field/object permissions | Tests với nhiều principal |
| Per-principal/tenant | Cost units per window, concurrent budget | Simulated quota tests |
| Execution | Deadline, cancellation propagation | Mock slow resolver test |
| Backend | DB statement timeout, index, DataLoader | Integration/telemetry |
| Response | Size/streaming bounds | Serialization/result tests |
| Side effect | Mutation quota, idempotency, job queue limit | Sandbox tests |
| Observability | Metrics, logs, tracing, alert/kill switch | Controlled staging smoke tests |

Một GraphQL API **không nhất thiết cần bật mọi cơ chế** trong cùng cách thức. Lựa chọn phụ thuộc workload và rủi ro, nhưng phải ghi rõ **cái gì đã được cưỡng chế, ở tầng nào, trong bản triển khai nào**.

### 24.1. Pseudocode policy cho server

```yaml
# Mẫu mô tả nội bộ; KHÔNG phải YAML thực thi của GraphQL framework.
graphql_resource_policy:
  transport:
    require_approved_endpoint: true
    max_document_bytes: "set-per-app"
    http_batching: disabled_by_default

  validation:
    max_depth: 3
    max_aliases: 2
    max_estimated_cost: 30
    validate_fragments_and_variables: true
    reject_before_resolvers: true

  pagination:
    orders_first_max: 3
    items_first_max: 2
    require_default_and_hard_cap: true

  authorization:
    operation_and_field_policies: enforced
    object_and_tenant_policies: enforced

  runtime:
    per_principal_cost_budget: configured
    per_tenant_concurrency_limit: configured
    resolver_deadline: configured
    db_statement_timeout: configured
    downstream_cancellation: best_effort_with_verification

  observability:
    record_operation_name_and_cost: true
    redact_secrets_and_sensitive_variables: true
    alert_on_backend_fanout: true
```

**Các giá trị 3/2/30 chỉ là ví dụ cho bài học.** Không copy nguyên vào production: các schema thực có thể cần depth lớn hơn và cost weights phải hiệu chỉnh dựa trên load test được phê duyệt. Các khóa YAML đều là **ý định thiết kế**, không phải option của Apollo/GraphQL Java/ZAP mà có thể dùng trực tiếp.

## 25. Đo và báo cáo kết quả một cách có cơ sở

### 25.1. Chỉ số kỹ thuật nên lưu

| Chỉ số | Ý nghĩa |
| --- | --- |
| Operation name, schema revision | Xác định chính xác chức năng đã chạy |
| Principal alias, tenant scope | Chứng minh kết quả ở đúng quyền |
| Document hash | Gắn kết quả với query mà không phải log toàn bộ |
| Depth, aliases, estimated cost | Theo dõi các giới hạn pre-execution |
| Requested/returned item counts | Xác định cap đã có hiệu lực |
| Resolver count/duration | Hiểu chi phí ở tầng GraphQL |
| SQL query count/DB time | Phát hiện N+1 và query đắt |
| Downstream RPC count/time | Phát hiện fan-out |
| HTTP status + GraphQL errors | Đọc đúng kết quả |
| Timeout/cancel status | Kiểm resource cleanup |
| Concurrent/in-flight count | Giám sát budget runtime |
| Dataset size / fixture version | So sánh khi dữ liệu thay đổi |
| Deployment digest, tool version | Đối chiếu đúng bản build |
| Untested cases | Không tạo cảm giác bao phủ giả |

### 25.2. Tránh đánh giá p95 từ vài request

Nếu chỉ gửi 2–5 request an toàn, dữ liệu latency đủ để quan sát **một kịch bản smoke**, không đủ tin cậy để kết luận p95/p99 ở tải production. Kiểm hiệu năng cần:
- Kế hoạch load test riêng được phê duyệt.
- Representative data và workload.
- Đủ số mẫu, baseline và biến kiểm soát.
- Giới hạn tải, người giám sát và điểm dừng.

Bài này **không yêu cầu load test thực**. Người học có thể chứng minh validator reject **trước execution** bằng mock resolver và metric counter.

### 25.3. Mẫu báo cáo minh họa

```yaml
# Mô hình báo cáo; KHÔNG phải schema output của ZAP.
graphql_validation_run:
  environment: "isolated-staging"
  deployment_revision: "record-actual-image-digest"
  schema_revision: "record-actual-schema-hash"
  principal: "buyer-a-test"
  rules:
    depth: 3
    complexity: 30
    orders_page_max: 3
    items_page_max: 2
    batching: disabled
  observations:
    valid_query: "executed_within_budget"
    above_page_cap: "rejected_before_resolver"
    above_cost_cap: "rejected_before_resolver"
    role_denial: "verified_separately"
    db_query_count: "record-from-trace"
  scanner:
    tool: "OWASP ZAP + controlled API tests"
    errors: []
  outcome: "illustrative-only-not-executed"
  coverage_gaps:
    - "Production-scale concurrency not tested"
    - "GraphQL subscriptions not tested"
  credentials_or_pii_in_report: false
```

Khi test thật phải thay `illustrative-only-not-executed` bằng kết quả có bằng chứng. Không tạo báo cáo “đã chống DoS” chỉ từ phép kiểm ở ngưỡng nhỏ.

## 26. Những lỗi diễn giải thường gặp

### 26.1. “Đã giới hạn depth=5 nên hết nguy cơ”

Sai. Query nông có thể chứa nhiều aliases, list lớn hoặc field đắt. Cần cost, list caps, quotas và backend guards.

### 26.2. “Mỗi request chỉ được 1.000 item là đủ”

Chưa chắc. Một resolver có thể scan/sort hàng triệu rows để trả vài item; nested pagination cũng có thể nhân tổng work.

### 26.3. “Gateway có 100 requests/phút nên không ai lạm dụng GraphQL”

Một request có thể tiêu thụ hàng nghìn đơn vị công việc nếu thiếu query cost hoặc batching cap. Quota theo user/tenant và cost giúp phản ánh tốt hơn.

### 26.4. “Dùng DataLoader là không còn N+1 hay rò dữ liệu”

DataLoader có thể giảm N+1, nhưng không thay permission, batching cap hoặc cache isolation giữa tenant/principal.

### 26.5. “Disabled introspection nghĩa là API không bị lạm dụng”

Introspection chỉ giúp discover schema; client vẫn có thể biết operation từ ứng dụng, tài liệu hoặc traffic. Tắt introspection không thay depth/cost/authorization.

### 26.6. “Persisted query hash là allowlist an toàn”

Chỉ khi server **thực sự chỉ cho những operation được phê duyệt**, không cho đăng ký tùy ý và vẫn giới hạn variables/cost. APQ cache không mặc nhiên là allowlist.

### 26.7. “HTTP 200 nghĩa là query thành công”

GraphQL có thể trả `errors` với HTTP 200 và dữ liệu một phần. Phải parse payload và kiểm đúng contract.

### 26.8. “HTTP 504 nghĩa là timeout bảo vệ backend”

Không chắc. Database hoặc worker có thể vẫn chạy sau khi gateway ngừng đợi. Cần cancellation/DB timeout và trace.

### 26.9. “ZAP baseline không báo tức là GraphQL có query limits”

Baseline chưa chắc gửi operation lồng nhau hoặc có auth/variables. Không có alert không phải bằng chứng phòng vệ.

### 26.10. “Càng gửi nhiều query càng xác minh tốt”

Không phù hợp với kiểm thử có kiểm soát. Xác minh gần ngưỡng bằng **unit/integration tests**, một số request smoke được phê duyệt và giám sát side effect.

## 27. Kịch bản thực hành và phân tích

### Tình huống A — Query ngắn nhưng resolver rất đắt

```graphql
query GetReport {
  reportSummary {
    totalCents
  }
}
```

Resolver `reportSummary` quét bảng giao dịch rất lớn để tính tổng mỗi lần gọi.

**Phân tích:** depth thấp không ngăn chi phí DB. Gán weight phù hợp, cache/summarize nếu được phép, tối ưu DB/index và timeout. Test bằng mock hoặc dữ liệu staging có kiểm soát; không kích hoạt full scan trên production.

### Tình huống B — Một field lồng nhau có cardinality lớn

`orders(first:3)` có `items(first:2)`, nhưng resolver bỏ qua `first` ở nested field và tải toàn bộ items.

**Phân tích:** GraphQL variable/AST cost hợp lệ không chứng minh DB limit được thực thi. Kiểm repository và số rows query, sửa cap tại resolver/DB.

### Tình huống C — Hai alias tăng cost

Một operation có hai alias của cùng nhánh orders, mỗi nhánh estimated cost 26, trong khi max operation cost 30.

**Phân tích:** Nếu cost calculator tính hai nhánh phải tính aggregate cost; ví dụ 52 >30 nên từ chối. Nếu executor/cache gộp work thực, cần hiệu chỉnh estimator nhưng không bỏ qua alias hoàn toàn.

### Tình huống D — Dùng `operationName` để chọn operation

Một GraphQL document định nghĩa hai named operations, client đặt `operationName` trỏ vào operation nhẹ.

**Phân tích:** Theo GraphQL semantics thông thường, chỉ operation được chọn được execute, khác HTTP batching. Validation/cost policy cần kiểm điều kiện của operation được chọn và policy về document/fragment; không cộng mù quáng tất cả operations như đã được thực thi, cũng không bỏ qua giới hạn document size.

### Tình huống E — JSON array batching

Gateway giới hạn 10 HTTP requests/phút, GraphQL server hỗ trợ JSON-array batching mà không đặt cap.

**Phân tích:** Rate theo HTTP request có thể không phản ánh số operations; cần tắt batching hoặc giới hạn operations/aggregate cost và áp tenant quota.

### Tình huống F — API dùng cursor nhưng chậm

`orders(first:2, after:cursor)` đôi khi vẫn chậm vì filter/sort chưa có index.

**Phân tích:** Cursor không bảo đảm DB query nhẹ. Kiểm query plan, index, token/cursor validation và chi phí backend.

### Tình huống G — GraphQL chỉ trả 200 nhưng có errors

Request `orders(first:4)` vượt cap 3, server trả HTTP 200 với `errors[0].extensions.code="PAGE_LIMIT"` và `data:null`.

**Phân tích:** Nếu contract cho phép kiểu response này và resolver không chạy, giới hạn có thể hoạt động đúng. Test phải xem GraphQL payload và metric.

### Tình huống H — GraphQL trả 504 khi query chậm

Sau timeout ở gateway, DB tiếp tục chạy và giữ connection.

**Phân tích:** Đây chưa phải phòng vệ hiệu quả. Cần deadline/cancel propagation, DB statement timeout và giới hạn concurrency.

### Tình huống I — Tenant nhỏ pass, tenant lớn chậm

Cùng persisted operation và variables; tenant A có 50 orders, tenant B có 200.000 orders, resolver aggregate tốn nhiều thời gian hơn.

**Phân tích:** Data distribution và query plan ảnh hưởng actual cost. Điều chỉnh model, preaggregation và tenant quotas; không dựa duy nhất vào staging fixture nhỏ.

### Tình huống J — DataLoader cache được chia sẻ không an toàn

Một cache loader dùng chung nhiều requests/tenants chỉ key bằng order ID, không gắn tenant/permission context.

**Phân tích:** Đây còn có nguy cơ **BOLA/data leak**. Cần cache scope/key và authorization thích hợp; vấn đề resource và vấn đề phân quyền phải triage riêng.

### Tình huống K — Không có `first`, trả toàn bộ

Schema định nghĩa `orders(first: Int)`, caller bỏ `first`, resolver mặc định trả toàn bộ orders.

**Phân tích:** Thiếu default cap. Phải áp default server-side và max; complexity analysis cũng phải dùng assumed bounded cardinality.

### Tình huống L — Chỉ chặn alias count, không có cost

Server cho tối đa hai alias nhưng mỗi alias gọi field export rất đắt.

**Phân tích:** Alias count không thay field weight và budget. Cần auth/queue quota, cost estimator và side-effect policy.

### Tình huống M — Bị từ chối vì token hết hạn

Test query vượt cost nhận HTTP 401, nhóm đánh dấu cost validator pass.

**Phân tích:** Sai. 401 thường cho thấy authorization/authentication chặn trước. Healthcheck principal rồi thử lại trong scope; nếu không được, ghi inconclusive.

### Tình huống N — Scanner chỉ khám phá một URL

ZAP báo đã crawl `/graphql` và không có high alerts.

**Phân tích:** URL coverage không phản ánh operation/field/role/arguments/cost. Cần kịch bản có query documents đã phê duyệt.

### Tình huống O — Query hợp lệ tạo side effect khi đọc

Một `Query` field bị triển khai sai, tạo export job bất đồng bộ khi truy cập.

**Phân tích:** Query đọc không được giả định tuyệt đối vô hại. Kiểm business semantics, cô lập job/mock, không active scan cho đến khi kiểm soát side effect.

### Tình huống P — Subscription tồn tại lâu

Một ứng dụng GraphQL có subscriptions qua WebSocket, nhiều subscriber giữ kết nối trong thời gian dài.

**Phân tích:** Query depth trên request HTTP không đủ; cần connection/session limits, auth tại subscribe và khi đổi quyền, backpressure và message rate/size limits. Test với kết nối lab có giới hạn, không tạo nhiều subscriptions bừa bãi.

### Tình huống Q — Kết quả cost prediction lệch

Operation được ước lượng cost=20, DB trace cho thấy 80 truy vấn vì resolver có N+1.

**Phân tích:** Chi phí ước lượng chưa mô hình hóa backend. Sửa N+1 bằng batching phù hợp, điều chỉnh weight, thêm metrics và regression tests.

### Tình huống R — Query vượt ngưỡng bị reject nhưng server vẫn parse chậm

Một document không vượt độ sâu nhưng có rất nhiều node/fragment, khiến bước parse/validation tiêu tốn CPU trước khi complexity check.

**Phân tích:** Cần **input byte/token/AST node limits** và timeout/budget cho parse/validation. Kiểm ở unit lab bằng document nhỏ vượt một ngưỡng cấu hình nhỏ; không dùng document khổng lồ trên staging chung.

## 28. Bài thực hành thiết kế chính sách cho GraphQL orders API

Giả sử GraphQL schema sau chỉ dùng **dữ liệu giả**:

```graphql
type Query {
  orders(first: Int!): [Order!]!
  order(id: ID!): Order
  reportSummary: ReportSummary!
}

type Order {
  id: ID!
  totalCents: Int!
  items(first: Int!): [OrderItem!]!
}

type OrderItem {
  sku: String!
  priceCents: Int!
}

type ReportSummary {
  totalCents: Int!
}
```

### 28.1. Thiết kế policy thử nghiệm

| Nhóm | Policy lab |
| --- | --- |
| Query depth | Max 3 (không tính root) |
| Estimated complexity | Max 30 |
| `orders(first:)` | 1–3 |
| `items(first:)` | 1–2 |
| Aliases | Max 2 |
| JSON-array batching | Không cho phép |
| `reportSummary` | Chỉ role `REPORT_READ`, field weight riêng |
| Database | Chỉ có records giả và instrumentation |
| Test execution | Unit tests trước, staging smoke tests sau khi được duyệt |

**Câu hỏi 1:** Query orders 3 × items 2 có cost bao nhiêu theo công thức mục 7?

**Đáp án:** 26. Depth 3. Nếu không có điều kiện khác, hợp lệ trong lab.

**Câu hỏi 2:** Nếu client yêu cầu `orders(first:4)`?

**Đáp án:** Vượt cap 3; validation nên từ chối trước khi resolver gọi DB.

**Câu hỏi 3:** Hai alias giống nhánh cost 26?

**Đáp án:** Tổng estimated cost theo mô hình minh họa = 52; vượt budget 30, dù alias count 2 không vượt cap.

**Câu hỏi 4:** Có cần chặn `reportSummary` chỉ vì nó có depth 2?

**Đáp án:** Không chỉ theo depth; phải xem quyền `REPORT_READ`, backend cost và weight/timeout của field.

**Câu hỏi 5:** ZAP baseline không có alert, kết luận?

**Đáp án:** Không đủ bằng chứng. Cần request cụ thể với variables, auth, oracle, response/errors và metrics.

**Câu hỏi 6:** Query vượt budget bị 401, kết luận?

**Đáp án:** Chưa kiểm được budget; cần session/role hợp lệ, sau đó mới test.

**Câu hỏi 7:** Query bị từ chối nhưng DB query count tăng?

**Đáp án:** Cần điều tra việc validator chạy sau resolver, async side effects hoặc instrumentation/trace bị trộn. Không kết luận từ chối đúng chỉ từ response.

### 28.2. Đề bài nộp thực hành

Hãy tạo một **test plan bằng bảng**, không cần tạo tải thật:

| ID | Operation | Principal | Depth/cost/page | Expected | Actual | Backend calls | Kết luận |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | `orders(first:2)` | buyer test | Trong cap | Cho phép | Chưa chạy | Chưa đo | Not tested |
| A2 | `orders(first:4)` | buyer test | Vượt page cap | Từ chối sớm | Chưa chạy | Chưa đo | Not tested |
| A3 | Two aliases, cost 52 | buyer test | Vượt cost | Từ chối sớm | Chưa chạy | Chưa đo | Not tested |
| A4 | `reportSummary` | buyer không có role | Độ sâu nhỏ | Từ chối authz | Chưa chạy | Chưa đo | Not tested |
| A5 | `reportSummary` | support có role | Theo policy riêng | Được phép trong quota | Chưa chạy | Chưa đo | Not tested |

Điền `Actual` **chỉ sau khi có bằng chứng**. Với kịch bản chưa chạy, không đánh dấu pass.

## 29. Checklist đánh giá GraphQL resource abuse

### Preflight và thiết kế

- [ ] Biết GraphQL endpoint, framework, schema version và artifact đang triển khai.
- [ ] Có owner phê duyệt host, operation, principal, data và thời hạn kiểm thử.
- [ ] Đã xác định operations/fields/resolvers nhạy cảm, gồm pagination và mutation có side effect.
- [ ] Biết giới hạn theo **byte/AST/depth/aliases/cost/page/batching**, không chỉ một con số max depth.
- [ ] Biết quota theo principal, tenant và concurrency.
- [ ] Có chi phí tối thiểu của field/DB/RPC và cách hiệu chỉnh từ telemetry.
- [ ] Có data seed giả, sandbox downstream và cơ chế cleanup.
- [ ] Có test plan với control, near-boundary tests và điều kiện dừng.
- [ ] Không dùng query khổng lồ, flood, stress thật hoặc payload ngoài phạm vi.

### Khi kiểm thử

- [ ] Dùng parser/schema/variables thật, không tin metadata `estimatedCost` từ client.
- [ ] Tính fragments/aliases/inline selections theo công cụ có khả năng thực thi đúng.
- [ ] Kiểm `first`/`last` và default cap ở mọi resolver list.
- [ ] Kiểm cost aggregate cho các nhánh, batching và operations được chọn.
- [ ] Xác minh query vượt ngưỡng bị từ chối **trước resolver/backend**.
- [ ] Kiểm response `data` và `errors`, không chỉ HTTP status.
- [ ] Xác minh principal/role/tenant và so sánh với permission oracle.
- [ ] Theo dõi DB queries, RPC fan-out và cancellation khi dùng mock/staging.
- [ ] Không tự gọi HTTP 504/timeout là phòng vệ thành công.
- [ ] Dừng khi có side effect hoặc bất thường hạ tầng.
- [ ] Redact access token, query variables nhạy cảm và GraphQL response data.

### Khi sửa và báo cáo

- [ ] Có hard cap pagination tại server và DB query thực.
- [ ] Có depth/complexity/alias/AST limits trước execution khi phù hợp.
- [ ] Có cost weights dựa trên danh sách và backend cost thực.
- [ ] DataLoader/batching giảm N+1 và không lộ dữ liệu giữa principal/tenant.
- [ ] Có timeout, cancellation, concurrency limits và resource cleanup thật.
- [ ] Có cost-aware quota/rate limits, không chỉ request count.
- [ ] Field/operation authorization được thực thi trước tác vụ đắt.
- [ ] Có unit/integration regression với truy vấn sát ngưỡng và role khác nhau.
- [ ] Đối chiếu SAST Semgrep/CodeQL, DAST ZAP và metrics đúng deployment revision.
- [ ] Phân biệt confirmed, false positive, inconclusive, scanner error và untested.
- [ ] Lưu chính sách limits, tools/versions, phạm vi, expected/actual và coverage gaps.
- [ ] Không gọi “đã chống DoS” khi chỉ hoàn thành vài smoke tests nhỏ.

### Ghi nhớ

- **GraphQL gom nhiều bề mặt sau một URL**. Đánh giá theo **operation/field/resolver/arguments/role**, không chỉ số endpoint.
- **Depth cap quan trọng nhưng không đủ**: breadth, aliases, fragments, pagination, batching và resolver cost cũng quyết định tài nguyên.
- **Cost estimation là mô hình**; cần kết hợp giới hạn runtime, quota, DB timeout và telemetry.
- **N+1/DataLoader là bài toán hiệu năng có ảnh hưởng bảo mật** khi một request có thể nhân số query/RPC; batching phải tôn trọng tenant/permission.
- **GraphQL errors và HTTP status không tương đương**; test phải xem cả `data/errors` và backend side effect.
- **Semgrep/CodeQL** giúp phát hiện nơi cần review; **ZAP/DAST** xác minh một phần hành vi thực tế, nhưng không tự biết cost budget và business oracle.
- **Kiểm thử có kiểm soát** nghĩa là dùng **ngưỡng nhỏ, unit/mock test, staging cô lập, request budget, điểm dừng và dữ liệu giả** — không tạo tải phá hoại để “thử sức”.
