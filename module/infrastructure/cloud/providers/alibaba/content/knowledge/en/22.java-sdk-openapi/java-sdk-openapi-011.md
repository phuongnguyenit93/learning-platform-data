# Phân loại lỗi SDK, HTTP status và lỗi nghiệp vụ dịch vụ

Khi ứng dụng Java gọi Alibaba Cloud OpenAPI, một yêu cầu thất bại có thể do cấu hình và mã Java, đường truyền HTTP, cơ chế xác thực hoặc quy tắc nghiệp vụ của dịch vụ ECS, VPC, RDS hay dịch vụ khác. Nếu gom tất cả thành một lỗi chung rồi thử lại, ứng dụng dễ tạo yêu cầu trùng, làm tăng tải, che khuất nguyên nhân và khiến việc xử lý sự cố kéo dài.

Bài học này thuộc chương **SDK và OpenAPI cho Java** của module **CLOUD_PROVIDERS_ALIBABA**. Nội dung tập trung vào cách phân loại và xử lý lỗi khi tích hợp Alibaba Cloud vào ứng dụng Java, đặc biệt là **Alibaba Cloud SDK V2.0 (Darabonba/Tea, các client OpenAPI được sinh theo sản phẩm)**. Kiến thức có thể ứng dụng khi xây dựng các chức năng quản lý ECS, OSS, VPC, cơ sở dữ liệu, container hay serverless, nhưng từng SDK chuyên dụng có thể sử dụng mô hình ngoại lệ riêng. Khi làm việc với OSS SDK for Java 2.0 hoặc SDK bất đồng bộ, cần đối chiếu tài liệu của chính SDK đó trước khi áp dụng nguyên xi tên lớp trong ví dụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lỗi xảy ra trước khi có HTTP response**, **HTTP status**, **mã lỗi dịch vụ (service error code)** và **trạng thái nghiệp vụ của tài nguyên**.
2. Xác định cách SDK V2.0 Java biểu diễn lỗi qua `TeaException`, `TeaUnretryableException` và các lỗi kiểm tra đầu vào/cấu hình.
3. Đọc đúng thông tin chẩn đoán: HTTP status, `Code`, `Message`, `RequestId`, tên API, vùng (`RegionId`), endpoint và thời gian gọi.
4. Chọn biện pháp xử lý tương ứng: sửa cấu hình, điều chỉnh RAM policy, sửa dữ liệu, giới hạn tốc độ, retry có điều kiện hoặc đối soát trạng thái tài nguyên.
5. Thiết kế logging, phân loại lỗi tại tầng ứng dụng và kiểm thử các nhánh lỗi quan trọng mà không làm lộ thông tin nhạy cảm.

## 2. Một yêu cầu OpenAPI đi qua những lớp nào?

Ví dụ: dịch vụ Java gọi API `DescribeInstances` để liệt kê ECS trong vùng `cn-hangzhou`.

~~~mermaid
flowchart TD
    A["Ứng dụng Java"] --> B["SDK: tạo request, xác thực, ký và kiểm tra đầu vào"]
    B --> C["Mạng / DNS / TLS / HTTP"]
    C --> D["Alibaba Cloud OpenAPI endpoint"]
    D --> E["Dịch vụ ECS / VPC / RDS ..."]
    B -. "Sai cấu hình, thiếu credential, validation" .-> F["Lỗi phía ứng dụng / SDK"]
    C -. "Timeout, DNS, TLS, mất kết nối" .-> G["Lỗi truyền tải; có thể không có HTTP response"]
    D -. "HTTP 4xx / 5xx + Code, Message, RequestId" .-> H["Lỗi API được server trả về"]
    E -. "Không đủ quota, trạng thái không hợp lệ, xung đột tài nguyên" .-> H
    E --> I["HTTP 2xx: request được chấp nhận hoặc xử lý thành công"]
    I --> J["Có thể cần kiểm tra trạng thái tác vụ / tài nguyên tiếp"]
~~~

Cần nhìn một lỗi qua **nhiều trục**, bởi không phải lúc nào chúng cũng có quan hệ một-một:

- **Lớp phát sinh** cho biết lỗi ở phía chương trình, truyền tải hay dịch vụ.
- **HTTP status** mô tả kết quả ở tầng giao thức HTTP, nếu thực sự đã nhận được phản hồi.
- **Service error code** mô tả nguyên nhân chi tiết theo hợp đồng của một API hoặc sản phẩm; ví dụ lỗi phân quyền, sai tham số, giới hạn tần suất hay trạng thái tài nguyên.
- **Kết quả nghiệp vụ** cho biết yêu cầu quản lý hạ tầng đã thực sự đạt trạng thái mong muốn hay chưa. Một HTTP 200/202 không bảo đảm tác vụ bất đồng bộ đã hoàn thành.

