# Range limit trong Input Validation: kiểm soát miền giá trị tại ranh giới tin cậy

Trong ứng dụng, một đầu vào không tin cậy có thể là số lượng sản phẩm, trang kết quả, khoảng thời gian báo cáo, độ dài nội dung, số phần tử trong danh sách hoặc kích thước file. Nếu ứng dụng chỉ kiểm tra kiểu mà không kiểm soát **phạm vi giá trị** (range limit), dữ liệu có thể gây lỗi nghiệp vụ, tràn số, truy vấn tốn tài nguyên, cấp phát bộ nhớ quá mức hoặc làm hệ thống xử lý những tổ hợp không được thiết kế.

Trong phạm vi **Application Security – Injection Prevention**, range limit là một lớp **input validation** nhằm giới hạn dữ liệu trước khi nó chạm đến các thành phần có quyền diễn giải hay thực thi. Tuy nhiên, range limit **không tự ngăn SQL injection, command injection, XSS hoặc prompt injection**: một chuỗi ngắn vẫn có thể chứa cú pháp nguy hiểm. Biện pháp chống injection tại điểm sử dụng như parameterized query, API không qua shell, output encoding và kiểm tra quyền vẫn là bắt buộc.

Bài học tập trung vào cách chọn, áp dụng và kiểm thử giới hạn phạm vi một cách chính xác, nhất quán và có thể giải thích được.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt kiểm tra **kiểu**, **format**, **range**, **quan hệ giữa các field** và **ủy quyền nghiệp vụ**.
- Xác định giới hạn thích hợp cho số, chuỗi, mảng, ngày giờ, kích thước request, độ sâu đối tượng và số bước xử lý.
- Nhận ra lỗi kiểm tra range do ép kiểu, dấu âm, số không an toàn, làm tròn, Unicode, chuẩn hóa và khác biệt đơn vị.
- Thiết kế các lớp giới hạn ở API, parser, domain/service, database và job xử lý bất đồng bộ.
- Áp dụng range limit mà không nhầm nó với cơ chế tách dữ liệu khỏi cú pháp tại SQL, HTML, shell hay LLM.
- Viết kiểm thử boundary value và kiểm thử phát hiện hành vi tiêu hao tài nguyên.

## 2. Range limit là gì?

**Range limit** là ràng buộc một đầu vào phải nằm trong miền giá trị đã xác định trước, có thể là miền liên tục hoặc tập giá trị hữu hạn.

Với số lượng hàng hóa, một quy tắc có thể là:

\[
1 \leq \text{quantity} \leq 1000
\]

Với kích thước trang API:

\[
1 \leq \text{pageSize} \leq 100
\]

Với thời gian truy vấn báo cáo:

\[
0 \leq \text{endTime} - \text{startTime} \leq 90\ \text{ngày}
\]

Những quy tắc trên chỉ là **ví dụ**. Ngưỡng thực tế phải xuất phát từ yêu cầu nghiệp vụ, khả năng xử lý, mô hình dữ liệu, hợp đồng API và các giới hạn của dịch vụ phụ thuộc.

### 2.1. Phân biệt các lớp kiểm tra

| Loại kiểm tra | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- |
| Kiểu dữ liệu | Giá trị là loại nào? | **quantity** phải là số nguyên |
| Format/cú pháp | Giá trị có đúng cấu trúc? | Mã đơn khớp pattern hoặc ngày theo ISO 8601 |
| Range limit | Giá trị nằm trong ngưỡng cho phép? | **quantity** từ 1 đến 1000 |
| Kiểm tra tương quan | Các field có hợp lệ khi xét cùng nhau? | **startAt** trước **endAt**, chênh không quá 90 ngày |
| Ngữ nghĩa nghiệp vụ | Giá trị có phù hợp trạng thái hệ thống? | Số lượng không vượt tồn kho có thể bán |
| Authorization | Người gọi được làm thao tác này không? | Tài khoản được xem báo cáo của tenant tương ứng |
| An toàn tại sink | Dữ liệu được sử dụng thế nào? | Query dùng parameter; HTML dùng output encoding |

Một request có thể vượt qua tất cả kiểm tra số lượng mà vẫn không có quyền cập nhật đơn hàng. Ngược lại, một request do quản trị viên gửi có thể chứa giá trị khiến parser hay database quá tải. Các lớp kiểm soát giải quyết những vấn đề khác nhau.

### 2.2. Giới hạn dưới, trên, bao gồm và loại trừ

Cần ghi rõ quy tắc có cho phép giá trị bằng ngưỡng hay không:

| Quy tắc | Ký hiệu | Ví dụ |
| --- | --- | --- |
| Khoảng đóng | **[min, max]** | Tuổi từ 0 đến 120, kể cả 0 và 120 |
| Khoảng mở | **(min, max)** | Giá trị phải lớn hơn 0 và nhỏ hơn 1 |
| Nửa mở | **[start, end)** | Mốc thời gian bắt đầu được tính, mốc kết thúc không tính |
| Tập rời rạc | **{10, 25, 50, 100}** | Các lựa chọn pageSize được API công bố |

Đối với khoảng thời gian, mô hình **[startAt, endAt)** thường tiện cho phân trang theo thời gian và báo cáo không chồng lặp, nhưng phải công bố rõ trong hợp đồng. Không tự đổi từ khoảng đóng sang khoảng nửa mở ở một service mà không cập nhật các nơi gọi nó.

