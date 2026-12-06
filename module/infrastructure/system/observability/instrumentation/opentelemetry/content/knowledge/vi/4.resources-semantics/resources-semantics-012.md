# Schema URL và giới hạn hỗ trợ biến đổi schema

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích schema URL trong mô hình dữ liệu OpenTelemetry và phân biệt nó với endpoint xuất telemetry.
- Nhận biết schema URL ở cấp resource và instrumentation scope.
- Mô tả cách schema mô tả phiên bản quy ước thuộc tính và các phép biến đổi giữa phiên bản.
- Phân biệt việc gắn nhãn schema với việc thực sự chuyển đổi dữ liệu.
- Đánh giá giới hạn của biến đổi tự động, đặc biệt khi thay đổi ngữ nghĩa, cấu trúc metric hoặc dữ liệu lịch sử.
- Lập kế hoạch nâng cấp instrumentation Java/Spring Boot mà vẫn duy trì khả năng truy vấn telemetry qua nhiều phiên bản.

## 1. Vì sao telemetry cần schema?

Telemetry được tạo ra bởi nhiều dịch vụ, thư viện và phiên bản instrumentation. Theo thời gian, quy ước đặt tên thuộc tính có thể thay đổi để rõ nghĩa hơn hoặc thống nhất giữa các loại tín hiệu. Ví dụ, một phiên bản instrumentation có thể ghi tên thuộc tính môi trường theo quy ước cũ, trong khi phiên bản mới sử dụng tên thuộc tính đã được chuẩn hóa.

Nếu các dịch vụ nâng cấp ở những thời điểm khác nhau, backend có thể nhận dữ liệu cùng mô tả một khái niệm nhưng dùng các tên hoặc cấu trúc khác nhau. Dashboard, truy vấn và cảnh báo khi đó phải xử lý nhiều dạng dữ liệu.

Schema cung cấp thông tin về cấu trúc và ý nghĩa của dữ liệu telemetry. Trong OpenTelemetry, schema URL là định danh cho schema áp dụng vào một phần dữ liệu. Schema có thể mô tả cách chuyển đổi từ một phiên bản quy ước sang phiên bản khác, giúp các thành phần tương thích hiểu cách diễn giải dữ liệu trong quá trình nâng cấp.

Ví dụ về thay đổi tên thuộc tính:

~~~text
Quy ước cũ                         Quy ước mới
deployment.environment     ->     deployment.environment.name
~~~

Đây là ví dụ về một phép đổi tên thuộc tính. Nếu một thành phần chỉ đổi tên trường trong dữ liệu mà không xác định đúng phiên bản schema và ngữ nghĩa, nó có thể tạo ra dữ liệu không nhất quán hoặc ghi đè một giá trị có ý nghĩa khác.

## 2. Schema URL là gì?

Schema URL là một URL nhận diện schema mô tả cách diễn giải một phần telemetry. Trong hệ sinh thái OpenTelemetry, schema URL thường trỏ đến schema được công bố cho một phiên bản quy ước. Giá trị này được gắn cùng dữ liệu để thành phần tiếp nhận biết dữ liệu được tạo theo schema nào.

Ví dụ minh họa:

~~~text
https://opentelemetry.io/schemas/1.XX.0
~~~

Đường dẫn trên chỉ minh họa hình thức của schema URL; phiên bản thực tế phải tương ứng với schema mà instrumentation hoặc SDK sử dụng. Không nên tự điền phiên bản mới nhất chỉ vì muốn dữ liệu có vẻ cập nhật.

Schema URL có ba vai trò chính:

- **Nhận diện phiên bản:** cho biết bộ quy ước schema nào áp dụng cho dữ liệu.
- **Hỗ trợ tương thích:** cung cấp điểm tham chiếu để thành phần có hỗ trợ schema migration tìm quy tắc chuyển đổi.
- **Giữ ngữ cảnh nguồn gốc:** giúp điều tra vì sao hai dịch vụ tạo thuộc tính khác nhau dù cùng phát ra một loại telemetry.

Schema URL không phải endpoint nhận telemetry. Endpoint OTLP chỉ định nơi ứng dụng hoặc Collector gửi dữ liệu; schema URL nhận diện schema dùng để diễn giải dữ liệu. Hai giá trị này có mục đích khác nhau và không thể thay thế cho nhau.