| Nhóm lỗi | Dấu hiệu điển hình | Có HTTP response? | Hướng xử lý chính |
|---|---|---|---|
| Kiểm tra đầu vào hoặc cấu hình trong Java/SDK | Thiếu credential, sai RegionId, không tìm được endpoint, validation, lỗi phiên bản thư viện | Thường không | Sửa cấu hình/mã và kiểm tra môi trường chạy |
| Truyền tải mạng | DNS thất bại, timeout kết nối/đọc, lỗi TLS, proxy, kết nối bị ngắt | Có thể không | Kiểm tra mạng/endpoint/timeout; đánh giá tính an toàn khi retry |
| API từ chối yêu cầu | HTTP 400/401/403/404/409/429 và `Code` cụ thể | Thường có | Đọc mã lỗi, sửa tham số, quyền, quota hoặc nhịp gọi |
| Dịch vụ gặp sự cố tạm thời | HTTP 500/502/503/504 | Thường có | Backoff và retry có giới hạn nếu thao tác an toàn |
| Tác vụ chưa đạt trạng thái đích | API tạo tác vụ trả về thành công nhưng ECS/RDS còn đang `Creating`, `Starting` hoặc xử lý bất đồng bộ | Có, thường 2xx | Theo dõi trạng thái qua API phù hợp, timeout ở cấp workflow |

**Lưu ý về thuật ngữ:** nhiều tài liệu Alibaba Cloud gọi các lỗi 4xx là *client-side error* hoặc *business error*. Điều đó nghĩa là yêu cầu bị từ chối vì các ràng buộc phía gọi/ứng dụng; **không có nghĩa** một ngoại lệ Java trên máy khách lúc nào cũng tương ứng với HTTP 4xx.

## 3. Đọc HTTP status đúng ngữ cảnh

HTTP status là mã số ba chữ số do server/gateway trả về. Trong các Alibaba Cloud OpenAPI, quy ước chung là 2xx thành công ở tầng HTTP, 4xx liên quan yêu cầu/quyền/quota, 5xx là phía dịch vụ. Ý nghĩa chi tiết vẫn phụ thuộc từng API.

| HTTP status | Diễn giải thường gặp | Việc cần làm trước khi retry |
|---|---|---|
| **200, 201, 204** | Yêu cầu HTTP thành công; 204 không có body | Kiểm tra dữ liệu và trạng thái nghiệp vụ, nếu có |
| **202** | Yêu cầu được chấp nhận xử lý; có thể chưa hoàn tất | Theo dõi operation/job/resource theo tài liệu API |
| **400 Bad Request** | Thiếu hoặc sai tham số, dữ liệu không đúng định dạng, một số ràng buộc nghiệp vụ | Đọc `Code`/`Message`, sửa input |
| **401 Unauthorized** | Thông tin xác thực không hợp lệ/không được chấp nhận, tùy API | Kiểm tra nguồn credential, thời hạn token và cơ chế ký |
| **403 Forbidden** | RAM thiếu quyền, bị chính sách chặn hoặc dịch vụ chưa được kích hoạt | Xác định Action, Resource, policy/condition; cấp quyền tối thiểu |
| **404 Not Found** | API/endpoint không đúng hoặc tài nguyên không tồn tại; ý nghĩa tùy dịch vụ | Kiểm tra RegionId, endpoint, mã tài nguyên và tên API |
| **408 Request Timeout** | Server hết thời hạn chờ request | Kiểm tra khả năng request đã được xử lý trước khi gửi lại |
| **409 Conflict** | Xung đột thao tác/trạng thái, nếu API sử dụng mã này | Đọc `Code`; chờ trạng thái chuyển hoặc sửa luồng nghiệp vụ |
| **429 Too Many Requests** | Bị giới hạn tốc độ/throttling | Giảm concurrency/QPS, áp dụng backoff và `Retry-After` nếu có |
| **500 Internal Server Error** | Dịch vụ lỗi nội bộ | Retry có giới hạn khi an toàn; ghi nhận `RequestId` |
| **502/503/504** | Gateway upstream lỗi, dịch vụ tạm không sẵn sàng hoặc gateway timeout | Giới hạn retry, theo dõi sức khỏe và đối soát tác vụ có tác dụng phụ |

Ba quy tắc quan trọng:

1. **Không suy lỗi nghiệp vụ chỉ từ HTTP status.** Hai lỗi cùng HTTP 400 có thể cần hành động hoàn toàn khác nhau, chẳng hạn `InvalidParameter` và `QuotaExceeded` (tên mã chỉ mang tính minh họa, tùy API thực tế).
2. **Không suy HTTP status từ tên ngoại lệ.** `TeaException` trong SDK V2.0 thường mang lỗi phản hồi từ API; lấy trạng thái HTTP từ thông tin SDK cung cấp khi có, rồi kết hợp với mã nghiệp vụ.
3. **Không coi HTTP 2xx là kết quả cuối cùng của mọi thao tác quản lý tài nguyên.** Ví dụ tạo ECS được chấp nhận nhưng máy ảo vẫn có thể đang khởi tạo; chương trình cần quan sát trạng thái trước khi kết luận sẵn sàng.

## 4. Cấu trúc lỗi do dịch vụ trả về

Một phản hồi lỗi OpenAPI có thể có dạng sau; đây là **ví dụ giả lập để giải thích các trường**, không phải cam kết rằng mọi sản phẩm đều trả về đúng một JSON schema:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "Code": "Forbidden.RAM",
  "Message": "The RAM identity is not authorized to perform this action.",
  "RequestId": "EXAMPLE-REQ-4D97-A6E3"
}
~~~

Trong thực tế, tên trường, chữ hoa/chữ thường và cấu trúc body có thể khác giữa RPC/ROA, phiên bản API hoặc gateway. Một số service còn cung cấp `HostId`, `Recommend` hoặc chi tiết bổ sung.

| Thành phần | Câu hỏi nó trả lời | Cách dùng |
|---|---|---|
| HTTP status | Server đánh giá yêu cầu HTTP ra sao? | Phân nhóm 2xx/4xx/5xx và chọn nhánh xử lý ban đầu |
| `Code` / `code` | Vì sao dịch vụ từ chối? | Đối chiếu bảng lỗi của **API/product cụ thể**, quyết định có retry hay không |
| `Message` / `message` | Dịch vụ giải thích lỗi như thế nào? | Hiển thị nội bộ có kiểm soát, hỗ trợ điều tra; tránh dùng chuỗi message làm điều kiện logic |
| `RequestId` | Server đánh dấu yêu cầu nào? | Tra cứu OpenAPI Diagnostics hoặc cung cấp cho Alibaba Cloud Support |
| `HostId` / endpoint | Đường truy cập nào xử lý yêu cầu? | Đối chiếu region và endpoint khi chẩn đoán |
| `Recommend` / chi tiết bổ sung | Có gợi ý sửa lỗi nào từ server? | Tham khảo chẩn đoán khi trường này tồn tại |

**RequestId chỉ có khi có đầu mối phía server tạo ra nó.** Với lỗi DNS, cấu hình trước gửi hoặc timeout ở giai đoạn chưa nhận phản hồi, có thể không có `RequestId`. Không tạo ID giả để thay thế. Ứng dụng nên tự gắn thêm một `correlationId`/`traceId` riêng để đối soát log khi chưa có server RequestId.

Nếu gặp HTTP 403 khi gọi `DescribeInstances`, ví dụ trình tự chẩn đoán hợp lý là: xác định đúng identity RAM mà ứng dụng đang dùng, ghi lại tên API/RegionId, kiểm tra policy cho action `ecs:DescribeInstances` và các điều kiện ràng buộc. Với HTTP 404 cần phân biệt “endpoint/API sai” và “tài nguyên không tìm thấy”, dựa trên `Code` từ dịch vụ.

## 5. Ngoại lệ trong Alibaba Cloud SDK V2.0 cho Java

SDK V2.0 dựa trên Tea thường phân loại thành hai nhóm chính trong tài liệu Java chính thức:

### 5.1. `TeaException`: phản hồi lỗi từ OpenAPI

`com.aliyun.tea.TeaException` thường xuất hiện khi dịch vụ đã phản hồi lỗi nghiệp vụ, ví dụ thiếu quyền hoặc tham số không hợp lệ. Các thuộc tính cần dùng:

- `getCode()`: mã lỗi chi tiết do OpenAPI trả về;
- `getMessage()`: mô tả lỗi; tài liệu SDK nói message có thể chứa RequestId;
- `getData()`: `Map<String, Object>` chứa dữ liệu chi tiết của phản hồi lỗi;
- `getStatusCode()`: trạng thái HTTP khi SDK/library đã gán giá trị này; **có thể null** trong một số tình huống/phiên bản.

Không coi `getCode()` là HTTP status. Ví dụ, code có thể là `InvalidParameter` còn HTTP status là `400`. Không khẳng định `getData().get("RequestId")` luôn có; hãy kiểm tra và hỗ trợ khác biệt cấu trúc khi thiết kế tầng logging.

### 5.2. `TeaUnretryableException`: lỗi truyền tải không thể hoàn tất sau các lần thử

`com.aliyun.tea.TeaUnretryableException` liên quan lỗi mạng, chẳng hạn không kết nối được endpoint hoặc timeout sau khi cơ chế thử lại đã hết cơ hội theo cấu hình. SDK cung cấp `getMessage()` và `getLastRequest()` để hỗ trợ điều tra.