## 3. Vì sao range limit quan trọng trong phòng chống injection?

Injection xuất hiện khi dữ liệu không tin cậy bị hiểu như **cú pháp hay chỉ thị** ở một thành phần đích. Range limit giúp làm hẹp miền dữ liệu đầu vào, hạn chế sai kiểu, kích thước và chi phí xử lý; nhưng nó không thay đổi quy tắc phân tích cú pháp của sink.

Xét hai ví dụ:

~~~typescript
// Giới hạn độ dài không làm phép nối SQL trở nên an toàn.
if (orderId.length <= 40) {
  await db.query(
    "SELECT * FROM orders WHERE external_id = '" + orderId + "'"
  );
}

// Cấu trúc truy vấn phải cố định, giá trị được bind riêng.
await db.query(
  "SELECT * FROM orders WHERE external_id = $1",
  [orderId]
);
~~~

Một chuỗi đủ ngắn vẫn có thể chứa ký tự làm đổi cấu trúc truy vấn. Trái lại, khi query đã được tham số hóa, giới hạn độ dài của **orderId** vẫn có giá trị: nó giúp tránh dữ liệu sai hợp đồng, truy vấn quá nặng, storage bất thường và phản hồi lỗi khó đoán.

Quan hệ đúng giữa các lớp:

~~~mermaid
flowchart TD
    A["Input không tin cậy<br/>API, form, file, partner, queue"] --> B["Giới hạn byte, số phần tử,<br/>timeout tại ingress/parser"]
    B --> C["Parse và kiểm tra kiểu/format"]
    C --> D["Range limit và quan hệ giữa field"]
    D --> E["Kiểm tra quyền và quy tắc nghiệp vụ"]
    E --> F["Giá trị domain hợp lệ"]
    F --> S1["SQL/NoSQL:<br/>tham số hóa, allowlist"]
    F --> S2["Shell/process:<br/>API đối số riêng"]
    F --> S3["HTML/template:<br/>encoding, template cố định"]
    F --> S4["LLM/agent:<br/>dữ liệu tách chỉ thị, giới hạn quyền"]
~~~

Giới hạn cần thực thi **ở đầu vào** để tránh công việc không cần thiết và **ở các điểm tiêu thụ** để bảo đảm mỗi service không tin tuyệt đối rằng tầng trước đã kiểm tra đúng.

## 4. Những loại range cần xác định

### 4.1. Giá trị số

Các giá trị số thường gặp là **quantity**, **price**, **percentage**, **page**, **offset**, **retryCount**, **rating**, **priority**. Một quy tắc số đầy đủ cần trả lời:

1. Đây là số nguyên, số thập phân hay số nguyên độ chính xác lớn?
2. Có chấp nhận số âm, 0, số thập phân, số mũ hay số có dấu **+** không?
3. Giới hạn nhỏ nhất/lớn nhất có bao gồm ngưỡng?
4. Đơn vị là gì: đồng, cent, byte, millisecond hay second?
5. Giá trị có thể gây tràn số ở ngôn ngữ lập trình, database hoặc downstream API không?
6. Khi vượt ngưỡng thì từ chối hay có quy tắc làm tròn/giảm tải được công bố?

Ví dụ, **pageSize = -1** có thể vô tình bị hiểu thành “không giới hạn” ở một số thư viện; **pageSize = 1000000000** có thể tạo truy vấn nặng; **quantity = 0** có thể hợp lệ trong chỉnh sửa giỏ hàng nhưng không hợp lệ trong thao tác thêm mới. Không thể chọn ngưỡng dựa trên tên field mà bỏ qua ngữ cảnh.

### 4.2. Độ dài chuỗi

Độ dài của **username**, **searchTerm**, **filename**, **description**, **filterExpression** hoặc **prompt** nên được xét trên nhiều thước đo:

| Cách đo | Cần thiết khi | Điểm dễ nhầm |
| --- | --- | --- |
| Byte sau UTF-8 encoding | HTTP body, DB byte limit, queue, storage | Một ký tự Unicode có thể chiếm nhiều byte |
| UTF-16 code unit | API **String.length** của JavaScript | Ký tự ngoài BMP có thể chiếm hai code unit |
| Unicode code point | Ràng buộc kỹ thuật theo ký tự Unicode | Một ký tự người nhìn thấy có thể gồm nhiều code point |
| Grapheme cluster | Giới hạn ký tự hiển thị trong UI | Dấu kết hợp và emoji ghép khiến cách đếm phức tạp |
| Độ dài sau normalization | So sánh ID hoặc text chuẩn hóa | Normalize/trim có thể thay đổi kết quả kiểm tra |

Ví dụ trong JavaScript:

~~~javascript
const value = "😀";
console.log(value.length);                  // 2 UTF-16 code units
console.log([...value].length);             // 1 Unicode code point
console.log(Buffer.byteLength(value, "utf8")); // 4 bytes
~~~

Nếu hợp đồng quy định **tối đa 200 byte UTF-8**, không được chỉ kiểm tra **value.length <= 200**. Nếu giới hạn là “200 ký tự nhìn thấy” thì cần thuật toán đếm grapheme phù hợp; không dùng byte length để thay thế.

### 4.3. Số lượng phần tử và độ sâu

Đối với JSON, danh sách và dữ liệu lồng nhau, cần giới hạn:

- Số trường và phần tử của object/array.
- Kích thước mỗi phần tử và tổng kích thước payload.
- Độ sâu cấu trúc; số nút, số liên kết hoặc số cạnh nếu là đồ thị.
- Số yêu cầu con tạo ra sau khi expansion.
- Số điều kiện filter, giá trị trong mệnh đề **IN**, số ID batch.
- Số file, part, field và tổng byte multipart.

Một list 100 phần tử nhưng mỗi phần tử lại chứa list 100 phần tử có thể dẫn đến 10.000 mục thực tế. Nếu xử lý đệ quy hoặc nhân tổ hợp, chỉ giới hạn độ dài mảng ở tầng ngoài là chưa đủ.

### 4.4. Khoảng thời gian

Các field **from**, **to**, **expiresAt**, **createdBefore**, **retentionDays** cần xem xét:

- Mốc bắt đầu và kết thúc có thứ tự hợp lệ.
- Khoảng truy vấn tối đa, ví dụ 90 ngày.
- Timezone và thời điểm chuyển đổi sang UTC.
- Giá trị quá xa quá khứ/tương lai.
- Ngữ nghĩa ngày lịch so với thời lượng cố định: “1 ngày” theo lịch địa phương có thể khác 24 giờ tại vùng có chuyển giờ mùa.
- Độ chính xác giây, millisecond, microsecond của các hệ thống liên quan.

Nếu yêu cầu nghiệp vụ là “90 ngày theo lịch” thì không mặc nhiên thay bằng **90 × 24 giờ**. API phải quy định rõ loại khoảng được đo.

### 4.5. Giới hạn tài nguyên và khối lượng xử lý

Một range limit an toàn thường phải kết hợp với quota, rate limit và timeout:

| Tài nguyên | Ví dụ giới hạn | Cách bảo vệ bổ sung |
| --- | --- | --- |
| Request body | 64 KiB cho JSON tìm kiếm | Edge/server limit trước khi parse |
| Upload file | 5 MiB mỗi file | Tổng body, số part, streaming và concurrency |
| Kết quả truy vấn | Tối đa 100 bản ghi/trang | DB query timeout, index, pagination |
| Batch ID | Tối đa 200 ID/lượt | Giới hạn tổng byte và số query phụ |
| Regex/filter | Độ dài biểu thức và số điều kiện | Parser an toàn, tránh regex có độ phức tạp quá cao |
| Job đồng bộ | Tối đa 1.000 bản ghi một batch | Queue quota, timeout, backpressure |
| Giải nén | Tổng byte, số entry, độ sâu | Sandbox và kiểm tra đường dẫn archive |

Giới hạn cố định ở request không phải cam kết rằng công việc sẽ rẻ. Một yêu cầu nhỏ có thể gây truy vấn full scan hoặc expansion lớn; cần đo **chi phí ở bước thực thi**.

## 5. Thứ tự xác thực chuẩn và những quyết định quan trọng

Một pipeline thích hợp cho input không tin cậy:

1. **Đặt hạn mức tài nguyên sớm:** kích thước body, timeout, số part và số request đồng thời, trước khi tải toàn bộ vào RAM.
2. **Parse theo định dạng đã thỏa thuận:** JSON, form, CSV, multipart hoặc protocol khác; từ chối dữ liệu lỗi cú pháp.
3. **Kiểm tra kiểu và cấu trúc:** số phải là số, chuỗi phải là chuỗi, object không được giả thành chuỗi.
4. **Chuẩn hóa có chủ đích:** ví dụ trim cho từ khóa tìm kiếm; không tự động trim hoặc đổi Unicode cho những giá trị cần giữ nguyên byte.
5. **Kiểm tra range:** min/max, độ dài/byte, số phần tử, độ sâu, cửa sổ thời gian và liên hệ giữa các field.
6. **Kiểm tra nghiệp vụ và quyền:** đối tượng thuộc người gọi, trạng thái cho phép, số lượng không vượt quota/tồn kho.
7. **Áp dụng an toàn tại sink:** dữ liệu được bind vào SQL, escape đúng HTML context hoặc truyền như argument riêng cho process; không nối vào cú pháp.
8. **Phòng thủ tại downstream:** DB constraint, service limit, timeout và quota để chống khác biệt giữa các đường gọi.

Không phải mọi bước đều có thể chờ đến cuối pipeline. Những hạn mức như **request body**, **multipart part count** và **decompression budget** phải được thực thi trong khi đọc/giải mã vì dữ liệu có thể làm cạn tài nguyên trước khi kịp tới validation nghiệp vụ.

### Chuẩn hóa trước hay sau khi kiểm tra?

Giả sử trường **searchTerm** cho phép trim khoảng trắng:

- Trước khi trim, phải có **hard byte limit** để không nhận chuỗi cực lớn.
- Sau khi trim, kiểm tra **min/max** theo ngữ nghĩa mà API công bố.
- Nếu biến đổi khác có thể làm chuỗi dài hơn hoặc thay đổi nghĩa, kiểm tra lại ràng buộc bị ảnh hưởng sau biến đổi.

Với **mã định danh**, normalization phải được thiết kế nhất quán với DB và chữ ký giao thức. Không tự đổi chữ hoa/thường, bỏ dấu, decode URL nhiều lần hoặc trim giá trị dùng để xác thực mà không có đặc tả chung; các dạng biểu diễn khác nhau có thể gây lỗi phân quyền hoặc bypass validation.