Schema URL cũng không tự thực hiện biến đổi. Chỉ gắn URL vào telemetry không có nghĩa là thuộc tính đã được đổi tên, chuẩn hóa hoặc kiểm tra. Thành phần xử lý phải có khả năng đọc schema và thực hiện phép biến đổi tương ứng thì dữ liệu mới thay đổi.

## 3. Schema URL ở cấp resource và instrumentation scope

OpenTelemetry có thể gắn schema URL ở nhiều cấp vì một nhóm dữ liệu có thể chứa thông tin được tạo từ những nguồn khác nhau.

### 3.1. Resource schema URL

Resource mô tả thực thể phát ra telemetry, chẳng hạn order-service, phiên bản 2.3.1 và môi trường production. Resource schema URL nhận diện schema áp dụng cho các thuộc tính resource.

Ví dụ, một resource có thể chứa service.name, service.version và deployment.environment.name. Schema URL đi cùng resource giúp thành phần xử lý hiểu quy ước thuộc tính resource tại thời điểm dữ liệu được tạo.

Khi nhiều instance cùng dịch vụ phát telemetry, mỗi resource có thể có các giá trị instance khác nhau. Tuy nhiên, các resource vẫn cần tuân theo cùng quy ước schema nếu chúng sử dụng cùng bộ thuộc tính.

### 3.2. Instrumentation scope schema URL

Instrumentation scope mô tả thư viện hoặc thành phần tạo telemetry, thường gồm tên và phiên bản. Scope schema URL nhận diện schema mà instrumentation scope sử dụng cho dữ liệu do thành phần đó tạo ra.

Ví dụ, HTTP instrumentation của một phiên bản thư viện có thể tạo span với một bộ thuộc tính HTTP cụ thể. Sau khi nâng cấp thư viện, tên hoặc cấu trúc thuộc tính có thể thay đổi. Scope schema URL giúp nhận biết quy ước gắn với dữ liệu do instrumentation đó tạo ra.

### 3.3. Vì sao không nên gộp hai cấp?

Resource và instrumentation scope mô tả hai nguồn ngữ cảnh khác nhau. Một ứng dụng có thể có resource được cấu hình bởi đội nền tảng, trong khi spans được tạo bởi nhiều instrumentation scope độc lập. Vì vậy, schema URL ở cấp resource không mặc nhiên mô tả toàn bộ thuộc tính do mọi instrumentation scope tạo ra.

| Cấp dữ liệu | Mô tả | Ví dụ |
|---|---|---|
| Resource | Danh tính và thuộc tính của thực thể phát telemetry | service.name, service.version, deployment.environment.name |
| Instrumentation scope | Danh tính thư viện hoặc thành phần tạo telemetry | Tên và phiên bản HTTP instrumentation |
| Span attributes | Ngữ cảnh của một thao tác | HTTP request method, route, status |
| Metric attributes | Chiều phân nhóm phép đo | route, method, status code |

Khi kiểm tra dữ liệu OTLP, hãy xem schema URL ở đúng cấp. Đừng suy luận rằng tất cả dữ liệu trong một request đều dùng một schema duy nhất.

## 4. Schema mô tả điều gì?

Schema OpenTelemetry là tài liệu mô tả cấu trúc và quy ước ngữ nghĩa của telemetry. Schema có thể mô tả phiên bản schema, các thành phần dữ liệu liên quan và những phép biến đổi được định nghĩa giữa các phiên bản.

Một schema migration có thể mô tả những thay đổi như:

- Đổi tên thuộc tính nhưng giữ nguyên ý nghĩa.
- Di chuyển thuộc tính sang vị trí hoặc cấu trúc khác.
- Chuẩn hóa giá trị hoặc biểu diễn thuộc tính.
- Thay đổi tên hoặc cấu trúc dữ liệu theo một quy ước mới, nếu có quy tắc chuyển đổi rõ ràng.

Ví dụ, một quy tắc chuyển đổi có thể ánh xạ thuộc tính môi trường từ tên cũ sang tên mới:

~~~text
Input:
  deployment.environment = production

Output:
  deployment.environment.name = production
~~~