Lỗi truyền tải **không chứng minh server chưa thực hiện yêu cầu**: mất kết nối trong lúc chờ response có thể xảy ra sau khi server đã ghi nhận lệnh tạo/xóa tài nguyên. Đặc biệt với API có tác dụng phụ, cần đối soát trạng thái hoặc sử dụng idempotency token nếu API hỗ trợ trước khi quyết định gọi lại.

### 5.3. Lỗi kiểm tra đầu vào, phụ thuộc và cấu hình

Ngoài hai nhóm trên, ứng dụng có thể thấy lỗi validation (ví dụ `ValidateException` trong các SDK sinh mã có hỗ trợ), cấu hình credential, DNS/TLS ở thư viện nền, hoặc `NoSuchMethodError` do xung đột phiên bản dependency. Đây là tín hiệu phải kiểm tra **ngữ cảnh và nguyên nhân gốc**; không tự động gom tất cả vào `TeaException` hay coi tất cả là lỗi HTTP.

Cách tránh nhầm lẫn giữa các thế hệ SDK:

| Hệ SDK | Tên exception quen thuộc | Điều cần nhớ |
|---|---|---|
| **SDK V2.0 Java (Tea/OpenAPI)** | `TeaException`, `TeaUnretryableException` | Ví dụ chính của bài; dùng `RuntimeOptions` cho timeout/retry trên request |
| **SDK Java V1.0/Classic** | `com.aliyuncs.exceptions.ClientException`, `ServerException` | Cách phân loại, API cấu hình và truy xuất metadata khác SDK V2.0 |
| **SDK chuyên dụng, SDK async** | Tùy thư viện/sản phẩm | Kiểm tra hợp đồng lỗi từng SDK, ví dụ OSS Java 2.0 có cơ chế retry và đối tượng lỗi riêng |

## 6. Ví dụ Java: gọi ECS và ghi nhận đủ thông tin lỗi

Ví dụ sử dụng SDK **V2.0** cho ECS và default credentials provider chain. Mã giả định dự án đã khai báo các dependency thích hợp cho `com.aliyun:ecs20140526`, Tea/OpenAPI và Credentials; hãy lấy phiên bản và mã sinh phù hợp từ OpenAPI Explorer của API đang dùng.

~~~java
import com.aliyun.credentials.Client; // Provider chain
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

import java.util.Map;

public class ListEcsInstances {
    public static void main(String[] args) throws Exception {
        Config config = new Config()
                .setCredential(new Client())
                .setRegionId("cn-hangzhou");

        com.aliyun.ecs20140526.Client ecs =
                new com.aliyun.ecs20140526.Client(config);

        RuntimeOptions options = new RuntimeOptions();
        options.connectTimeout = 5_000; // ms
        options.readTimeout = 10_000;   // ms
        options.autoretry = true;       // Cân nhắc bật cho API đọc
        options.maxAttempts = 3;

        DescribeInstancesRequest request = new DescribeInstancesRequest()
                .setRegionId("cn-hangzhou");

        try {
            DescribeInstancesResponse response =
                    ecs.describeInstancesWithOptions(request, options);
            System.out.println("Đã nhận kết quả DescribeInstances.");
            // Xử lý response.body theo schema API đã sinh.

        } catch (TeaUnretryableException e) {
            // Thường là lỗi mạng/timeout sau các lần thử theo cấu hình.
            System.err.println("ECS transport failure: " + e.getClass().getSimpleName());
            // getLastRequest() dùng để chẩn đoán sau khi đã che credential,
            // authorization header, token và dữ liệu nhạy cảm.
            throw e;

        } catch (TeaException e) {
            Integer httpStatus = e.getStatusCode(); // Có thể null
            String serviceCode = e.getCode();
            Map<String, Object> details = e.getData();

            Object requestId = details == null ? null : details.get("RequestId");
            if (requestId == null && details != null) {
                requestId = details.get("requestId");
            }

            System.err.printf(
                    "ECS API error: status=%s, code=%s, requestId=%s%n",
                    httpStatus, serviceCode, requestId);

            // Tại tầng ứng dụng: ánh xạ serviceCode và HTTP status
            // sang loại lỗi nội bộ, sau đó quyết định trả về/đối soát/retry.
            throw e;
        }
    }
}
~~~

**Giới hạn của ví dụ:** cấu trúc `data` và việc điền `statusCode` có thể khác theo bản thư viện và kiểu lỗi. Không in thẳng `getLastRequest()` hay toàn bộ `getData()` vào log production nếu chưa loại bỏ thông tin xác thực, token, số định danh nhạy cảm và dữ liệu người dùng. Nếu ứng dụng dùng RAM role/STS, hãy kiểm tra provider chain hoạt động đúng trên ECS, ACK hoặc môi trường triển khai; không hardcode AccessKey vào mã nguồn.

