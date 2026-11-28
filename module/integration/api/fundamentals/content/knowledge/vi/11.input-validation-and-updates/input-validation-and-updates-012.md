# Giới hạn kích thước request, số phần tử và khối lượng thao tác đầu vào

Một API có thể nhận được JSON đúng cú pháp, các trường đúng kiểu và người gọi có quyền truy cập, nhưng vẫn không thể xử lý an toàn. Ví dụ, một request chứa 100.000 dòng cập nhật tồn kho có thể làm quá tải bộ nhớ, khóa nhiều bản ghi hoặc kích hoạt hàng trăm nghìn lần gọi tới dịch vụ phía sau. Ngược lại, một file nén chỉ vài kilobyte có thể nở ra thành hàng trăm megabyte khi giải nén.

Vì thế, **giới hạn đầu vào là một phần của hợp đồng API**, tương tự cấu trúc request, mã trạng thái HTTP và quy tắc cập nhật. Client cần biết có thể gửi bao nhiêu dữ liệu và bao nhiêu thao tác trong một lần; server phải kiểm tra giới hạn trước khi đầu vào tiêu thụ tài nguyên vượt khả năng kiểm soát.

Bài thuộc chương **Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật** của module **INTEGRATION_API_FUNDAMENTALS**. Nội dung đặt trong bối cảnh API là hợp đồng giao tiếp giữa các hệ thống, đồng thời cân nhắc **bảo mật, độ tin cậy, hiệu năng và khả năng tương thích** khi tích hợp.

Sau bài học, người học có thể xác định giới hạn phù hợp theo từng endpoint, phân biệt byte với số phần tử và chi phí xử lý, thiết kế phản hồi HTTP nhất quán, lựa chọn chiến lược xử lý theo lô và xây dựng kiểm thử các trường hợp biên.

## 1. Tại sao một giới hạn duy nhất là chưa đủ?

Xét endpoint nhận nhiều điều chỉnh tồn kho:

```http
POST /v1/inventory-adjustment-batches HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: inventory-batch-20261127-001

{
  "adjustments": [
    {"sku": "SKU-001", "delta": 5, "reason": "Stock count"},
    {"sku": "SKU-002", "delta": -2, "reason": "Damaged"}
  ]
}
```

Nếu chỉ giới hạn JSON tối đa 1 MiB, client vẫn có thể gửi hàng nghìn object rất ngắn. Nếu chỉ giới hạn 100 object, mỗi object có thể chứa một chuỗi `reason` dài hàng megabyte. Và dù body nhỏ, mỗi dòng vẫn có thể yêu cầu kiểm tra phân quyền, đọc tồn kho, ghi cơ sở dữ liệu và phát sự kiện.

Do đó phải tách ít nhất ba **chiều giới hạn**:

| Chiều | Đo điều gì? | Mục tiêu |
|---|---|---|
| **Kích thước dữ liệu** | Byte của body khi truyền, byte sau giải mã hoặc giải nén | Bảo vệ băng thông, bộ đệm, parser, bộ nhớ |
| **Số lượng và độ phức tạp cấu trúc** | Số phần tử mảng, số thuộc tính, chiều sâu lồng nhau, độ dài từng trường | Giữ việc parse, validate và duyệt dữ liệu trong phạm vi hợp lý |
| **Khối lượng thao tác** | Số ghi DB, số truy vấn, số lời gọi dịch vụ, số bản ghi bị ảnh hưởng, thời gian CPU | Tránh khuếch đại một request thành khối lượng xử lý quá lớn |

Ngoài ba chiều trên, cần có **giới hạn tổng tải theo thời gian và số request đồng thời**. Ví dụ, mỗi request có 50 phần tử vẫn có thể gây quá tải nếu 1.000 request đến cùng lúc.

### Cùng một payload, các lớp bảo vệ khác nhau

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Gateway/edge: giới hạn header, body, tốc độ"]
    B -->|Vượt giới hạn truyền tải| X["413 / 431 / 429 theo nguyên nhân"]
    B --> C["Giải mã / giải nén có giới hạn"]
    C -->|Body giải mã quá lớn| X413["413 Content Too Large"]
    C --> D["Parse JSON có giới hạn độ sâu và tài nguyên"]
    D -->|Sai cú pháp| X400["400 Bad Request"]
    D --> E["Validate schema: items, thuộc tính, độ dài, giá trị"]
    E -->|Vi phạm schema| X422["400 hoặc 422 theo hợp đồng"]
    E --> F["Xác thực, phân quyền và ước lượng công việc"]
    F -->|Không đủ quyền hoặc vượt ngân sách xử lý| Y["Lỗi phù hợp với nguyên nhân"]
    F --> G["Điều phối DB, service, queue với hạn mức"]
    G --> H["Phản hồi hoặc trạng thái job"]