## 6. Ví dụ TypeScript/Express: giới hạn page, pageSize và category

Giả sử một API chỉ cho phép truy vấn danh sách đơn hàng trong cùng partner với những quy tắc sau:

| Field | Kiểu | Range | Ghi chú |
| --- | --- | --- | --- |
| **page** | Số nguyên JSON | Từ 1 đến 100 | Đếm trang từ 1 |
| **pageSize** | Số nguyên JSON | Từ 1 đến 100 | Không có chế độ “không giới hạn” |
| **category** | Chuỗi tùy chọn | 1–40 UTF-16 code units sau trim; tối đa 80 byte UTF-8 | Chỉ dùng làm giá trị so sánh |
| **partnerId** | Không lấy từ body | Theo người gọi đã xác thực | Kiểm tra quyền ở server |

Đoạn code minh họa dùng **Zod** để kiểm tra schema, **Express** để nhận JSON và thư viện **pg** để thực thi SQL với tham số. Mục đích là thể hiện range validation và ranh giới cú pháp; ứng dụng thực tế cần cấu hình xác thực, quan sát vận hành và xử lý lỗi phù hợp.

~~~typescript
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();

const requestSchema = z.object({
  page: z.number().int().min(1).max(100),
  pageSize: z.number().int().min(1).max(100),
  category: z.string()
    .trim()
    .min(1)
    .max(40)
    .refine((v) => Buffer.byteLength(v, "utf8") <= 80, {
      message: "category exceeds byte limit"
    })
    .optional()
}).strict();