Ở tầng HTTP REST của chính ứng dụng, nên ánh xạ lỗi sang thông báo an toàn, ví dụ:

~~~json
{
  "error": "CLOUD_PERMISSION_DENIED",
  "message": "Ứng dụng chưa được cấp quyền đọc danh sách ECS.",
  "correlationId": "local-trace-02",
  "retryable": false
}
~~~

Đây là **hợp đồng lỗi của ứng dụng Java**, không phải schema mặc định của Alibaba Cloud. Nên giữ `serviceCode` và `RequestId` trong log có kiểm soát để chẩn đoán, đồng thời trả thông báo ngắn gọn cho người dùng cuối.

## 7. Ma trận xử lý và chính sách retry

Phân loại xong chưa đủ; phải chọn cách phục hồi phù hợp. Chính sách tốt cần xét **loại lỗi, tác vụ có tác dụng phụ không, và mức độ chắc chắn về trạng thái server**.

| Tình huống | Tự retry? | Phản ứng phù hợp |
|---|---|---|
| Validation, thiếu tham số, endpoint cấu hình sai | **Không** | Sửa request/cấu hình; cảnh báo sớm |
| Credential thiếu/hết hạn hoặc RAM bị từ chối | **Không lặp mù quáng** | Làm mới credential qua provider khi phù hợp, sửa quyền/chính sách |
| Tài nguyên không tồn tại hoặc quota cứng đã hết | **Không** nếu không có tín hiệu tạm thời | Kiểm tra resource ID/region, xin quota hoặc đổi thiết kế |
| Throttling/HTTP 429 | **Có điều kiện** | Giảm tốc, exponential backoff có jitter, tôn trọng `Retry-After` nếu service có trả |
| HTTP 5xx có tính tạm thời | **Có điều kiện** | Retry giới hạn số lần, dùng circuit breaker khi lỗi kéo dài |
| Timeout khi gọi API chỉ đọc | **Thường có thể**, nếu request an toàn | Giới hạn attempts và deadline chung |
| Timeout khi tạo/xóa/sửa tài nguyên | **Chỉ sau khi bảo đảm idempotency hoặc đối soát** | Kiểm tra tài nguyên/job trước khi gửi lại |
| HTTP 2xx nhưng tác vụ đang chạy | **Không retry lệnh tạo một cách máy móc** | Poll API mô tả trạng thái có giới hạn thời gian |

Tài liệu Alibaba Cloud SDK V2.0 Java nêu rõ cơ chế retry SDK dành cho **lỗi mạng**, **không tự retry lỗi nghiệp vụ** như tham số sai hay tài nguyên không tồn tại. Retry mặc định **tắt**; khi bật có thể cấu hình trên `RuntimeOptions`. Vì vậy, ứng dụng vẫn cần lớp xử lý riêng cho throttling/5xx theo hợp đồng API, đồng thời tránh các vòng retry chồng lên nhau.

~~~java
RuntimeOptions options = new RuntimeOptions();
options.autoretry = true;
options.maxAttempts = 3;
options.connectTimeout = 5_000;
options.readTimeout = 10_000;

// Chỉ gán chính sách này vào request đã đánh giá về tính an toàn khi retry.
// Ví dụ: các API truy vấn read-only.
~~~

`RuntimeOptions` có hiệu lực theo lời gọi sử dụng instance đó và thường ưu tiên cao hơn cấu hình mặc định của client. Thời gian chờ kết nối mặc định của SDK V2.0 Java được tài liệu nêu là 5.000 ms và thời gian đọc là 10.000 ms; hãy điều chỉnh theo độ trễ thực tế của hệ thống, giới hạn tổng thời gian workflow và mục tiêu SLO.

Nếu triển khai **retry ở tầng ứng dụng** cho mã lỗi tạm thời, thuật toán nên có:

1. **Số lần tối đa** và **deadline toàn cục**, tránh retry vô hạn.
2. **Exponential backoff + jitter**, ví dụ ngẫu nhiên quanh 200 ms, 400 ms, 800 ms với trần thời gian phù hợp, để nhiều instance không đồng loạt gọi lại.
3. **Điều kiện rõ ràng theo `Code` và hợp đồng API**, không retry toàn bộ 4xx.
4. **Idempotency token** nếu API tạo tài nguyên hỗ trợ, hoặc **read-after-failure** để kiểm tra trạng thái trước khi lặp thao tác ghi.
5. **Rate limit/circuit breaker** ở tầng ứng dụng và metrics về số lần retry, độ trễ, lỗi cuối cùng.