```

Sơ đồ minh họa **các hàng rào kiểm soát**, không bắt buộc thứ tự xác thực phải nằm sau validation. Trong triển khai thật, xác thực và phân quyền thường được thực hiện sớm hơn để tránh lộ thông tin và lãng phí tài nguyên. Điểm quan trọng là mọi đường đi của request đều phải chịu các giới hạn tương ứng.

## 2. Xác định chính xác “kích thước request” đang đo

Cụm “request tối đa 1 MB” dễ gây hiểu lầm nếu không nói rõ phần nào của request và đơn vị nào.

### 2.1. Byte của body, không đồng nghĩa toàn bộ HTTP request

Một request gồm request line/pseudo-headers, header, body và có thể thêm phần bao gói ở tầng truyền tải. Khi công bố “body tối đa 1 MiB”, nên làm rõ đó là **phần nội dung HTTP**, không bao gồm header.

- **1 kB** theo hệ thập phân = 1.000 byte.
- **1 KiB** theo hệ nhị phân = 1.024 byte.
- **1 MiB** = 1.048.576 byte.

Chênh lệch đơn vị có thể tạo lỗi ngay tại biên nếu tài liệu và hệ thống đo khác nhau.

Ví dụ một chính sách minh họa cho endpoint tồn kho:

| Giới hạn | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| Body được truyền đã mã hóa (encoded) | 256 KiB | Chặn tải truyền quá lớn ngay ở tầng nhận |
| Body sau giải mã/giải nén (decoded) | 1 MiB | Chặn dữ liệu nở quá mức trước khi parse |
| Mỗi chuỗi `reason` | 250 ký tự Unicode | Giữ dữ liệu nghiệp vụ gọn và dễ kiểm tra |
| Số dòng `adjustments` | 100 | Kiểm soát quy mô lô |
| Độ sâu JSON tối đa | 10 cấp | Ngăn cấu trúc lồng nhau bất thường |

**Các con số trên là minh họa, không phải chuẩn chung cho mọi API.** Giới hạn thực tế phụ thuộc vào endpoint, kích thước dữ liệu bình thường, hạ tầng, SLO, độ trễ, chiến lược xử lý và năng lực hệ thống phía sau.

### 2.2. Không dựa riêng vào `Content-Length`

`Content-Length` là thông tin hữu ích để từ chối sớm một request quá lớn **khi nó có mặt và hợp lệ**, nhưng không phải là rào chắn đầy đủ:

- Request có thể được truyền theo phương thức framing không khai báo trước tổng độ dài body.
- Client không đáng tin có thể cung cấp metadata sai; các tầng HTTP phải kiểm tra và xử lý framing hợp lệ.
- Có thể có khác biệt giữa byte truyền và byte sau giải mã nội dung.

Vì thế, **đếm byte thực tế trong khi đọc stream**. Nếu vượt giới hạn, ngừng tiếp nhận/xử lý theo cơ chế HTTP và framework thích hợp; không đọc toàn bộ body vào bộ nhớ rồi mới đo kích thước.

### 2.3. Body nén và nguy cơ giải nén khuếch đại

Nếu API cho phép `Content-Encoding: gzip` cho request, cần giới hạn cả dữ liệu **trước** và **sau** giải nén. Một body gzip nhỏ có thể tạo ra lượng dữ liệu giải nén rất lớn.

Ví dụ:

```text
Body gửi qua mạng:       40 KiB gzip
Body sau giải nén:       15 MiB JSON
Giới hạn decoded body:    1 MiB
Kết quả:                  từ chối khi vượt 1 MiB sau giải nén
```

Giải nén phải được giới hạn theo dòng dữ liệu hoặc qua bộ giải mã có quota; đừng giải nén toàn bộ thành một buffer lớn rồi mới kiểm tra. Cũng cần giới hạn CPU và thời gian, vì dữ liệu nén có thể gây chi phí xử lý đáng kể.

Nếu endpoint **không hỗ trợ** content encoding do client yêu cầu, có thể từ chối theo chính sách với `415 Unsupported Media Type` theo ngữ nghĩa HTTP về biểu diễn không được hỗ trợ. Hợp đồng phải nêu rõ request encoding nào được nhận.

### 2.4. JSON, UTF-8 và kích thước ký tự

`maxLength` trong JSON Schema giới hạn độ dài chuỗi theo số ký tự Unicode được xác định bởi chuẩn schema, **không phải số byte UTF-8**. Ví dụ một chuỗi tiếng Việt có dấu có thể chiếm nhiều byte hơn số ký tự. Vì vậy cần hai lớp độc lập:

- Giới hạn `maxLength` để bảo đảm ý nghĩa của dữ liệu trường.
- Giới hạn byte của toàn body để bảo vệ bộ nhớ và chi phí truyền/parse.

Ngoài ra, ký tự có thể biểu diễn bằng escape như `"\u0061"`; kích thước byte của JSON trên dây không nhất thiết bằng kích thước chuỗi sau parse. Không nên dùng ước lượng `length × 1 byte` để giới hạn payload.

### 2.5. Tệp đính kèm và multipart

Với `multipart/form-data`, cần kiểm soát **tổng body**, **số phần**, **kích thước từng file**, **kích thước trường văn bản** và **tổng dung lượng dữ liệu được lưu/giải mã**. Chỉ đặt max size cho từng file chưa bảo vệ được trường hợp gửi hàng nghìn file nhỏ.

Nếu phục vụ tệp lớn, nên cân nhắc luồng tải lên chuyên biệt, có thể dùng upload trực tiếp vào object storage qua URL hoặc token giới hạn quyền và thời gian, sau đó xác nhận metadata qua API. Giới hạn dung lượng, định dạng, thời gian, quyền truy cập và quét nội dung phù hợp vẫn cần thực thi.

Đưa file lớn vào JSON bằng Base64 thường làm body lớn hơn khoảng một phần ba so với dữ liệu nhị phân trước khi tính thêm chi phí của JSON và bộ đệm; nên tránh khi không có nhu cầu cụ thể.

## 3. Giới hạn số phần tử, chiều sâu và độ phức tạp cấu trúc

Body dưới ngưỡng byte vẫn có thể gây tốn tài nguyên trong parser và validator.

### 3.1. Số lượng phần tử của mảng

Trong JSON Schema, `minItems` và `maxItems` kiểm soát số phần tử mảng:

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 100,
  "items": {
    "type": "object"
  }
}
```

Với API xử lý theo lô, nên định nghĩa giới hạn này ngay trong **schema request** và tài liệu endpoint. Hạn mức có thể khác giữa các operation: đọc danh sách phân trang, cập nhật hàng loạt, import dữ liệu và upload thường có mức chịu tải khác nhau.

Không dùng duy nhất số phần tử cho toàn hệ thống. Ví dụ 100 dòng chỉ cập nhật một cột có thể rẻ hơn 100 dòng mỗi dòng kích hoạt gửi email và gọi ba dịch vụ khác.

### 3.2. Số thuộc tính, độ sâu và tổng số nút

JSON có thể lồng object và array nhiều cấp. Các ràng buộc hữu ích gồm:

- `maxProperties`: giới hạn số thuộc tính trong object theo schema.
- `maxItems`: giới hạn số phần tử tại từng mảng.
- `maxLength`: giới hạn trường chuỗi.
- **Độ sâu tối đa** và **tổng số nút/token parse**: thường phải cấu hình ở parser hoặc kiểm tra ngoài JSON Schema thuần khi cần hạn mức toàn tài liệu.

Ví dụ, mỗi array có tối đa 100 phần tử nhưng 5 tầng lồng nhau vẫn có thể tạo số nút rất lớn nếu không có quy tắc tổng. Cần đánh giá cấu trúc được cho phép và không mở rộng mức lồng nhau chỉ vì “request vẫn nhỏ”.