Phép biến đổi này chỉ an toàn khi schema xác nhận hai thuộc tính biểu diễn cùng một ý nghĩa trong ngữ cảnh đang xét. Nếu tên mới có phạm vi hoặc ý nghĩa khác, đổi tên đơn thuần sẽ làm sai dữ liệu.

Schema URL là định danh của schema áp dụng, còn tài liệu schema chứa thông tin mô tả và quy tắc. Một hệ thống có thể lưu schema ở nơi riêng, cache schema hoặc đóng gói quy tắc chuyển đổi trong thành phần xử lý. Không nên giả định mọi backend đều tải schema từ URL mỗi khi nhận telemetry.

## 5. Quá trình biến đổi schema

Biến đổi schema là quá trình chuyển telemetry từ một schema nguồn sang schema đích bằng các quy tắc tương ứng. Một luồng tổng quát:

~~~text
Application / instrumentation
  |
  | telemetry + source schema URL
  v
Collector or compatible transformation component
  |
  | identify source and target schema
  | apply supported migration rules
  v
Telemetry with target schema URL
  |
  v
Backend
~~~

Một quy trình biến đổi cần có các bước:

1. **Nhận diện schema nguồn:** đọc schema URL từ resource hoặc instrumentation scope.
2. **Xác định schema đích:** chọn phiên bản quy ước mà pipeline hoặc backend cần sử dụng.
3. **Kiểm tra đường chuyển đổi:** xác nhận có quy tắc từ phiên bản nguồn đến phiên bản đích và các phiên bản trung gian nếu cần.
4. **Áp dụng phép biến đổi:** thay đổi đúng phần dữ liệu được schema mô tả.
5. **Kiểm tra kết quả:** xác nhận thuộc tính, kiểu dữ liệu và ý nghĩa sau biến đổi phù hợp với schema đích.
6. **Cập nhật schema URL:** chỉ gắn schema URL đích khi dữ liệu đã được chuyển đổi đầy đủ theo schema đó.

Nếu không tìm thấy quy tắc chuyển đổi hoặc thành phần không hỗ trợ loại dữ liệu đang xét, pipeline nên giữ nguyên dữ liệu và schema URL nguồn, đồng thời ghi nhận vấn đề. Gắn schema URL đích khi dữ liệu vẫn ở định dạng cũ khiến backend diễn giải sai và làm mất khả năng truy nguyên nguồn gốc.

### 5.1. Chuyển đổi theo từng bước

Giả sử telemetry được tạo theo schema A, còn hệ thống đích cần schema C. Nếu chỉ có quy tắc A sang B và B sang C, thành phần xử lý phải hỗ trợ cả hai bước và thực hiện đúng thứ tự:

~~~text
Schema A  --->  Schema B  --->  Schema C
             migration       migration
~~~

Không phải mọi cặp phiên bản đều có đường chuyển đổi trực tiếp. Việc có thể nối nhiều migration phụ thuộc vào quy tắc của từng bước và khả năng của thành phần xử lý. Nếu một bước bị thiếu hoặc không tương thích, không được giả định rằng có thể nhảy qua bước đó.

### 5.2. Biến đổi cần giữ nguồn gốc

Khi biến đổi telemetry, cần giữ khả năng biết dữ liệu ban đầu đến từ schema nào. Tùy thiết kế hệ thống, có thể lưu bản gốc, ghi nhận phiên bản nguồn trong metadata quản trị hoặc theo dõi số liệu migration. Điều này đặc biệt hữu ích khi phải điều tra dữ liệu đã bị đổi tên, loại bỏ hoặc chuẩn hóa.

Không phải hệ thống nào cũng lưu bản gốc song song vì chi phí có thể tăng đáng kể. Nếu không lưu bản gốc, hãy ghi lại phiên bản quy tắc, thời điểm áp dụng và phạm vi dữ liệu được chuyển đổi.

## 6. Những biến đổi thường có thể hỗ trợ

Khả năng biến đổi phụ thuộc schema và thành phần thực thi. Các ví dụ dưới đây mô tả dạng thay đổi có thể được xử lý khi có quy tắc rõ ràng:

| Loại thay đổi | Ví dụ | Điều kiện |
|---|---|---|
| Đổi tên thuộc tính | deployment.environment sang deployment.environment.name | Hai tên có cùng ý nghĩa trong phiên bản nguồn và đích |
| Chuẩn hóa giá trị | Chuẩn hóa cách biểu diễn một giá trị enum | Quy tắc xác định được các giá trị tương đương |
| Di chuyển trường | Chuyển thuộc tính từ cấu trúc cũ sang cấu trúc mới | Schema mô tả rõ vị trí và kiểu dữ liệu đích |
| Đổi tên thuộc tính metric | Chuyển tên metric theo quy ước mới | Đơn vị, loại phép đo và ngữ nghĩa không thay đổi hoặc có quy tắc chuyển đổi |
| Bổ sung metadata schema | Gắn schema URL đích sau migration | Toàn bộ phần dữ liệu thuộc phạm vi schema đã được chuyển đổi |

Không nên tự suy diễn phép biến đổi từ tên trường. Hai thuộc tính có tên gần giống nhau vẫn có thể khác về đơn vị, phạm vi hoặc ý nghĩa. Schema migration chỉ đáng tin cậy khi quy tắc chuyển đổi được định nghĩa cho chính thay đổi đó.

## 7. Giới hạn của hỗ trợ biến đổi schema

Schema URL và schema migration giúp quản lý thay đổi, nhưng không bảo đảm mọi dữ liệu đều có thể chuyển đổi tự động.

### 7.1. Không phải thành phần nào cũng hỗ trợ schema migration

Một SDK, Java agent, Collector processor hoặc backend có thể truyền và lưu schema URL mà không thực hiện chuyển đổi. Một số thành phần chỉ xử lý thuộc tính theo cấu hình thủ công. Một số khác hỗ trợ một tập schema hoặc tín hiệu giới hạn.

Vì vậy, phải kiểm tra tài liệu và phiên bản của đúng thành phần đang chạy. Đừng kết luận rằng Collector tự động chuyển đổi mọi telemetry chỉ vì dữ liệu có schema URL. Cũng không nên cho rằng backend sẽ tự sửa các thuộc tính cũ khi truy vấn.

### 7.2. Không thể suy ra ngữ nghĩa chỉ từ tên thuộc tính

Đổi tên thuộc tính là thao tác kỹ thuật; bảo toàn ý nghĩa là vấn đề ngữ nghĩa. Nếu thuộc tính mới thay đổi phạm vi, đơn vị, định nghĩa hoặc điều kiện ghi nhận, việc sao chép giá trị cũ sang tên mới có thể làm sai kết quả.

Ví dụ, một trường thời gian có thể đổi từ mili giây sang giây. Chỉ đổi tên mà không đổi đơn vị sẽ khiến dashboard hiển thị sai độ trễ. Nếu định nghĩa phép đo cũng thay đổi, ngay cả phép đổi đơn vị cũng chưa đủ để bảo đảm dữ liệu tương đương.

### 7.3. Thay đổi metric có thể không đảo ngược được

Metric có thể thay đổi tên, đơn vị, loại dữ liệu, temporality, monotonicity hoặc cách tổng hợp. Không phải thay đổi nào cũng có phép biến đổi chính xác.

Ví dụ, một histogram đã được tổng hợp theo các bucket nhất định không thể luôn tái tạo chính xác một phân phối khác nếu dữ liệu gốc cần thiết không còn. Một counter đã bị tổng hợp hoặc downsample cũng không thể phục hồi mọi điểm đo ban đầu. Schema URL không thể khôi phục thông tin đã bị loại bỏ.

### 7.4. Thuộc tính tùy chỉnh có thể không có quy tắc

Ứng dụng có thể tạo attributes nội bộ như order.validation.type hoặc dependency.name. Schema chuẩn không nhất thiết biết ý nghĩa của các trường này. Nếu tổ chức thay đổi tên hoặc cấu trúc thuộc tính tùy chỉnh, cần tự quản lý migration và kiểm tra tất cả nơi sử dụng.

Không nên dùng quy tắc chung để đổi tên mọi thuộc tính có cùng tiền tố nếu các trường đó có ý nghĩa khác nhau. Quy tắc tùy chỉnh cần phạm vi rõ ràng theo resource, scope và signal.

### 7.5. Schema URL không phải cơ chế xác thực dữ liệu

Một schema URL cho biết schema được khai báo cho dữ liệu; nó không chứng minh rằng mọi thuộc tính thực tế đều hợp lệ. Dữ liệu vẫn có thể thiếu trường, sai kiểu, chứa giá trị không hợp lệ hoặc không tuân thủ quy ước.