Không giả định rằng SDK tự động retry 429 hoặc mọi 5xx theo cùng quy tắc; chính sách được tài liệu hóa cho Java V2.0 nhắm tới lỗi mạng, còn hành vi của API và thư viện khác phải được xác minh riêng.

## 8. Quy trình chẩn đoán lỗi trong ứng dụng thực tế

Giả sử một service Spring Boot nhận yêu cầu “tạo ECS” nhưng phía Java báo thất bại. Có thể thực hiện quy trình sau.

### Bước 1: Xác định yêu cầu đã đến đâu

- Có lỗi ngay tại khởi tạo `Config` hoặc khi lấy credential? Kiểm tra default credential chain, biến môi trường, RAM role/STS và version dependency.
- Có lỗi DNS, TLS, proxy hoặc timeout? Kiểm tra DNS/endpoint, VPC/NAT, security group, firewall, TLS trust store, timeout và tình trạng đường truyền.
- Có phản hồi HTTP 4xx/5xx? Ghi status, code, RequestId và chuyển sang bước tiếp.

**Không hiển thị AccessKey secret hoặc toàn bộ request đã ký trong log.** Không chạy retry liên tục chỉ để “xem có hết lỗi hay không”.

### Bước 2: Đọc service error code trước khi chỉnh cấu hình

Ví dụ HTTP 403 đi kèm thông báo không được quyền thực hiện `ecs:DescribeInstances`. Hành động đúng là xác định RAM identity đang sử dụng và policy liên quan. Ví dụ HTTP 400 báo thiếu tham số bắt buộc thì sửa model request; tăng timeout không thể giải quyết vấn đề này.

Một HTTP 404 có thể là sai RegionId/endpoint, API không tồn tại hoặc một resource ID không đúng. Đọc tài liệu lỗi riêng của API rồi so khớp ngữ cảnh trước khi quyết định sửa điều gì.

### Bước 3: Kiểm tra tác dụng phụ của lần gọi đã thất bại

Với `RunInstances`, thao tác tạo RDS hay tạo tài nguyên lưu trữ, timeout ở phía client không đủ để kết luận thao tác chưa diễn ra. Cần tra cứu bằng token chống lặp hoặc định danh tài nguyên/operation theo khả năng của API, sau đó mới cân nhắc gửi lại lệnh.

Trong các workflow nhiều bước (ví dụ tạo VPC → vSwitch → ECS), một phần đã thành công phải được ghi nhận để có thể **resume** hoặc **compensate**; không nên lặp cả chuỗi mù quáng.

### Bước 4: Thu thập thông tin đủ để hỗ trợ

Một bản ghi sự cố nên chứa: `operation`, `product`, `regionId`, **endpoint** (không kèm secret), loại exception, HTTP status nếu có, service code, RequestId nếu có, correlationId nội bộ, số attempts, elapsed time, trạng thái idempotency/đối soát. Dùng metrics để đếm lỗi theo `product/operation/errorCode`; tránh đưa giá trị RequestId vào nhãn metrics vì sẽ tạo cardinality rất lớn.

### Bước 5: Tra cứu bằng RequestId

Nếu phản hồi có `RequestId`, sử dụng **Alibaba Cloud OpenAPI Diagnostics** và tài liệu error codes của sản phẩm; khi cần chuyển cho bộ phận hỗ trợ, cung cấp requestId, region, API, thời điểm và mô tả đã loại bỏ thông tin nhạy cảm. Nếu không có RequestId, tập trung vào log kết nối/credential, trace nội bộ và thời điểm gặp lỗi.

## 9. Phân tích một số ca điển hình

### Ca A: Không lấy được credential trong ứng dụng chạy trên ECS/ACK

**Dấu hiệu:** thông báo tương tự `unable to get credentials from any of the providers in the chain`, hoặc provider trả lỗi trước khi gửi request.

**Nhận định:** đây thường là lỗi cấu hình xác thực phía ứng dụng hoặc môi trường. Hướng xử lý: xác nhận role gắn với ECS/ACK, thông tin STS, chuỗi provider và quyền truy cập metadata cần thiết. Không coi đó là HTTP 403 của API đích khi chưa có bằng chứng server nhận yêu cầu.

### Ca B: HTTP 400 do request thiếu tham số

**Dấu hiệu:** `TeaException`, HTTP status có thể là 400; code/message nêu tham số không hợp lệ hoặc bắt buộc.

**Hành động:** kiểm tra request object theo tài liệu đúng phiên bản API. Thêm validation ở tầng service trước khi gọi SDK. **Không retry** cùng payload.

### Ca C: HTTP 403 do thiếu quyền RAM

**Dấu hiệu:** server phản hồi 403 và mô tả Action bị từ chối.