### 3.3. Trùng lặp và chi phí kiểm tra tính duy nhất

`uniqueItems: true` trong JSON Schema yêu cầu các phần tử mảng khác nhau về giá trị, nhưng việc kiểm tra tính duy nhất của cấu trúc phức tạp có thể tốn tài nguyên tùy validator. Nó cũng **không tự hiểu** rằng hai object có cùng `sku` nhưng khác `reason` là trùng mã sản phẩm.

Với batch điều chỉnh tồn kho, quy tắc nghiệp vụ có thể cấm lặp `sku` trong cùng batch. Hệ thống nên kiểm tra bằng cấu trúc dữ liệu có chi phí dự đoán được, ví dụ một tập hợp khóa đã thấy, và tài liệu hóa cách xử lý bản ghi trùng.

### 3.4. Độ phức tạp của chuỗi và biểu thức chính quy

Một trường dưới 250 ký tự vẫn có thể gây chậm nếu validator dùng pattern có nguy cơ **catastrophic backtracking**. Chọn pattern đơn giản, giới hạn độ dài trước khi áp dụng regex, dùng công cụ/thư viện phù hợp và kiểm thử đầu vào đối kháng.

Đừng cho client gửi biểu thức regex, XPath, JSONPath hoặc bộ lọc truy vấn tùy ý rồi thực thi không giới hạn. Với API có tìm kiếm nâng cao, hợp đồng cần ràng buộc số phép toán, độ sâu biểu thức, chi phí truy vấn và phạm vi dữ liệu.

## 4. Ví dụ JSON Schema cho endpoint cập nhật tồn kho theo lô

Giả sử nghiệp vụ cho phép từ 1 đến 100 điều chỉnh tồn kho mỗi request, SKU và lý do có độ dài giới hạn, số thay đổi trong khoảng ±1.000 đơn vị và không được bằng 0.