app.post(
  "/api/orders/search",
  express.json({ limit: "16kb", strict: true }),
  async (req, res, next) => {
    const result = requestSchema.safeParse(req.body);
    if (!result.success) {
      return res.status(422).json({ error: "invalid_search_input" });
    }

    // Giả định middleware authn/authz trước endpoint đã xác định
    // partnerId từ credential, không tin trường tự khai trong body.
    const partnerId = res.locals.partnerId as string | undefined;
    if (!partnerId) return res.sendStatus(401);

    const { page, pageSize, category } = result.data;
    const offset = (page - 1) * pageSize; // 0..9900 theo range đã chọn

    try {
      const rows = await db.query(
        "SELECT id, category, created_at " +
        "FROM orders " +
        "WHERE partner_id = $1 " +
        "AND ($2::text IS NULL OR category = $2) " +
        "ORDER BY created_at DESC, id DESC " +
        "LIMIT $3 OFFSET $4",
        [partnerId, category ?? null, pageSize, offset]
      );

      return res.status(200).json({
        page,
        pageSize,
        items: rows.rows
      });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

**Điều cần chú ý:**

- **z.number()** từ chối chuỗi chứa số và các kiểu khác. Tầng gửi HTTP phải gửi JSON number đúng hợp đồng; không tự ép chuỗi không rõ nghĩa thành số.
- **int(), min(), max()** khống chế page/pageSize. Với các ngưỡng nhỏ này, số nằm chắc trong miền số nguyên an toàn của JavaScript.
- **.strict()** từ chối field lạ, ngăn việc lấy nguyên request body rồi chuyển sang thao tác nghiệp vụ ngoài hợp đồng.
- **.trim()** là quy tắc nghiệp vụ dành riêng cho category. **max(40)** trong JavaScript/Zod đo chiều dài chuỗi kiểu UTF-16; **Buffer.byteLength** kiểm tra thêm giới hạn byte. Không gọi đó là “40 ký tự hiển thị”.
- Giới hạn **16kb** ở parser là lớp bảo vệ sớm; hệ thống vẫn cần giới hạn từ proxy và quota/concurrency phù hợp.
- **partnerId** được lấy từ identity của server. Việc body hợp lệ không chứng minh quyền xem dữ liệu của tenant khác.
- **LIMIT** và **OFFSET** được truyền bằng tham số như các giá trị, không ghép chuỗi; category cũng là tham số. Giới hạn page/pageSize giúp tránh yêu cầu lấy quá nhiều hàng.
- Truy vấn thật cần index và timeout phù hợp. Với dữ liệu lớn, **keyset/cursor pagination** thường tránh chi phí offset sâu tốt hơn, nhưng cursor cũng cần validate độ dài, cấu trúc, quyền và phạm vi sử dụng.

**Lưu ý:** Đây là ví dụ minh họa. Nếu dùng query string thay cho JSON body, các giá trị ban đầu thường là chuỗi; cần parse tường minh và xử lý trường hợp query parameter lặp, khoảng trắng, ký hiệu số, giá trị rỗng theo một hợp đồng riêng.

## 7. Cẩn trọng với ép kiểu và số đặc biệt

### 7.1. Không dùng chuyển đổi kiểu quá rộng

JavaScript cho kết quả sau:

~~~javascript
Number("")       // 0
Number("   ")    // 0
Number(true)     // 1
Number("0x10")   // 16
parseInt("12xyz", 10) // 12
~~~

Nếu API yêu cầu số nguyên thập phân từ 1 đến 100, những chuyển đổi này có thể vô tình chấp nhận đầu vào khác hợp đồng.

Đối với query string, có thể dùng một parser có quy tắc rõ ràng:

~~~typescript
function parsePage(input: unknown): number | null {
  if (typeof input !== "string") return null;

  // Chỉ nhận chữ số ASCII thập phân, không dấu +/-, không khoảng trắng.
  if (!/^[1-9][0-9]{0,2}$/.test(input)) return null;

  const value = Number(input);
  if (!Number.isSafeInteger(value)) return null;
  if (value < 1 || value > 100) return null;

  return value;
}
~~~

Hàm này cố tình không chấp nhận **"01"** và **" 1 "**. Nếu hợp đồng muốn chấp nhận những dạng đó, cần nói rõ và điều chỉnh quy trình parse nhất quán. Sau khi parse, tất cả downstream nên nhận kiểu domain đã được kiểm tra, tránh parse lại bằng cách khác.

### 7.2. NaN, Infinity và số âm

Trong JavaScript, **NaN**, **Infinity** và **-Infinity** có kiểu **number** nhưng không phải giá trị hữu hạn. JSON chuẩn không biểu diễn trực tiếp các giá trị này; chúng vẫn có thể xuất hiện ở nguồn khác hoặc trong tính toán nội bộ.

~~~typescript
function isAllowedPercentage(value: unknown): value is number {
  return typeof value === "number"
    && Number.isFinite(value)
    && value >= 0
    && value <= 100;
}
~~~

Nếu yêu cầu là số nguyên, thêm **Number.isSafeInteger** hoặc kiểu số phù hợp. Không chỉ viết **value < min || value > max** rồi coi mọi giá trị còn lại hợp lệ: **NaN** không thỏa cả hai phép so sánh, có thể lọt qua kiểu kiểm tra sai.

### 7.3. Số nguyên vượt độ chính xác an toàn

JavaScript Number chỉ biểu diễn chính xác mọi số nguyên trong khoảng:

\[
-(2^{53}-1) \leq n \leq 2^{53}-1
\]

Khi JSON chứa số nguyên vượt miền an toàn, giá trị có thể đã bị làm tròn ngay lúc parse. Chỉ gọi **Number.isSafeInteger** sau JSON.parse giúp từ chối số không an toàn, nhưng không khôi phục chính xác chữ số ban đầu nếu parser đã làm tròn.

Với ID, số tiền nhỏ nhất, sequence number hoặc giá trị số nguyên lớn cần giữ nguyên chính xác, nên định nghĩa **chuỗi chữ số thập phân** ở wire format, kiểm tra regex/độ dài rồi chuyển sang **BigInt** hoặc thư viện decimal phù hợp và so sánh theo domain. Không ép một ID rất lớn qua Number rồi lưu lại.

### 7.4. Tiền tệ và số thập phân

Dùng binary floating point cho tiền dễ phát sinh sai số; ví dụ **0.1 + 0.2** không ra đúng **0.3** trong nhiều môi trường JavaScript. Chính sách an toàn có thể yêu cầu:

- Nhận giá trị tiền theo **minor unit** dạng số nguyên (ví dụ số đồng hoặc số cent, tùy tiền tệ).
- Hoặc nhận chuỗi decimal với precision/scale cố định, parse bằng decimal library.
- Kiểm tra min/max **sau khi chuyển sang đơn vị chuẩn**, đồng thời kiểm tra hệ số chuyển đổi và nguy cơ tràn số.
- Ràng buộc bổ sung ở database, ví dụ **NUMERIC(12,2)** và **CHECK** cho miền hợp lệ.

Không tự động làm tròn một khoản tiền ngoài hợp đồng để khiến nó “lọt range”; cần chính sách làm tròn được công bố và thử nghiệm.

## 8. Range limit cho thời gian và các field liên quan

Giả sử API báo cáo nhận **from** và **to** theo thời điểm ISO 8601 có offset. Những quy tắc điển hình gồm:

- Hai field cùng xuất hiện hoặc cùng vắng mặt theo hợp đồng.
- Parse thành instant hợp lệ; loại thời điểm không thể biểu diễn.
- **from < to** nếu khoảng nửa mở cần ít nhất một đơn vị thời gian.
- Khoảng không vượt 90 ngày theo định nghĩa đã thỏa thuận.
- Thời điểm không nằm ngoài giai đoạn dữ liệu hệ thống được phép cung cấp.
- User có quyền xem tài nguyên/tenant trong khoảng đó.

Ví dụ logic (đo thời lượng tuyệt đối, không đo ngày lịch):

~~~typescript
const MAX_WINDOW_MS = 90 * 24 * 60 * 60 * 1000;

function validTimeWindow(from: Date, to: Date): boolean {
  const startMs = from.getTime();
  const endMs = to.getTime();

  return Number.isFinite(startMs)
    && Number.isFinite(endMs)
    && startMs < endMs
    && endMs - startMs <= MAX_WINDOW_MS;
}
~~~

Hàm này **chưa** kiểm tra chuỗi đầu vào có format ISO 8601 đúng, chưa giới hạn khoảng ngày được phép và chưa kiểm tra quyền. Những kiểm tra đó thuộc các lớp khác. Không trộn timestamp theo **second** với timestamp theo **millisecond**, vì khác biệt 1.000 lần có thể vô hiệu hóa các giới hạn hoặc làm hết hạn sai.

Nếu hệ thống áp dụng “tối đa 90 ngày lịch” thay vì 90 × 24 giờ, cần so sánh theo lịch và timezone được xác định trong hợp đồng.

## 9. Độ dài, Unicode và cách tránh validate sai thứ tự

### 9.1. Đếm đúng thứ cần giới hạn

Xét một chính sách nhập chú thích:

| Chính sách | Cách đo đúng |
| --- | --- |
| Tối đa 1 KiB của UTF-8 | **Buffer.byteLength(text, "utf8") <= 1024** |
| Tối đa 100 code point | **[...text].length <= 100**, với đầu vào Unicode hợp lệ |
| Tối đa 100 grapheme hiển thị | Dùng bộ phân đoạn grapheme theo Unicode, ví dụ **Intl.Segmenter** khi được hỗ trợ |
| Tối đa 100 ký tự ở trường **VARCHAR** | Xác nhận semantics của database/driver và kiểu cột cụ thể |
| Tối đa 100 đơn vị UTF-16 trong JavaScript | **text.length <= 100** |

Để tính chính xác số byte đã nhận, cần cân nhắc **byte thô trước decode** và bộ giải mã UTF-8 cấu hình từ chối byte không hợp lệ. Một số phép chuyển đổi chuỗi có thể thay chuỗi byte lỗi bằng ký tự thay thế; kiểm tra sau bước đó sẽ đo dữ liệu đã biến đổi, không còn là byte ban đầu.

### 9.2. Tránh cắt bừa dữ liệu

Tự động cắt chuỗi đến 100 ký tự có thể thay đổi khóa định danh, chữ ký, đường dẫn hoặc điều kiện phân quyền. Hai tên khác nhau có thể bị cắt thành một tên; một query có thể bị biến thành dạng khác mà user không yêu cầu. Với dữ liệu có tính định danh hoặc an ninh, **từ chối và báo lỗi cụ thể** thường dễ kiểm soát hơn.

Với nội dung tự do như phần xem trước mô tả, việc cắt ngắn có thể là tính năng trình bày, nhưng đó phải là bước riêng và không được thay thế lưu trữ/validation của dữ liệu gốc.

### 9.3. Regex không thể thay mọi range

Regex hữu ích để giới hạn tập ký tự và định dạng, nhưng một biểu thức phức tạp có thể có hiệu năng rất kém trên chuỗi dài. Vì thế, hãy giới hạn **byte và độ dài trước khi chạy** regex tốn tài nguyên, chọn parser/regex có độ phức tạp phù hợp, và kiểm tra số lượng phần tử sau parse.

Không tạo regex từ chuỗi do người dùng gửi để chạy trên dữ liệu lớn mà thiếu kiểm soát. Range của **pattern length** đơn lẻ chưa đảm bảo an toàn nếu nội dung pattern có cấu trúc dẫn đến catastrophic backtracking.

## 10. Bảo vệ tại nhiều tầng và sự nhất quán

Chỉ validate ở frontend là không đủ vì người gọi có thể gửi request trực tiếp. Chỉ validate ở API gateway cũng chưa đủ nếu background job, CLI nội bộ hoặc queue consumer có đường đi khác.

| Tầng | Vai trò của range limit | Ví dụ |
| --- | --- | --- |
| Client/UI | Phản hồi sớm cho người dùng | Chỉ cho chọn 1–100 kết quả/trang |
| Reverse proxy/ingress | Chặn yêu cầu quá lớn/quá lâu trước ứng dụng | Tổng body, timeout, rate limit |
| Parser | Kiểm soát độ sâu/kích thước khi giải mã | JSON depth, multipart parts, CSV rows |
| API/schema | Từ chối loại và range sai hợp đồng | **pageSize** 1–100 |
| Domain/service | Kiểm tra tương quan và quota nghiệp vụ | Không cho tạo batch vượt quota |
| Database | Giữ bất biến dữ liệu khi có đường ghi khác | **CHECK (quantity BETWEEN 1 AND 1000)** |
| Worker/downstream | Bảo vệ tài nguyên tại điểm thực thi | Query timeout, max messages, max output bytes |
| Sink có thể diễn giải cú pháp | Phòng injection theo ngữ cảnh | SQL parameter, HTML encoding, shell argument |

Ví dụ bảo vệ bất biến tại PostgreSQL:

~~~sql
CREATE TABLE order_items (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id bigint NOT NULL,
  quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
  unit_price_cents bigint NOT NULL
    CHECK (unit_price_cents >= 0 AND unit_price_cents <= 100000000)
);
~~~

**CHECK constraint** bảo đảm database từ chối giá trị sai miền nếu một đường ghi bỏ qua API. Tuy nhiên, DB không biết request có thể gây DoS khi parse hay người dùng có quyền sửa đơn hàng; đó vẫn là trách nhiệm các tầng trước.

Hạn mức cần thống nhất theo contract và version. Nếu API cho phép **pageSize <= 100** nhưng worker xử lý tối đa 50, cần chọn ngưỡng chung hoặc thực hiện chia batch có kiểm soát; không âm thầm bỏ dữ liệu hoặc xử lý thiếu.

## 11. Những cách làm sai thường gặp

### 11.1. Chỉ giới hạn maximum

Kiểm tra **pageSize <= 100** nhưng quên **pageSize >= 1** cho phép 0 hoặc số âm đi vào tầng xử lý. Không suy rằng DB hoặc ORM sẽ luôn từ chối theo cách dễ đoán.

### 11.2. Validate trước khi chuyển đổi kiểu

Ví dụ nhận chuỗi, so sánh theo thứ tự từ điển rồi mới ép sang số. Kết quả có thể khác so sánh số học; **"100" < "20"** theo thứ tự chuỗi trong một số phép so sánh. Hãy parse theo quy tắc chặt trước, rồi kiểm tra số.

### 11.3. Làm tròn hoặc clamp âm thầm

Ép **pageSize = 100000** xuống **100** mà không nói rõ có thể che lỗi client, gây phản hồi không như mong đợi và phá logic phân trang. Nếu API có thiết kế clamp, cần ghi trong hợp đồng, thống nhất response và kiểm tra những hệ quả nghiệp vụ. Với tiền, số lượng hay quyền hạn, thường nên từ chối sai miền.

### 11.4. Chỉ giới hạn từng phần tử

Mảng 1.000 chuỗi, mỗi chuỗi 10 KiB, vẫn có thể tạo 10 MiB dữ liệu cộng thêm chi phí parse. Cần giới hạn **số phần tử, kích thước từng phần tử, tổng byte, độ sâu và thời gian xử lý**.

### 11.5. Dùng range như “sanitizer” chống injection

**searchTerm** dài 20 ký tự vẫn có thể chứa ký tự đặc biệt. Giới hạn độ dài, loại ký tự không cần thiết và enum giúp thu hẹp đầu vào nhưng không thể thay thế parameterization/output encoding. Không dùng range limit để cho phép ghép chuỗi vào SQL hay command.

### 11.6. Tin dữ liệu đã được kiểm tra ở hop trước

Một message queue, record trong DB hoặc file nội bộ có thể mang dữ liệu đã đi qua nhiều service. Consumer vẫn phải bảo vệ bản thân khi parse, cấp phát tài nguyên và đi tới sink. Đây là trường hợp injection ở bước hai khi dữ liệu được lưu an toàn rồi sau đó bị ghép thành cú pháp nguy hiểm.

### 11.7. Quên chi phí thực tế của một yêu cầu nhỏ

Một bộ lọc có tối đa 10 điều kiện vẫn có thể yêu cầu quét toàn bảng nếu thiếu index. Giới hạn số điều kiện phải kết hợp query plan, timeout, quota và backpressure. **Range của input** không đồng nghĩa **range của chi phí thực thi**.

## 12. Kiểm thử Range Limit hiệu quả

### 12.1. Boundary value analysis

Với quy tắc **1 <= quantity <= 1000**, tập giá trị căn bản là:

| Giá trị thử | Kết quả kỳ vọng |
| --- | --- |
| **0** | Từ chối |
| **1** | Chấp nhận |
| **2** | Chấp nhận |
| **999** | Chấp nhận |
| **1000** | Chấp nhận |
| **1001** | Từ chối |
| **-1** | Từ chối |
| **1.5** | Từ chối nếu chỉ nhận số nguyên |
| **"5"** | Từ chối nếu hợp đồng yêu cầu JSON number |
| **null**, object, array | Từ chối nếu field bắt buộc là số |

Cần thử chính xác ở **min - 1**, **min**, **min + 1**, **max - 1**, **max**, **max + 1**. Với khoảng mở hoặc ngày giờ, kiểm tra cả hai đầu mút theo ngữ nghĩa bao gồm/loại trừ đã chọn.

### 12.2. Các test cho ranh giới parser và hệ thống

| Nhóm | Input kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Ép kiểu | Chuỗi rỗng, khoảng trắng, hex, số mũ, dấu cộng, số có zero đầu | Chấp nhận/từ chối đúng format đã công bố, không ép kiểu lỏng |
| Số đặc biệt | NaN, Infinity, -Infinity từ nguồn không phải JSON | Từ chối |
| Độ chính xác | Số nguyên rất lớn, decimal nhiều chữ số | Không mất precision, không tràn |
| Unicode | Emoji, dấu kết hợp, chuỗi đa byte | Kiểm tra đúng byte/code point/grapheme theo hợp đồng |
| Chuẩn hóa | Chuỗi trước/sau trim, nhiều biểu diễn Unicode | Không tạo bypass giữa các tầng |
| Tài nguyên | Body lớn, mảng lồng sâu, batch quá nhiều phần tử | Chặn sớm, không cạn bộ nhớ |
| Thời gian | from > to, bằng nhau, vượt cửa sổ, khác timezone | Quy tắc khoảng thời gian đúng |
| Quyền | Request range hợp lệ nhưng truy cập tenant khác | Từ chối theo authorization |
| Injection | Chuỗi ngắn chứa dấu nháy, angle bracket hoặc biểu thức lạ | Sink không coi dữ liệu là cú pháp |
| Database | Đường ghi ngoài API cố tạo quantity ngoài miền | DB constraint từ chối |
| Bất đồng bộ | Input hợp lệ tại ingress nhưng worker nhận message lỗi | Consumer tiếp tục áp dụng giới hạn của mình |

Kiểm thử nên kiểm tra side effect: không có query khổng lồ, không có bản ghi sai, không gọi command với chuỗi đã bị diễn giải thành shell, không tạo công việc không giới hạn và không phát sinh quyền truy cập sai.

### 12.3. Property-based và fuzz testing

Với schema có nhiều field hoặc cấu trúc lồng nhau, có thể sinh dữ liệu ngẫu nhiên quanh các ngưỡng, thay đổi kiểu và nesting để tìm trường hợp bị lọt. Một thuộc tính đáng kiểm tra là: **mọi input đã được chấp nhận phải thỏa các bất biến domain**, ví dụ pageSize nguyên từ 1 đến 100 và offset không vượt 9900 với thiết kế ở mục 6.

Fuzz malformed JSON, multipart và bộ lọc nhằm phát hiện parser crash hoặc tiêu hao tài nguyên. Không thay bộ thử hồi quy nghiệp vụ bằng fuzz: cần cả test có chủ đích cho hai đầu miền và test cho các nhánh quyền.

## 13. Checklist khi review API

- [ ] Mỗi input có quy định rõ kiểu, miền giá trị và đơn vị đo.
- [ ] Có cả giới hạn dưới/trên, inclusivity và cách xử lý giá trị 0, âm, thập phân.
- [ ] Numeric parser không ép kiểu lỏng; có kiểm tra finite/safe integer hoặc kiểu decimal/BigInt khi cần.
- [ ] Giới hạn chuỗi nói rõ byte, UTF-16 unit, code point hay grapheme.
- [ ] Quy tắc normalization và việc kiểm tra lại sau biến đổi đã được thống nhất.
- [ ] List/object/file có giới hạn số phần tử, độ sâu, tổng byte và chi phí xử lý.
- [ ] Time range có timezone, đơn vị, thứ tự và ngữ nghĩa đầu mút rõ ràng.
- [ ] Domain validation, permission và tenant ownership được kiểm tra độc lập.
- [ ] DB constraint, worker và downstream giữ các bất biến quan trọng.
- [ ] Input được đưa đến sink bằng cơ chế an toàn riêng: parameterized query, output encoding, API không qua shell và quyền tool tối thiểu.
- [ ] Có boundary tests, dữ liệu Unicode, overflow, payload lỗi kiểu và kiểm thử tài nguyên.

## 14. Câu hỏi tự đánh giá

**Câu 1.** Một endpoint cho phép **pageSize** từ 1 đến 100. Nếu người dùng gửi **"50"** (chuỗi JSON) thay vì **50** (số JSON), có nên tự chấp nhận không?

**Trả lời:** Tùy hợp đồng. Nếu API quy định JSON number thì phải từ chối kiểu chuỗi; nếu có quy định chấp nhận chuỗi, cần parser thập phân chặt rồi kiểm tra miền. Không tự dùng chuyển đổi lỏng vì các giá trị như chuỗi rỗng hoặc số hex có thể tạo kết quả bất ngờ.

**Câu 2.** Một trường **comment** có giới hạn 100 ký tự bằng **String.length** trong JavaScript. Người dùng gửi 100 emoji có cùng dạng 😀. Có phù hợp với yêu cầu “tối đa 100 ký tự hiển thị” không?

**Trả lời:** Với emoji này, mỗi ký tự có chiều dài 2 UTF-16 units; **String.length** trả 200 dù mắt người thấy 100 emoji. Nếu chính sách là ký tự hiển thị thì cần đo grapheme; nếu chính sách là UTF-16 code units thì 200 vượt giới hạn. Cần nói rõ định nghĩa.

**Câu 3.** API đã giới hạn keyword tối đa 40 ký tự. Developer nối keyword vào SQL, vì cho rằng payload injection thường dài. Cách làm này an toàn chưa?

**Trả lời:** Chưa. Payload thay đổi cú pháp có thể rất ngắn. SQL phải dùng bind parameters, độc lập với giới hạn keyword. Range limit chỉ bảo vệ một nhóm thuộc tính khác.

**Câu 4.** API cho phép tối đa 100 file mỗi request, mỗi file tối đa 5 MiB. Có cần giới hạn tổng dung lượng không?

**Trả lời:** Có. Tổng dữ liệu có thể tới khoảng 500 MiB chưa kể overhead; cần hạn mức body, concurrency, bộ nhớ, disk, thời gian xử lý và các phép giải nén/chuyển đổi tiếp theo.

**Câu 5.** Một request có **from** và **to** đúng định dạng ISO 8601, cách nhau 200 ngày. Người gọi đã xác thực và có quyền xem báo cáo. Có nên cho chạy truy vấn không?

**Trả lời:** Nếu hợp đồng giới hạn 90 ngày thì phải từ chối hoặc yêu cầu chia khoảng theo quy trình được công bố. Xác thực và authorization không thay thế kiểm tra time range hoặc giới hạn tài nguyên.

**Câu 6.** Server nhận **quantity = 1000**, hợp lệ theo schema, nhưng số tồn kho chỉ còn 20. Có thể cập nhật đơn thành 1000 không?

**Trả lời:** Range limit chỉ xác nhận quantity nằm trong miền kỹ thuật. Phải kiểm tra thêm quy tắc nghiệp vụ về tồn kho, trạng thái đơn, quota và quyền người gọi; khi có cập nhật đồng thời, cần dùng transaction hoặc cơ chế đồng bộ phù hợp.

## Kết luận

**Range limit xác định miền dữ liệu và chi phí mà ứng dụng sẵn sàng xử lý.** Một giới hạn có hiệu lực phải nêu đúng kiểu, đơn vị, min/max, độ dài, số phần tử, khoảng thời gian và thời điểm áp dụng. Hãy kiểm tra sớm để bảo vệ parser/tài nguyên, kiểm tra ngữ nghĩa và quyền trong domain, bảo vệ bất biến ở downstream và tiếp tục tách dữ liệu khỏi cú pháp tại từng sink. Nhờ đó, input validation góp phần giảm rủi ro trong hệ thống phòng chống injection mà không tạo ra cảm giác an toàn sai khi chỉ giới hạn độ dài hoặc giá trị.