Nếu cần kiểm tra chất lượng, hãy dùng validation hoặc kiểm tra dữ liệu riêng. Không coi việc schema URL có mặt là bằng chứng telemetry đã hợp lệ.

### 7.6. Không tự động sửa dữ liệu lịch sử

Biến đổi trong pipeline ingest thường áp dụng cho dữ liệu đi qua pipeline kể từ khi cấu hình được bật. Dữ liệu đã lưu trước đó có thể vẫn mang schema cũ.

Để thống nhất truy vấn lịch sử, cần một chiến lược riêng: backfill dữ liệu, tạo view tương thích, chuyển đổi khi truy vấn hoặc duy trì truy vấn hỗ trợ nhiều schema. Mỗi cách có chi phí và giới hạn khác nhau. Không nên giả định rằng nâng cấp Java agent hôm nay sẽ thay đổi các span và metric đã lưu từ tuần trước.

### 7.7. Resource và scope có thể dùng schema khác nhau

Một resource có thể được tạo bởi cấu hình ứng dụng hoặc detector, trong khi instrumentation scope được tạo bởi thư viện. Hai phần có thể mang schema URL khác nhau. Thành phần biến đổi phải hiểu đúng phạm vi áp dụng của từng schema.

Nếu chỉ biến đổi resource attributes mà bỏ qua scope hoặc signal attributes thuộc một schema khác, dữ liệu sau migration có thể chỉ được chuyển đổi một phần. Cần kiểm tra đầy đủ cả resource, scope và các thuộc tính tín hiệu nằm trong phạm vi schema.

## 8. Áp dụng trong ứng dụng Java/Spring Boot

Trong ứng dụng Java/Spring Boot, schema URL thường được gắn bởi SDK hoặc instrumentation tạo telemetry. Khi dùng Java agent, các thư viện instrumentation chịu trách nhiệm tạo spans và scope metadata theo phiên bản mà chúng triển khai. Resource của ứng dụng có thể được cấu hình riêng bằng service name, version và các thuộc tính môi trường.

Các biến môi trường như OTEL_SERVICE_NAME và OTEL_RESOURCE_ATTRIBUTES chủ yếu cấu hình danh tính và thuộc tính resource. Chúng không phải lệnh tổng quát để chuyển mọi telemetry từ một schema URL sang schema URL khác.

Khi nâng cấp Java agent hoặc instrumentation:

1. Xác định phiên bản agent, SDK và instrumentation đang dùng.
2. Đọc ghi chú phát hành và semantic conventions liên quan để nhận diện thuộc tính thay đổi.
3. Kiểm tra schema URL được phát ra ở resource và instrumentation scope.
4. Xác định backend và Collector có hỗ trợ schema migration cần thiết hay không.
5. Nếu cần chuyển đổi, triển khai quy tắc ở thành phần thực sự hỗ trợ và giới hạn phạm vi theo schema nguồn.
6. Gửi telemetry thử nghiệm trước khi nâng cấp toàn bộ dịch vụ.
7. Kiểm tra truy vấn, dashboard, cảnh báo và liên kết traces-metrics-logs sau migration.

Ví dụ một phần dữ liệu OTLP minh họa schema URL ở cấp resource và scope:

~~~json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "order-service" }
          }
        ]
      },
      "schemaUrl": "https://opentelemetry.io/schemas/1.XX.0",
      "scopeSpans": [
        {
          "scope": {
            "name": "http-instrumentation",
            "version": "x.y.z"
          },
          "schemaUrl": "https://opentelemetry.io/schemas/1.YY.0",
          "spans": []
        }
      ]
    }
  ]
}
~~~

Đây là cấu trúc minh họa, không phải cấu hình để sao chép nguyên trạng vào ứng dụng. Phiên bản URL cần lấy từ instrumentation thực tế; ví dụ cố ý dùng các phiên bản ký hiệu. Khi đọc dữ liệu, hãy kiểm tra schema URL ở cấp resource và scope thay vì giả định chúng phải giống nhau.

## 9. Tổ chức migration an toàn trong pipeline

Một quy trình nâng cấp schema nên được quản lý như một thay đổi hợp đồng dữ liệu.

### 9.1. Lập danh mục thay đổi