Schema minh họa theo **JSON Schema Draft 2020-12**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateInventoryAdjustmentBatchRequest",
  "type": "object",
  "required": ["adjustments"],
  "properties": {
    "adjustments": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {
        "type": "object",
        "required": ["sku", "delta", "reason"],
        "properties": {
          "sku": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64
          },
          "delta": {
            "type": "integer",
            "minimum": -1000,
            "maximum": 1000,
            "not": {"const": 0}
          },
          "reason": {
            "type": "string",
            "minLength": 1,
            "maxLength": 250
          }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

Một payload hợp lệ theo schema:

```json
{
  "adjustments": [
    {"sku": "SKU-001", "delta": 5, "reason": "Stock count"},
    {"sku": "SKU-002", "delta": -2, "reason": "Damaged"}
  ]
}
```

Các trường hợp không hợp lệ:

| Giá trị gửi vào | Vấn đề | Lớp kiểm tra |
|---|---|---|
| `"adjustments": []` | Mảng rỗng | `minItems: 1` |
| 101 dòng | Vượt số dòng tối đa | `maxItems: 100` |
| `"delta": 0` | Không có thay đổi thực tế | `not: {"const": 0}` |
| `"delta": "5"` | Sai kiểu, chuỗi thay vì số nguyên | `type: "integer"` |
| `reason` dài 300 ký tự | Vượt độ dài trường | `maxLength: 250` |
| Hai object dùng cùng `sku` | Có thể làm cập nhật nhập nhằng | Kiểm tra nghiệp vụ riêng |
| Body JSON vượt 1 MiB sau giải nén | Vượt dung lượng request | Giới hạn body ngoài schema |
| 80 dòng, mỗi dòng gọi 5 dịch vụ ngoài | Có thể vượt ngân sách xử lý dù đúng schema | Kiểm tra chi phí/fan-out phía server |

**Schema không thay thế kiểm tra nghiệp vụ:** SKU phải tồn tại và thuộc phạm vi tổ chức mà người gọi quản lý; giá trị tồn kho phải thỏa chính sách; quyền điều chỉnh tồn kho phải được kiểm tra ở mức đối tượng. Không được tin `tenantId`, quyền truy cập hay các hệ số chi phí do client tự khai.

**Ý nghĩa giới hạn:** `maxItems: 100` là điều kiện hợp đồng cố định trong ví dụ; giới hạn body/độ sâu và số thao tác downstream cần cấu hình bổ sung và đồng bộ với thiết kế hạ tầng.

## 5. “Khối lượng thao tác đầu vào” khác “số phần tử” như thế nào?

Một dòng input có thể tạo ra nhiều đơn vị công việc:

```text
1 adjustment
  → kiểm tra quyền đối với kho
  → đọc bản ghi tồn kho
  → kiểm tra điều kiện nghiệp vụ
  → cập nhật DB và lịch sử thay đổi
  → phát sự kiện cho hệ thống đồng bộ
  → có thể cập nhật số liệu tổng hợp
```

Với 100 dòng, chi phí không chỉ là 100 phép validate JSON. Có thể phát sinh 100 lần truy vấn, 100 lần ghi, nhiều lock và hàng trăm sự kiện. Nếu dùng vòng lặp gọi dịch vụ ngoài lần lượt, độ trễ còn có thể tăng tuyến tính theo số dòng; nếu gọi đồng thời không giới hạn, một request có thể làm bão hòa hệ thống phụ thuộc.

### 5.1. Lập ngân sách xử lý theo “đơn vị công việc”

Để giải thích cách tính, giả sử một hệ thống đặt trọng số ước lượng:

| Loại việc | Trọng số ví dụ |
|---|---:|
| Kiểm tra một dòng điều chỉnh | 1 |
| Đọc và khóa một bản ghi tồn kho | 2 |
| Ghi một bản ghi và lịch sử | 3 |
| Phát một sự kiện nội bộ | 1 |

Một dòng điều chỉnh sẽ có chi phí ước tính `1 + 2 + 3 + 1 = 7` đơn vị. Batch 80 dòng có chi phí dự kiến `80 × 7 = 560`. Nếu ngân sách đồng bộ cho một request là 500 đơn vị, batch này **đúng số lượng 100 nhưng vượt ngân sách xử lý**.

Các trọng số chỉ là mô hình minh họa để ra quyết định. Hệ thống thực phải hiệu chỉnh theo số liệu đo CPU, DB, độ trễ, fan-out và SLO; không tồn tại một đơn vị chi phí chuẩn dùng chung mọi API.

Đối với thao tác phức tạp, cần đặt hạn mức theo cả **số lượng** và **công việc ước tính**. Khi khối lượng quá lớn, API có thể yêu cầu chia lô, giới hạn tùy chọn đầu vào hoặc chuyển sang xử lý bất đồng bộ.

### 5.2. Phân biệt giới hạn từng request và hạn mức theo thời gian

Giả sử mỗi request được tối đa 100 dòng và mỗi phút một client gửi 500 request. Khối lượng đầu vào tối đa có thể là 50.000 dòng/phút dù không request nào vượt `maxItems`.

Do đó nên phối hợp:

- Giới hạn số phần tử/khối lượng trong một request.
- **Rate limit** theo danh tính, ứng dụng, tenant hoặc loại thao tác.
- Giới hạn **concurrency** cho các tác vụ nặng và fan-out đến hệ thống phụ thuộc.
- Hạn mức công việc dài hạn và quota nếu nghiệp vụ có giới hạn tài nguyên.
- Backpressure, queue hoặc chuyển xử lý bất đồng bộ khi tải tăng.

Các hạn mức theo thời gian phải dùng khóa nhận diện đáng tin, không dựa vào một header `userId` do người gọi tự điền.

### 5.3. Không để client quyết định độ nặng bằng tham số tự do

Ví dụ một endpoint nhận:

```json
{
  "query": {
    "includeHistory": true,
    "includeRelatedProducts": true,
    "expandDepth": 1000
  }
}
```

Body rất nhỏ nhưng yêu cầu `expandDepth` có thể kéo theo hàng nghìn truy vấn hoặc cấu trúc dữ liệu lớn. Cần giới hạn mức mở rộng, số quan hệ, số trường, độ sâu bộ lọc và chi phí ước lượng. Với API phân trang, giới hạn `pageSize` và tổng số bản ghi được xuất; với API báo cáo, kiểm soát khoảng thời gian, số nhóm và số bản ghi quét.

## 6. Thiết kế nhiều hàng rào giới hạn dọc đường xử lý

Một giải pháp tốt không phụ thuộc vào một validator duy nhất.

| Lớp | Kiểm soát | Vì sao cần |
|---|---|---|
| Edge/load balancer/API gateway | Tổng header, body truyền, tốc độ, timeout, kết nối | Ngăn tải quá mức trước khi vào ứng dụng |
| Bộ đọc body và giải mã | Đếm byte thực tế, giới hạn encoded/decoded, chống giải nén khuếch đại | Tránh chiếm bộ nhớ trước khi parse |
| Parser | JSON hợp lệ, độ sâu, số token và thời gian xử lý | Tránh cấu trúc bất thường hoặc parser quá tải |
| Schema validator | Kiểu, `maxItems`, `maxLength`, `maxProperties` | Thực thi hợp đồng trường và cấu trúc |
| Lớp nghiệp vụ | Trùng SKU, quyền tenant, số thao tác, chi phí, trạng thái | Giới hạn hiệu ứng thực tế trên dữ liệu |
| DB, queue, downstream services | Transaction, concurrency, batch I/O, timeout | Tránh một request chiếm tài nguyên chung |
| Giám sát và quota | Theo dõi số request từ chối, bytes, items, thời gian, CPU | Điều chỉnh hạn mức theo sử dụng thực tế |

**Các tầng phải có chính sách nhất quán:** nếu tài liệu công bố body tối đa 1 MiB nhưng gateway chỉ nhận 256 KiB, client sẽ bị chặn trước khi ứng dụng có thể trả lỗi như mô tả. Có thể đặt mức giới hạn ở gateway chặt hơn vì lý do bảo vệ, nhưng đó phải là giới hạn được công bố cho endpoint, và các lớp phía sau vẫn cần kiểm tra.

Không nên khai báo một con số khổng lồ “để dự phòng” mà chưa đo khả năng phục vụ. Cũng không nên siết hạn mức đến mức các request hợp lệ thường gặp luôn phải chia quá nhiều lô, làm tăng độ trễ và chi phí tích hợp. Mức tối đa là một quyết định sản phẩm và vận hành, cần dữ liệu thực nghiệm.

## 7. Mẫu xử lý bounded body và batch

Đây là **mã giả** minh họa ý tưởng, không phải code sản xuất cho một framework cụ thể:

```javascript
const LIMITS = {
  encodedBytes: 256 * 1024,
  decodedBytes: 1024 * 1024,
  maxDepth: 10,
  maxItems: 100,
  maxWorkUnits: 500
};

async function createInventoryBatch(req, principal) {
  // Kiểm tra authentication/authorization tại ranh giới phù hợp.
  requirePermission(principal, "inventory.adjust");

  // Đọc theo stream và ngừng ngay khi vượt giới hạn.
  const encoded = await readBodyBounded(
    req.bodyStream,
    LIMITS.encodedBytes
  );

  // Nếu hỗ trợ Content-Encoding, giải mã với giới hạn output.
  const decoded = await decodeBodyBounded(
    encoded,
    req.headers["content-encoding"],
    LIMITS.decodedBytes
  );

  // Parser phải có giới hạn độ sâu và các quota cấu trúc.
  const input = parseJsonBounded(decoded, {
    maxDepth: LIMITS.maxDepth
  });

  validateRequestSchema(input); // minItems/maxItems, kiểu, length...

  if (input.adjustments.length > LIMITS.maxItems) {
    throw validationError("TOO_MANY_ITEMS");
  }

  // Chặn trùng SKU và kiểm tra chính sách tenant/đối tượng.
  validateUniqueSku(input.adjustments);
  validateInventoryScope(principal, input.adjustments);

  const estimatedWork = estimateWork(input.adjustments);
  if (estimatedWork > LIMITS.maxWorkUnits) {
    throw validationError("WORK_LIMIT_EXCEEDED");
  }

  // Hạn chế concurrency và xử lý transaction theo chính sách.
  return processBatchWithBudget(input.adjustments, principal);
}
```

Đoạn này minh họa các chốt chặn và **không định nghĩa** cách hiện thực các hàm như `readBodyBounded`, `decodeBodyBounded`, `parseJsonBounded` hay `processBatchWithBudget`. Trong triển khai thật, thư viện/framework có thể đã giải mã nội dung và tiêu thụ body trước middleware tùy vị trí cài đặt; phải bảo đảm quota được thực thi **trước hoặc trong khi** công việc tốn kém diễn ra.

Với môi trường xử lý body lớn, cần dùng giải mã dạng stream có bộ đếm đầu ra và kiểm soát bộ nhớ. Ví dụ mã giả trên cho phép giữ phần body đã bị giới hạn trong bộ nhớ vì các mức tối đa nhỏ; với upload lớn nên dùng streaming thực sự và tránh gom toàn bộ vào RAM.

### Thứ tự kiểm tra và bảo mật

Nếu request chưa có danh tính hợp lệ, server có thể từ chối trước khi cung cấp thông tin lỗi về schema hoặc giới hạn chi tiết. Tuy nhiên giới hạn byte, timeout và khả năng bảo vệ parser thường phải tồn tại ở tầng tiếp nhận dù xác thực chưa hoàn tất. Tài liệu và kiểm thử cần phản ánh thứ tự lỗi có thể quan sát được khi một request vừa thiếu xác thực vừa sai cấu trúc.

## 8. Chọn mã trạng thái HTTP phù hợp khi vượt giới hạn

Không có một mã HTTP duy nhất cho mọi lỗi “quá nhiều”.

| Tình huống | Mã HTTP thường dùng | Ý nghĩa |
|---|---|---|
| Body lớn hơn giới hạn server sẵn sàng xử lý | **`413 Content Too Large`** | Kích thước nội dung request vượt ngưỡng chấp nhận |
| JSON hợp cú pháp nhưng `adjustments` có 101 phần tử (giới hạn 100) | **`400` hoặc `422`** theo hợp đồng | Vi phạm quy tắc đầu vào/schema |
| JSON sai cú pháp | **`400 Bad Request`** | Không đọc được biểu diễn JSON hợp lệ |
| Content-Type hoặc Content-Encoding không được hỗ trợ | **`415 Unsupported Media Type`** khi phù hợp | Kiểu/biểu diễn request không được hỗ trợ |
| Tổng header vượt giới hạn | **`431 Request Header Fields Too Large`** | Header request không thể được chấp nhận |
| Caller gửi quá nhiều request trong khoảng thời gian quy định | **`429 Too Many Requests`** | Vượt rate limit |
| Server quá tải tạm thời | Có thể **`503 Service Unavailable`** | Dịch vụ chưa thể xử lý do điều kiện vận hành |
| Thao tác nền được nhận nhưng chưa hoàn tất | **`202 Accepted`** | Đã chấp nhận xử lý bất đồng bộ, chưa khẳng định thành công |

**Phân biệt quan trọng:** `413` nói về **dung lượng nội dung**, `422` (hoặc `400`) nói về **đầu vào vi phạm hợp đồng**, còn `429` nói về **tần suất/quota request**. Nếu input đúng schema nhưng khối lượng công việc ước tính vượt giới hạn cố định của endpoint, có thể từ chối bằng lỗi đầu vào `422` hoặc `400` với mã ứng dụng riêng được tài liệu hóa. Nếu bị chặn bởi quota tốc độ/khối lượng theo cửa sổ thời gian, `429` có thể phù hợp theo chính sách. Không tự ý đổi giữa các mã mà không cập nhật hợp đồng client.

### 8.1. Ví dụ body quá lớn: 413

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Nội dung yêu cầu vượt giới hạn",
  "status": 413,
  "detail": "Body sau giải mã vượt giới hạn 1048576 byte.",
  "maxDecodedBodyBytes": 1048576
}
```

Mẫu lỗi dùng **Problem Details (RFC 9457)**; `maxDecodedBodyBytes` là trường mở rộng tùy chọn do API tự định nghĩa. Chỉ công bố giới hạn cụ thể nếu an toàn và hữu ích cho client. Một tầng gateway có thể trả định dạng lỗi khác, nên cần đồng bộ hóa khi hợp đồng yêu cầu response nhất quán.

### 8.2. Ví dụ mảng vượt số phần tử: 422

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Dữ liệu yêu cầu không hợp lệ",
  "status": 422,
  "detail": "Số dòng điều chỉnh vượt giới hạn.",
  "errors": [
    {
      "pointer": "/adjustments",
      "code": "MAX_ITEMS_EXCEEDED",
      "maxItems": 100
    }
  ]
}
```

Client có thể chia lô thành những request nhỏ hơn **nếu nghiệp vụ cho phép chia lô**. Không được mặc định tự chia khi thao tác đòi hỏi tính nguyên tử trên toàn tập, ví dụ cần chuyển đồng thời nhiều mục trong một giao dịch.

### 8.3. Ví dụ vượt rate limit: 429

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Đã vượt giới hạn tần suất",
  "status": 429,
  "detail": "Hãy gửi lại sau thời gian được chỉ định."
}
```

`Retry-After: 30` là chỉ dẫn chờ 30 giây trước khi thử lại; header này cũng có thể mang giá trị HTTP-date. Client cần áp dụng backoff và tránh retry đồng loạt. Đây là ví dụ tần suất, không phải cách yêu cầu client “chờ 30 giây rồi gửi lại body 10 MiB” khi giới hạn body cố định chỉ 1 MiB.

Với `413`, HTTP cho phép server dùng `Retry-After` nếu việc không sẵn sàng nhận kích thước đó là tạm thời, nhưng client không nên mặc định retry cùng body. Trong đa số trường hợp giới hạn cố định, phải **giảm kích thước hoặc thay đổi cách gửi**.

## 9. Thiết kế batch: chia lô, tính nguyên tử và idempotency

Khi số phần tử của một tác vụ lớn hơn giới hạn request, có ba hướng chính:

| Hướng | Thích hợp khi | Ràng buộc cần mô tả |
|---|---|---|
| Chia thành nhiều request nhỏ | Các mục xử lý độc lập và có thể tổng hợp kết quả | Thứ tự, idempotency, khả năng retry, kết quả từng lô |
| Một batch đồng bộ trong giới hạn | Nhiều mục cần cùng một transaction hoặc phản hồi tức thời | Số phần tử, tổng chi phí, timeout, atomicity |
| Job bất đồng bộ | Khối lượng lớn, xử lý dài hoặc cần fan-out | Tạo job, trạng thái, tiến độ, kết quả, hủy và thời hạn lưu |

### 9.1. Atomic hay partial success?

Một batch có 50 bản ghi nhưng dòng thứ 31 sai quyền sẽ xử lý thế nào?

- **Atomic (all-or-nothing):** hoặc mọi thay đổi được xác nhận, hoặc không thay đổi nào được commit. Phù hợp khi yêu cầu nhất quán chặt.
- **Partial success:** từng mục có thể thành công/thất bại độc lập; phản hồi phải cho phép client liên hệ kết quả với từng mục và retry có kiểm soát.
- **Best-effort bất đồng bộ:** tiếp nhận tác vụ rồi xử lý dần; phải cung cấp trạng thái rõ để không nhầm “đã nhận” với “đã hoàn tất”.

Một endpoint không nên chuyển từ atomic sang partial success một cách âm thầm khi tăng kích thước lô. Đây là **thay đổi ngữ nghĩa hợp đồng**, có thể ảnh hưởng dữ liệu và quy trình đối soát của hệ thống tích hợp.

### 9.2. Idempotency khi client phải chia lô và retry

Giả sử client cần điều chỉnh 250 SKU, giới hạn 100 mục/request. Client chia thành ba lô: 100, 100, 50. Nếu lô thứ hai đã được xử lý nhưng phản hồi thất lạc, retry không kiểm soát có thể **điều chỉnh tồn kho hai lần**.

API nên có cơ chế idempotency phù hợp, chẳng hạn một `Idempotency-Key` cho mỗi lô, lưu fingerprint của request và kết quả trong khoảng thời gian công bố. Khi cùng key và cùng yêu cầu được gửi lại, server phải xử lý nhất quán; khi key cũ được dùng với payload khác, cần trả lỗi theo hợp đồng.

Idempotency key chỉ giúp nếu được **thực thi đúng ở server**. Việc client tự gửi header không làm thao tác tự động idempotent.

### 9.3. Khi cần chuyển sang 202 Accepted

Với import 100.000 bản ghi, API có thể nhận một file qua cơ chế upload chuyên biệt, tạo job và trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/import-jobs/job_204

{
  "jobId": "job_204",
  "status": "queued",
  "statusUrl": "/v1/import-jobs/job_204"
}
```