**Hành động:** kiểm tra role thực sự được sử dụng, policy của role, resource scope và conditions. Chỉ cấp đủ quyền cho API cần thiết; tránh giải quyết bằng tài khoản có quyền quản trị rộng.

### Ca D: Bị throttling khi đồng thời liệt kê hàng nghìn tài nguyên

**Dấu hiệu:** API trả mã lỗi throttling hoặc HTTP 429 theo tài liệu sản phẩm.

**Hành động:** giới hạn số luồng gọi, dùng queue/semaphore, cache kết quả đọc khi phù hợp, backoff có jitter. Nếu dịch vụ công bố quota QPS, điều chỉnh tốc độ phù hợp. Không dùng retry tức thì trên tất cả worker vì dễ làm nặng thêm tình trạng.

### Ca E: Timeout khi tạo ECS

**Dấu hiệu:** `TeaUnretryableException`/timeout, không biết server đã tạo instance chưa.

**Hành động:** kiểm tra có thể dùng idempotency token trên operation/phiên bản API tương ứng; tra cứu kết quả bằng API mô tả instance hoặc job; chỉ gửi lại khi đã xác minh không gây tạo trùng. Trạng thái cuối cùng của tài nguyên quan trọng hơn việc client có nhận đủ response hay không.

### Ca F: HTTP 200 nhưng tài nguyên vẫn chưa sẵn sàng

**Dấu hiệu:** gọi API quản lý thành công, nhưng tài nguyên đang trong quá trình tạo hoặc chuyển trạng thái.

**Hành động:** dùng mô hình polling trạng thái có timeout và backoff, đánh giá điều kiện sẵn sàng theo tài liệu dịch vụ. Đây là **trạng thái workflow** chứ không phải lỗi truyền tải SDK.

## 10. Gợi ý thiết kế tầng phân loại lỗi trong ứng dụng Java

Có thể chuẩn hóa thành các loại ứng dụng sau để service/controller xử lý nhất quán:

~~~java
enum CloudFailureKind {
    LOCAL_CONFIGURATION,
    NETWORK_UNCERTAIN,
    AUTHENTICATION,
    AUTHORIZATION,
    INVALID_REQUEST,
    RESOURCE_STATE,
    THROTTLED,
    SERVICE_TEMPORARY,
    UNKNOWN_REMOTE
}
~~~

Các loại trên là **mô hình nội bộ gợi ý**, không phải enum do Alibaba Cloud phát hành. Một bộ phân loại thực tế có thể ưu tiên:

1. **Chưa có HTTP response:** xác định nguyên nhân local/credential/transport; với timeout ghi `NETWORK_UNCERTAIN`, đặc biệt cho thao tác ghi.
2. **Có service error code:** đối chiếu danh mục code đã xác nhận từ sản phẩm, ví dụ một số code biểu diễn thiếu quyền, quota, tài nguyên đang bận hoặc throttling.
3. **Có HTTP status nhưng code chưa nhận diện:** dùng 401/403/429/5xx làm tín hiệu dự phòng, ghi `UNKNOWN_REMOTE` khi không đủ thông tin; không suy đoán quá mức từ message.
4. **Có HTTP 2xx:** phân loại tiếp kết quả nghiệp vụ của operation và trạng thái tài nguyên nếu có.

Ví dụ ánh xạ quy tắc ở mức khái niệm:

| Tín hiệu | Loại nội bộ gợi ý | Hành động ứng dụng |
|---|---|---|
| Không lấy được credential từ provider | `LOCAL_CONFIGURATION` | Fail fast, báo cấu hình deployment |
| Timeout khi tạo resource, chưa đối soát | `NETWORK_UNCERTAIN` | Truy vấn trạng thái, chặn tạo trùng |
| HTTP 401 | `AUTHENTICATION` | Làm mới xác thực đúng quy trình, kiểm tra cơ chế ký |
| HTTP 403 hoặc mã từ chối quyền đã xác nhận | `AUTHORIZATION` | Kiểm tra RAM policy |
| HTTP 400 + mã tham số không hợp lệ | `INVALID_REQUEST` | Trả lỗi nhập liệu/contract cho client |
| Mã tài nguyên đang bận hoặc xung đột | `RESOURCE_STATE` | Chờ trạng thái phù hợp hoặc báo thao tác bị chặn |
| HTTP 429 hoặc mã throttling đã xác nhận | `THROTTLED` | Backoff, giảm QPS |
| HTTP 503 hoặc mã tạm thời được tài liệu hóa | `SERVICE_TEMPORARY` | Retry có giới hạn, theo dõi lỗi |

**Lưu ý:** bộ phân loại không nên tự động “đoán” bằng biểu thức khớp mọi chuỗi chứa `Invalid`, `Denied` hay `Quota`. Mỗi sản phẩm có error code riêng; nên khai báo ánh xạ theo tài liệu rồi kiểm thử với response giả lập tương ứng.