Trước khi triển khai, lập bảng các thuộc tính bị ảnh hưởng:

| Thuộc tính nguồn | Thuộc tính đích | Thay đổi ngữ nghĩa? | Phép xử lý |
|---|---|---|---|
| deployment.environment | deployment.environment.name | Không, nếu đúng quy ước migration | Đổi tên theo schema |
| http.duration.ms | http.request.duration | Có thể khác đơn vị hoặc kiểu đo | Kiểm tra đơn vị và kiểu dữ liệu trước |
| order.validation.type | order.validation.kind | Theo quy ước nội bộ | Cần migration tùy chỉnh và kiểm thử |

Các tên trong bảng là ví dụ minh họa. Chỉ dùng mapping thực tế được xác nhận từ schema và phiên bản instrumentation của hệ thống.

### 9.2. Kiểm thử bằng dữ liệu đại diện

Tạo dữ liệu thử nghiệm cho cả trường hợp bình thường và ngoại lệ:

- Resource có đầy đủ service name, version, environment và instance.
- Spans từ nhiều instrumentation scope.
- Metric counter, gauge hoặc histogram có các thuộc tính liên quan.
- Logs có trace ID và span ID.
- Dữ liệu thiếu thuộc tính, giá trị không nhận diện được và schema URL không có mapping.

So sánh dữ liệu trước và sau migration. Kiểm tra số lượng bản ghi, kiểu dữ liệu, đơn vị, giá trị, quan hệ span và khả năng truy vấn. Với metric, kiểm tra kết quả tổng hợp; với trace, kiểm tra cấu trúc và thời lượng; với log, kiểm tra khả năng liên kết.

### 9.3. Triển khai theo giai đoạn

Có thể nâng cấp một nhóm dịch vụ hoặc một môi trường trước, sau đó mở rộng khi truy vấn và dashboard hoạt động đúng. Trong giai đoạn chuyển tiếp, backend có thể cần truy vấn hỗ trợ cả tên thuộc tính cũ và mới.

Theo dõi số bản ghi theo schema URL, số bản ghi được chuyển đổi, số lỗi migration và dữ liệu không có mapping. Các chỉ số này giúp biết khi nào có thể kết thúc giai đoạn tương thích.

### 9.4. Kế hoạch quay lui

Nếu migration làm sai dữ liệu hoặc truy vấn, cần có cách quay lại cấu hình cũ. Với dữ liệu đã được chuyển đổi và ghi đè, việc quay lui có thể không khôi phục được giá trị gốc. Vì vậy, cần quyết định trước có lưu bản gốc, chạy song song hoặc có thể phát lại dữ liệu hay không.

Không thay đổi schema URL đích cho dữ liệu chưa được chuyển đổi đầy đủ. Khi một phần migration thất bại, hãy giữ lại thông tin schema nguồn và báo lỗi để xử lý có kiểm soát.

## 10. Kiểm tra và chẩn đoán vấn đề schema

Khi backend hiển thị thuộc tính trùng lặp hoặc dashboard không tìm thấy dữ liệu, hãy kiểm tra theo thứ tự:

1. **Kiểm tra nguồn:** phiên bản Java agent, SDK và instrumentation nào đã tạo telemetry?
2. **Kiểm tra metadata:** resource và instrumentation scope có schema URL không? Các URL có đúng với phiên bản thư viện không?
3. **Kiểm tra pipeline:** Collector có component hỗ trợ migration đang được cấu hình không? Component có nhận diện đúng schema nguồn và schema đích không?
4. **Kiểm tra phạm vi:** migration áp dụng cho resource, scope, traces, metrics hay logs? Có tín hiệu nào chưa được xử lý?
5. **Kiểm tra kết quả:** thuộc tính sau chuyển đổi có đúng tên, kiểu, đơn vị và ý nghĩa không? Schema URL đã được cập nhật đúng chưa?
6. **Kiểm tra backend:** dữ liệu lịch sử có dùng schema cũ không? Query có hỗ trợ cả hai dạng không?