`202 Accepted` chỉ nói rằng yêu cầu **đã được chấp nhận để xử lý**, không bảo đảm job cuối cùng thành công. API cần định nghĩa trạng thái như `queued`, `running`, `succeeded`, `failed`, kết quả hoặc lỗi theo từng bản ghi, chính sách retry/hủy, và thời hạn truy vấn kết quả.

Hệ thống vẫn phải giới hạn file, số bản ghi, khối lượng job đồng thời, dung lượng lưu và chi phí xử lý. **Chuyển sang bất đồng bộ không loại bỏ nhu cầu giới hạn tài nguyên**; nó chỉ thay đổi cách phân phối công việc và cách client theo dõi.

## 10. Tương tác với cập nhật PUT/PATCH và hiệu ứng khuếch đại

Giới hạn số phần tử không chỉ áp dụng cho thao tác tạo. Các endpoint cập nhật có thể chứa một danh sách thay đổi rất lớn hoặc một chỉ dẫn gây ảnh hưởng trên diện rộng.

Ví dụ:

```json
{
  "filter": {
    "warehouseIds": ["wh_1", "wh_2"],
    "status": "available"
  },
  "operation": "recalculate-stock"
}
```

Payload này nhỏ nhưng có thể chọn hàng triệu bản ghi. Nếu API cho phép cập nhật theo bộ lọc, cần giới hạn:

- Số bản ghi được chọn và số bản ghi thực sự cập nhật.
- Khả năng phân trang hoặc chạy job có giới hạn.
- Quy tắc xác nhận cho thao tác diện rộng.
- Quyền đối với tập dữ liệu mục tiêu; không được dựa vào bộ lọc do client khai để bỏ qua phân quyền.
- Thời gian transaction, phạm vi khóa và số sự kiện sinh ra.

Với JSON Patch, một body có 10.000 thao tác `replace` có thể lớn về chi phí dù chỉ cập nhật một tài nguyên. Cần giới hạn **số operation**, độ sâu JSON Pointer và kích thước giá trị thay thế. Với JSON Merge Patch, cần giới hạn kích thước và độ sâu object để tránh cập nhật ngoài ý muốn.

Một request vượt giới hạn ở bước nào thì server nên trả lỗi **trước khi tạo tác dụng phụ**, khi khả thi. Với xử lý từng phần có chủ đích, phải công bố rõ ràng những gì đã áp dụng và cơ chế đối soát hoặc phục hồi.

## 11. Hiệu năng, độ tin cậy và bảo mật dưới tải lớn

### Tránh tiêu thụ tài nguyên trước khi kiểm tra

Nếu code làm `JSON.parse` trên body 50 MiB rồi mới kiểm tra `maxItems`, request đã tiêu thụ nhiều RAM và CPU trước khi bị từ chối. Tương tự, nếu truy vấn DB cho từng SKU rồi mới kiểm tra số phần tử thì một request sai hợp đồng vẫn gây tải thực tế.

Áp dụng giới hạn **càng sớm càng hợp lý**:

1. Từ chối sớm Content-Length vượt ngưỡng khi có thể.
2. Đếm byte khi nhận body, giới hạn sau giải nén.
3. Parse với quota phù hợp, dừng khi vượt độ sâu/số token.
4. Validate schema và số phần tử trước khi fan-out.
5. Ước lượng chi phí và kiểm tra quyền trước khi thực hiện thao tác đắt tiền.
6. Áp dụng concurrency/backpressure với DB và dịch vụ liên quan.

### Giới hạn theo tenant, người dùng và hệ thống phụ thuộc

Khi 20 tenant cùng gửi batch gần mức tối đa, giới hạn body theo request là chưa đủ. Cần hạn mức tổng tải để không một khách hàng gây mất khả năng phục vụ của khách hàng khác. Các tác vụ đắt tiền có thể cần hàng đợi riêng, giới hạn số job đang chạy và mức ưu tiên/độ công bằng phù hợp.