## 11. Những lỗi thiết kế cần tránh

1. **Bắt `Exception` rồi trả HTTP 500 chung cho mọi lỗi.** Hậu quả là lỗi dữ liệu/quyền bị giấu và khó vận hành. Cần ghi đủ ngữ cảnh đã kiểm soát và ánh xạ hợp lý ở tầng ứng dụng.
2. **Retry mọi 4xx.** Sai tham số/thiếu quyền sẽ không tự được sửa bằng lặp request, gây tốn quota và log nhiễu.
3. **Retry thao tác ghi khi timeout mà không đối soát.** Có thể tạo tài nguyên trùng hoặc gây thay đổi trạng thái không mong muốn.
4. **Đồng nhất `Code` với HTTP status.** Mã dịch vụ là string chuyên biệt, thường không phải `400`/`403`.
5. **Tin rằng HTTP 200 là tài nguyên đã sẵn sàng.** Các thao tác cloud thường bất đồng bộ.
6. **Log toàn bộ request/response và credentials.** Có nguy cơ lộ AccessKey, token, dữ liệu cá nhân, nội dung tài nguyên.
7. **Dùng chỉ `Message` để viết if/else.** Message có thể thay đổi; nên dựa vào mã lỗi đã công bố.
8. **Gộp lỗi OSS SDK, Classic SDK, SDK V2.0 và async SDK vào cùng tên exception.** Cần adapter theo thư viện cụ thể.

## 12. Thực hành: xây một bộ kiểm tra lỗi nhỏ

Thiết lập một Java service gọi API `DescribeInstances` bằng credential có phạm vi tối thiểu và tạo các test với response giả lập hoặc stub của adapter. Không cần cố tình tạo sự cố thật trên tài khoản production.

| Thử nghiệm | Dữ liệu/tình huống mô phỏng | Kết quả mong đợi |
|---|---|---|
| 1 | Credential provider không tìm thấy thông tin xác thực | Phân loại local configuration, không gọi lại liên tục |
| 2 | HTTP 400 + service code báo sai tham số | Phân loại invalid request, số retry = 0 |
| 3 | HTTP 403 + thông báo thiếu quyền API | Phân loại authorization, log API và RegionId |
| 4 | HTTP 429/throttling | Backoff, giới hạn attempts và QPS |
| 5 | Timeout đọc `DescribeInstances` | Chỉ retry trong giới hạn an toàn |
| 6 | Timeout khi gọi API tạo resource | Đối soát và kiểm soát idempotency trước khi gửi lại |
| 7 | HTTP 200 nhưng resource còn `Creating` | Tiếp tục quan sát trạng thái, chưa báo hoàn tất |

**Tiêu chí đạt:** với mỗi ca, log có `correlationId`, không lộ secret, loại lỗi có ý nghĩa, quyết định retry chính xác và không tạo tài nguyên trùng khi có mất kết nối. Có thể bổ sung metrics theo `product`, `operation`, `errorCode`, `httpStatus` và số lần retry; giữ RequestId trong trace/log để truy vết sự cố cụ thể.

## 13. Tài liệu tham khảo

- [Alibaba Cloud SDK — Exception handling for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling): `TeaException`, `TeaUnretryableException` và chẩn đoán với RequestId.
- [Alibaba Cloud OpenAPI Explorer — HTTP status codes](https://www.alibabacloud.com/help/en/openapi/developer-reference/http-status-codes): quy ước HTTP 2xx, 4xx, 5xx và sự phụ thuộc vào từng API.
- [Alibaba Cloud SDK — Retry mechanism for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries): retry lỗi mạng, `RuntimeOptions`, mặc định và số attempts.
- [Alibaba Cloud SDK — Timeout mechanism for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration): `connectTimeout`, `readTimeout` và độ ưu tiên cấu hình.
- [Alibaba Cloud SDK — Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq): lỗi credential, quyền, endpoint, timeout và dependency thường gặp.
- [Alibaba Cloud ECS — Use SDK for Java](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java): cách gọi API với request, `RuntimeOptions` và xử lý ngoại lệ.
- [Alibaba Cloud API Gateway — Error codes](https://www.alibabacloud.com/help/en/api-gateway/error-codes): minh họa mối liên hệ giữa HTTP status và error code; không coi bảng của API Gateway là danh mục chung cho mọi sản phẩm.

**Ghi nhớ khi vận hành:** phân loại đúng **nguồn lỗi → HTTP status (nếu có) → service code → kết quả nghiệp vụ**, rồi mới quyết định sửa đầu vào, sửa quyền, giới hạn tốc độ, thử lại hay đối soát trạng thái tài nguyên.