Một số biểu hiện và hướng điều tra:

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Thuộc tính cũ và mới cùng xuất hiện | Dữ liệu từ nhiều phiên bản hoặc migration không đồng nhất | Phân nhóm theo schema URL và phiên bản dịch vụ |
| Backend không đổi tên thuộc tính | Thành phần chỉ truyền schema URL hoặc không hỗ trợ migration | Kiểm tra khả năng của processor/backend |
| Thuộc tính mới có giá trị sai | Mapping hoặc chuyển đổi đơn vị không chính xác | Đối chiếu schema nguồn, đích và dữ liệu mẫu |
| Trace có resource và scope schema khác nhau | Hai cấp được tạo bởi các thành phần khác nhau | Kiểm tra từng schema URL ở đúng cấp |
| Dashboard mất dữ liệu sau nâng cấp | Query chỉ dùng tên thuộc tính cũ hoặc mới | Cập nhật truy vấn hỗ trợ giai đoạn chuyển tiếp |
| Dữ liệu lịch sử vẫn theo schema cũ | Migration chỉ áp dụng cho ingest mới | Thiết kế backfill hoặc truy vấn tương thích |

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi schema URL là endpoint OTLP | Cấu hình sai đường gửi dữ liệu | Phân biệt URL nhận diện schema và endpoint nhận telemetry |
| Gắn schema URL mới nhưng không chuyển dữ liệu | Metadata nói một phiên bản, nội dung theo phiên bản khác | Chỉ cập nhật URL sau khi migration đầy đủ |
| Giả định Collector luôn tự chuyển schema | Thuộc tính cũ đi thẳng vào backend | Kiểm tra component và phiên bản hỗ trợ cụ thể |
| Đổi tên thuộc tính mà không kiểm tra ngữ nghĩa | Dashboard hoặc phân tích sai | Xác minh đơn vị, phạm vi và định nghĩa |
| Bỏ qua schema URL của instrumentation scope | Một phần thuộc tính vẫn ở quy ước cũ | Kiểm tra cả resource và scope |
| Nghĩ migration mới sẽ sửa dữ liệu lịch sử | Truy vấn theo thời gian cho kết quả không nhất quán | Có kế hoạch backfill hoặc tương thích query |
| Không kiểm thử metric sau migration | Sai đơn vị, aggregation hoặc cardinality | Kiểm thử dữ liệu phân phối và kết quả tổng hợp |
| Không lưu dấu vết migration | Khó giải thích nguồn gốc dữ liệu đã đổi | Ghi phiên bản quy tắc, thời điểm và phạm vi áp dụng |

## 12. Nguyên tắc quản lý schema trong hệ thống nhiều dịch vụ

Hãy coi schema là một phần của hợp đồng dữ liệu giữa ứng dụng, Collector và backend. Mỗi nhóm cần biết phiên bản instrumentation đang phát telemetry, schema URL ở cấp resource và scope, cùng những quy tắc chuyển đổi được hỗ trợ.

Khi nâng cấp, xác định rõ schema nguồn, schema đích và đường migration. Kiểm tra thay đổi thuộc tính theo ngữ nghĩa, không chỉ theo tên. Thử nghiệm trên cả ba tín hiệu, xác nhận dashboard và truy vấn, đồng thời theo dõi dữ liệu cũ và mới trong giai đoạn chuyển tiếp.

Nếu không có quy tắc chuyển đổi đáng tin cậy, giữ nguyên schema nguồn và xử lý tương thích ở tầng truy vấn hoặc theo một kế hoạch migration riêng. Việc giữ đúng metadata nguồn giúp tránh diễn giải sai và cho phép đội vận hành truy nguyên cách dữ liệu được tạo.

## Kết luận

Schema URL nhận diện schema dùng để diễn giải telemetry và có thể hỗ trợ các thành phần tương thích chuyển dữ liệu giữa các phiên bản quy ước. OpenTelemetry có schema URL ở cấp resource và instrumentation scope vì hai cấp mô tả những nguồn ngữ cảnh khác nhau. Schema URL tự nó không biến đổi hay xác thực dữ liệu; việc migration phụ thuộc vào quy tắc cụ thể và khả năng của SDK, Collector processor hoặc backend. Thay đổi ngữ nghĩa, metric đã tổng hợp, thuộc tính tùy chỉnh và dữ liệu lịch sử đều có giới hạn chuyển đổi. Với Java/Spring Boot, cần kiểm tra phiên bản instrumentation, schema URL thực tế và toàn bộ pipeline trước khi nâng cấp rộng.