Hạn mức phân theo tenant cần được áp dụng nhất quán trên nhiều instance; nếu mỗi instance giữ bộ đếm riêng thì tổng khả năng chấp nhận có thể tăng ngoài dự định. Với hệ thống phân tán, cần thiết kế cách thực thi quota có độ chính xác phù hợp với rủi ro.

### Phòng chống khuếch đại công việc

Các dạng khuếch đại phổ biến gồm:

- Một request tạo ra hàng nghìn truy vấn N+1.
- Một phần tử kích hoạt nhiều webhook hoặc email.
- Một bộ lọc nhỏ quét nhiều dữ liệu.
- Một file nén nhỏ nở thành dữ liệu rất lớn.
- Một mảng lồng nhau tạo số lượng phần tử theo cấp số nhân.
- Một pattern/phép biến đổi tốn CPU khi gặp đầu vào đối kháng.

Giới hạn đầu vào, rate limit, quota thao tác và cách triển khai hiệu quả bổ trợ cho nhau. Chỉ “tăng giới hạn body” khi client gặp `413` có thể làm lộ lỗi thiết kế xử lý theo lô.

### Quan sát để điều chỉnh ngưỡng

Nên đo và tổng hợp theo endpoint, tenant/tầng dịch vụ và loại tác vụ ở mức an toàn:

| Chỉ số | Tác dụng |
|---|---|
| Dung lượng encoded/decoded theo phân vị | Chọn ngưỡng dựa trên phân bố request thực tế |
| Số phần tử batch, độ sâu và số trường | Phát hiện payload bất thường hoặc nhu cầu chính đáng |
| Số DB read/write, fan-out, thời gian thực thi | Hiệu chỉnh mô hình chi phí |
| Tỷ lệ `413`, `422`, `429` | Phân biệt client gửi quá lớn, sai hợp đồng hoặc bị throttling |
| Latency và lỗi downstream theo kích thước lô | Phát hiện ngưỡng gây giảm SLO |
| Job đang chờ, job quá hạn, retry và trùng lặp | Đánh giá xử lý bất đồng bộ và idempotency |

Log lỗi nên ghi `requestId`, endpoint, mã lỗi, giới hạn và kích thước/đếm số đã quan sát; **không ghi nguyên body chứa dữ liệu cá nhân, token hay bí mật** chỉ để phân tích giới hạn.

## 12. Công bố giới hạn như một phần của hợp đồng

Client tích hợp cần biết giới hạn **trước khi gọi**. Tài liệu endpoint nên nói rõ ít nhất:

- Giới hạn số byte và cách tính (encoded, decoded, multipart, đơn vị KiB/MiB).
- Giới hạn số phần tử, độ sâu, chuỗi, số operation và số bản ghi bị tác động khi liên quan.
- Định dạng hỗ trợ, encoding nén có được nhận không.
- Chính sách khi vượt giới hạn: HTTP status, mã lỗi, cấu trúc response, có `Retry-After` hay không.
- Có cho phép chia batch không; batch có atomic không; cách retry/idempotency thế nào.
- Khi nào cần dùng import/job bất đồng bộ thay cho request đồng bộ.
- Hạn mức theo thời gian/concurrency và cách theo dõi khả năng gửi lại nếu được công bố.

Ví dụ một đoạn mô tả hợp đồng:

```yaml
# Minh họa chính sách của endpoint, không phải cấu trúc chuẩn
# tự động được OpenAPI thực thi.
endpoint: POST /v1/inventory-adjustment-batches
requestContentType: application/json
limits:
  maxEncodedBodyBytes: 262144
  maxDecodedBodyBytes: 1048576
  maxAdjustments: 100
  maxJsonDepth: 10
  maxWorkUnits: 500
batchPolicy:
  atomic: true
  idempotencyKeyRequired: true
onError:
  bodyTooLarge: 413
  invalidItemCount: 422
  rateLimited: 429
```

Đây là **YAML mô tả chính sách minh họa**, không phải các trường hợp lệ của OpenAPI Specification. Trong OpenAPI thật, cần biểu diễn giới hạn schema bằng các keyword có hỗ trợ và đưa các hạn mức vận hành vào phần mô tả hoặc extension `x-*` được thống nhất; gateway và backend phải được cấu hình riêng để thực thi.

Các số giới hạn có thể cần thay đổi khi tải tăng. Nếu giảm từ 100 phần tử xuống 20, các client hiện đang gửi 50 phần tử sẽ bị lỗi dù payload trước đó hợp lệ. Đây là **thay đổi hợp đồng có khả năng phá tương thích**; cần thông báo, giai đoạn chuyển tiếp và kiểm thử SDK.

## 13. Kiểm thử các trường hợp biên

Tập test cần bao gồm các giá trị sát ngưỡng và các đường đi dễ bị bỏ sót.

| Nhóm | Ca kiểm thử | Kỳ vọng |
|---|---|---|
| Byte body | Ít hơn ngưỡng 1 byte, đúng ngưỡng, hơn ngưỡng 1 byte | Chấp nhận hoặc từ chối đúng quy ước byte |
| Body không có `Content-Length` | Truyền theo framing hợp lệ của protocol | Vẫn được đếm byte thực tế, không bỏ qua giới hạn |
| Nén | Encoded nhỏ, decoded vượt giới hạn | Từ chối trong khi giải nén, không tạo buffer vô hạn |
| Unicode | Chuỗi nhiều byte UTF-8 nhưng ít ký tự | Kiểm tra byte và `maxLength` đúng mục đích |
| Mảng | 0, 1, 100, 101 phần tử | `minItems` và `maxItems` hoạt động |
| JSON lồng nhau | Độ sâu ở ngưỡng và vượt ngưỡng | Parser/validator kết thúc có kiểm soát |
| Nhiều thuộc tính | Object chứa rất nhiều khóa ngoài schema | Bị từ chối theo chính sách |
| Trùng SKU | Hai dòng dùng cùng SKU | Theo quy tắc nghiệp vụ đã công bố |
| Chi phí | 80 dòng hợp schema nhưng dự kiến vượt work budget | Từ chối sớm hoặc chuyển đúng luồng |
| Fan-out | Nhiều lời gọi downstream, có lỗi/timeout | Không mở concurrency vô hạn, có kiểm soát phục hồi |
| Tần suất | Nhiều request nhỏ liên tiếp | Rate limit phát huy tác dụng dù từng request hợp lệ |
| Song song | Nhiều tenant tạo batch đồng thời | Không làm hỏng tính cô lập và quota |
| Retry | Client gửi lại cùng batch sau mất phản hồi | Không áp dụng thao tác hai lần nếu hợp đồng có idempotency |
| Atomic batch | Một mục lỗi trong lô | Không commit một phần nếu cam kết atomic |
| Partial batch | Một mục lỗi nhưng lô cho phép partial | Trả trạng thái từng mục đủ để đối soát |
| Job bất đồng bộ | Tạo job, job thất bại hoặc hủy | Client biết `202` chưa phải hoàn thành |
| PUT/PATCH | Nhiều thao tác cập nhật hoặc filter rộng | Giới hạn số thay đổi thực tế và quyền truy cập |
| Thứ tự lỗi | Vừa thiếu quyền vừa vượt giới hạn | Hành vi theo chính sách bảo mật đã xác định |
| Hạ tầng | Gateway và app đặt giới hạn khác nhau | Không có sự không nhất quán không được công bố |

Đối với kiểm thử hiệu năng, cần quan sát độ trễ, sử dụng RAM/CPU, DB locks, số kết nối và trạng thái dịch vụ phụ thuộc trong điều kiện gần mức tối đa. Với kiểm thử giới hạn 413, xác minh rằng server **không tiêu thụ toàn bộ body quá lớn** trước khi phản hồi.

## 14. Những lỗi thiết kế phổ biến

**Chỉ dùng `maxItems` mà không giới hạn byte.** Mỗi phần tử vẫn có thể rất lớn; cần hạn mức body và độ dài trường.

**Chỉ giới hạn byte mà không kiểm soát số phần tử.** Hàng nghìn object nhỏ vẫn tạo nhiều công việc, lock và sự kiện.

**Đo kích thước sau khi đã đọc/giải nén toàn bộ.** Lỗi này khiến hàng rào an toàn hoạt động quá muộn.

**Giả định mọi request nhỏ đều rẻ.** Bộ lọc hoặc thao tác `recalculate` có thể khuếch đại thành truy vấn diện rộng; cần ngân sách xử lý.

**Sử dụng `429` cho mọi dữ liệu vượt giới hạn.** Client có thể chờ và retry một payload vĩnh viễn sai. Hãy phân biệt kích thước, validation và rate limiting.

**Tự động chia batch mà không xét tính nguyên tử.** Nhiều request độc lập có thể tạo trạng thái một phần khác với một transaction lớn.

**Retry thao tác ghi mà thiếu idempotency.** Khi timeout hoặc mất kết nối, client không chắc thao tác đã commit; retry mù quáng có thể nhân đôi tác dụng.

**Cấu hình gateway và backend không thống nhất.** Client nhận 413 ở mức nhỏ hơn con số tài liệu công bố, hoặc gateway cho phép dữ liệu quá lớn đi sâu vào app.

**Đưa hạn mức thành chi tiết không có phiên bản.** Hạ mức tối đa mà không đánh giá client làm phá luồng tích hợp đang chạy.

**Ghi nguyên payload vào log lỗi.** Chỉ số byte và số phần tử đủ cho đa số phân tích; không cần sao chép dữ liệu nhạy cảm.

## 15. Checklist trước khi phát hành endpoint

- [ ] Đã định nghĩa giới hạn byte body, đơn vị và cách tính encoded/decoded.
- [ ] Đã giới hạn header, stream, giải nén và parser ở các lớp phù hợp.
- [ ] Mảng, object, chuỗi, độ sâu và số operation có ràng buộc phù hợp.
- [ ] Có ngân sách cho công việc DB/downstream và giới hạn concurrency/fan-out.
- [ ] Có rate limit/quota theo danh tính hoặc tenant đáng tin cậy.
- [ ] Đã chọn cách xử lý batch: atomic, partial success hoặc async job.
- [ ] Đã tài liệu hóa idempotency và hành vi retry cho thao tác có tác dụng phụ.
- [ ] `413`, `400/422`, `429` và các lỗi liên quan có ý nghĩa và response nhất quán.
- [ ] Client có thể biết giới hạn trước khi gửi và có hướng chia lô an toàn khi cần.
- [ ] Gateway, ứng dụng và hạ tầng phía sau được cấu hình theo hợp đồng.
- [ ] Đã kiểm thử giá trị sát ngưỡng, payload nén, mảng lồng nhau và request có chi phí cao.
- [ ] Có metric và log an toàn để điều chỉnh giới hạn khi tải thay đổi.
- [ ] Đã đánh giá ảnh hưởng tương thích khi thay đổi con số giới hạn.

Hợp đồng API tốt không chỉ mô tả **một request hợp lệ có hình dạng gì**, mà còn xác định **khối lượng dữ liệu và công việc tối đa mà hệ thống sẵn sàng nhận**. Giới hạn byte bảo vệ đường truyền và bộ nhớ; giới hạn cấu trúc bảo vệ parser và validator; giới hạn khối lượng thao tác bảo vệ cơ sở dữ liệu, các dịch vụ phụ thuộc và độ tin cậy chung. Khi các giới hạn được công bố, thực thi nhất quán và kiểm thử sát ngưỡng, cả client lẫn server đều có thể tích hợp an toàn mà không phải phỏng đoán khả năng chịu tải.

### Tài liệu chuẩn để đối chiếu

- **RFC 9110 — HTTP Semantics**, các mã `413 Content Too Large`, `415 Unsupported Media Type`, `422 Unprocessable Content` và `503 Service Unavailable`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6585 — Additional HTTP Status Codes**, các mã `429 Too Many Requests` và `431 Request Header Fields Too Large`: https://www.rfc-editor.org/rfc/rfc6585
- **JSON Schema Draft 2020-12**, giới hạn `maxItems`, `maxProperties`, `maxLength` và các từ khóa validation: https://json-schema.org/draft/2020-12
- **RFC 9457 — Problem Details for HTTP APIs**, mô hình phản hồi lỗi: https://www.rfc-editor.org/rfc/rfc9457
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**, các rủi ro tài nguyên API: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
