# Kết nối, thời gian chờ xử lý và hạn chót của toàn bộ lời gọi

Khi ứng dụng bán hàng gọi API tạo đơn, một phản hồi chậm có thể bắt nguồn từ rất nhiều nơi: chờ lấy kết nối trong pool, phân giải DNS, thiết lập TCP và TLS, gửi dữ liệu, xếp hàng ở API gateway, xử lý nghiệp vụ, gọi dịch vụ kho, hoặc đọc body phản hồi. Vì vậy, câu “API timeout sau 3 giây” **chưa đủ để mô tả điều gì đã hết thời gian và kết quả nghiệp vụ hiện ở trạng thái nào**.

Trong thiết kế API như một hợp đồng giao tiếp giữa các hệ thống, cần tách bạch:

- **Thời gian chờ kết nối (connection timeout):** giới hạn thời gian một giai đoạn thiết lập kết nối được phép kéo dài.
- **Thời gian chờ xử lý/phản hồi (response or operation timeout):** giới hạn chờ một giai đoạn xử lý hoặc một phần phản hồi, tùy thành phần áp dụng.
- **Hạn chót toàn lời gọi (overall deadline):** thời điểm cuối cùng mà phía gọi còn chấp nhận tiếp tục công việc, bao gồm các giai đoạn trước và sau xử lý, cũng như các lần thử lại nếu có.
- **Hủy (cancellation):** tín hiệu yêu cầu dừng công việc khi không còn cần kết quả; tín hiệu này không tự bảo đảm mọi hệ thống đã dừng hoặc đã hoàn tác hiệu ứng nghiệp vụ.

Một thiết kế tốt làm rõ ngân sách thời gian của lời gọi, cách truyền hạn chót qua chuỗi dịch vụ, xử lý kết quả không chắc chắn sau timeout và cách quan sát nguyên nhân chậm. Những quyết định này ảnh hưởng trực tiếp đến **độ tin cậy, hiệu năng, bảo mật và tính nhất quán của API tích hợp**.

## 1. Theo dõi một lời gọi HTTP từ lúc bắt đầu đến khi hoàn tất

Xét một ứng dụng gửi yêu cầu `POST /v1/orders` đến dịch vụ đơn hàng. Phản hồi `201 Created` chỉ đến khi nhiều bước đã hoàn thành.

~~~mermaid
sequenceDiagram
    participant C as Client bán hàng
    participant G as API Gateway
    participant O as Orders API
    participant I as Inventory API
    C->>C: Chờ pool, DNS, TCP, TLS nếu cần
    C->>G: Gửi request headers và body
    G->>G: Xác thực, kiểm tra giới hạn, điều phối
    G->>O: Chuyển tiếp request
    O->>O: Xác thực nghiệp vụ, ghi nhận yêu cầu
    O->>I: Kiểm tra/giữ tồn kho
    I-->>O: Trạng thái tồn kho
    O-->>G: 201 Created + Location
    G-->>C: Response headers và body
    C->>C: Đọc hết body, kiểm tra kết quả
~~~

Ở góc nhìn phía gọi, có thể tách thời gian thành các pha:

1. **Chuẩn bị yêu cầu:** đọc cấu hình, lấy token, chọn địa chỉ đích và chờ kết nối có sẵn trong pool.
2. **Giải quyết địa chỉ/kết nối nếu cần:** DNS, TCP handshake, TLS handshake, proxy hoặc tunnel, tùy hạ tầng và việc tái sử dụng kết nối.
3. **Gửi request:** ghi headers và body; body lớn hoặc mạng chậm khiến giai đoạn này kéo dài.
4. **Chờ response headers:** bên nhận định tuyến, xác thực, xếp hàng, xử lý nghiệp vụ và có thể gọi dịch vụ phụ thuộc.
5. **Đọc response body:** dữ liệu được truyền từng phần, giải nén và parse; chậm sau khi có headers vẫn là lời gọi chưa hoàn tất.
6. **Kết thúc:** đóng body hoặc trả kết nối về pool; ghi log, metric, trace và cập nhật trạng thái ứng dụng.

Không phải lời gọi nào cũng trải qua mọi pha. Khi **tái sử dụng kết nối**, client có thể không cần phân giải DNS hoặc thiết lập TCP/TLS mới. Khi dùng HTTP/2, nhiều request có thể chạy trên các stream của cùng kết nối. Một proxy có thể tạo thêm các pha kết nối khác giữa gateway và backend; một bộ cân bằng tải có thể xếp hàng trước khi request vào handler.

**Điểm phân biệt quan trọng:** thời gian từ lúc bắt đầu request đến khi nhận **byte đầu tiên của response** (thường đo bằng time to first byte, TTFB) chưa phải thời gian đọc **toàn bộ phản hồi**. Với body vài trăm MB hoặc stream không kết thúc, sự khác biệt này quyết định cách áp dụng timeout.

### Timeline minh họa

~~~text
Bắt đầu lời gọi
|--chờ pool--|--DNS/TCP/TLS--|--gửi request--|--server xử lý--|--đọc body--|
t0                                                                     t_end
|<----------------------- thời gian toàn lời gọi ----------------------->|

                    ^ kết nối đã sẵn sàng
                                                     ^ response headers đến
~~~

Đo thời gian cho từng pha giúp phân biệt “không kết nối được” với “kết nối được nhưng server xử lý quá lâu”, hoặc “server phản hồi sớm nhưng client đọc body chậm”.

## 2. Các loại timeout thường gặp và phạm vi tác động

**Timeout là một quy tắc giới hạn chờ**; tên cấu hình khác nhau giữa thư viện, framework, proxy và giao thức. Không được giả định mọi tham số mang tên `timeout` đều chặn toàn bộ lời gọi.

| Loại giới hạn | Pha liên quan | Nó không mặc nhiên bao gồm |
| --- | --- | --- |
| **Pool-acquisition timeout** | Thời gian chờ lấy kết nối/slot từ pool | Thời gian xử lý của request sau khi lấy được kết nối |
| **DNS resolution timeout** | Chờ tra địa chỉ tên miền | TCP/TLS hoặc response body; nhiều thư viện không có cấu hình DNS riêng |
| **Connect timeout** | Thời gian thiết lập kết nối đến đích, thường liên quan TCP và đôi khi đường đi DNS tùy thư viện | Thời gian server xử lý nghiệp vụ và trả dữ liệu |
| **TLS handshake timeout** | Thời gian hoàn tất bắt tay TLS | Đọc body sau khi đã kết nối bảo mật |
| **Write/send timeout** | Ghi headers/body request vào kết nối | Chờ server hoàn tất xử lý |
| **Response-header timeout / TTFB timeout** | Chờ response headers sau khi đã gửi request | Đọc hết response body |
| **Read timeout / idle-read timeout** | Giới hạn chờ dữ liệu từ kết nối theo cách thư viện định nghĩa | Không nhất thiết là giới hạn tổng thời gian đọc toàn bộ body |
| **Handler/processing timeout** | Thời gian một server/gateway cho xử lý một request | Toàn bộ hành trình từ góc nhìn client, đặc biệt DNS và kết nối |
| **Proxy/connection idle timeout** | Thời gian kết nối hoặc luồng không có hoạt động theo chính sách hạ tầng | Không mặc nhiên là deadline của tác vụ nghiệp vụ |
| **Overall timeout / deadline** | Toàn bộ công việc phía gọi coi là một lời gọi, theo phạm vi đã định nghĩa | Không tự đảo ngược tác dụng nghiệp vụ nếu phía server đã thực hiện |

Ví dụ với một thư viện có thể cấu hình `connectTimeout = 500 ms` và `readTimeout = 2 s`, điều đó **không chứng minh rằng toàn bộ lời gọi chỉ kéo dài tối đa 2,5 s**. Việc chờ pool, DNS, nhiều lượt đọc body, redirect, retry và xử lý sau khi nhận dữ liệu có thể nằm ngoài các giới hạn đó.

### Connect timeout không phải response timeout

**Tình huống A:** hostname hợp lệ nhưng không thể thiết lập kết nối đến địa chỉ đích. Client có thể gặp lỗi kết nối hoặc connect timeout, và request chưa đến handler của ứng dụng đích.

**Tình huống B:** TCP/TLS đã kết nối; client gửi request nhưng server đang chờ một truy vấn cơ sở dữ liệu. Connect timeout không giúp giới hạn giai đoạn này. Cần response-header timeout, handler timeout hoặc deadline toàn lời gọi.

**Tình huống C:** server trả headers ngay nhưng body có kích thước lớn và truyền rất chậm. Response-header timeout đã được thỏa mãn; muốn kiểm soát giai đoạn tiếp theo phải có quy tắc đọc body hoặc deadline toàn lời gọi.

### Idle-read timeout không chắc giới hạn được tổng thời gian đọc

Một số thư viện coi read timeout là thời gian chờ **giữa các lần nhận dữ liệu**. Nếu server cứ gửi một lượng nhỏ trước khi cửa sổ timeout kết thúc, body có thể tiếp tục rất lâu. Chẳng hạn:

~~~text
Đọc byte đầu: 1,9 s
Đọc byte tiếp: 1,9 s
Đọc byte tiếp: 1,9 s
...
Read timeout mỗi lần: 2 s → không nhất thiết timeout
Nhưng tổng lời gọi đã vượt 5,7 s
~~~

Các thư viện khác có thể gán nghĩa khác cho read timeout; phải kiểm tra tài liệu của client cụ thể. **Muốn giới hạn tổng thời gian**, cần deadline theo toàn lời gọi hoặc một cơ chế tổng thời gian đọc được định nghĩa rõ.

### Idle connection timeout khác request timeout

`IdleConnTimeout` ở một HTTP client thường liên quan đến thời gian một **kết nối đang rảnh trong pool** được giữ trước khi đóng. Nó không giới hạn thời gian handler xử lý một request đang chạy. Tương tự, proxy có thể đóng kết nối nhàn rỗi hoặc ngắt một luồng không có dữ liệu trong thời gian dài; đây là cấu hình kết nối, không phải định nghĩa rằng công việc đã thất bại trong nghiệp vụ.

## 3. Hạn chót toàn lời gọi (deadline) và ngân sách thời gian

Một **duration timeout** biểu diễn “được chờ tối đa bao lâu kể từ lúc bắt đầu pha này”. Một **deadline** biểu diễn “đến thời điểm nào phải ngừng chờ”. Khi bắt đầu lời gọi tại `t0`, có thể đặt:

\[
D = t_0 + B
\]

Trong đó `B` là ngân sách thời gian tổng cộng. Ở một thời điểm `t`, thời gian còn lại:

\[
R(t) = \max(0, D - t)
\]

Giới hạn thời gian cho một bước phụ nên được tính trên phần còn lại:

\[
B_{\text{phase}} = \min(B_{\text{phase,max}}, R(t))
\]

Cách này ngăn mỗi tầng hoặc mỗi lần retry tự bắt đầu một đồng hồ mới, khiến thời gian toàn lời gọi vượt quá kỳ vọng của phía gọi.

**Ví dụ ngân sách 3 giây** cho thao tác đọc một đơn hàng:

| Giai đoạn | Ngân sách hướng dẫn | Lưu ý |
| --- | --- | --- |
| Chờ pool + kết nối nếu cần | Tối đa 500 ms | Nếu kết nối có sẵn, phần thời gian không dùng vẫn còn cho các bước khác |
| Gửi request và chờ phản hồi | Phần lớn ngân sách còn lại | Bao gồm gateway, xếp hàng, handler và các dependency |
| Đọc/parse response | Chừa một phần thời gian | Phản hồi có headers không đồng nghĩa client đã đọc hết |
| Trả kết quả hoặc lỗi cho phía gọi | Trước hạn chót 3 s | Không mở mới deadline 3 s cho mỗi lần retry |

Các giá trị là **giả định minh họa**, không phải khuyến nghị chung cho mọi API. Chọn deadline dựa trên mục tiêu trải nghiệm, phân vị độ trễ thực tế, hạn mức hạ tầng và độ quan trọng nghiệp vụ.

### Một deadline giúp kiểm soát cả retry

Giả sử client có **3.000 ms** từ đầu đến cuối. Lần đầu mất 1.200 ms rồi lỗi tạm thời; client đợi thêm 250 ms trước khi thử lại. Khi bắt đầu thử lần hai, chỉ còn khoảng **1.550 ms**. Nếu tạo một timeout 3.000 ms mới cho lần hai, client có thể vượt thời hạn ban đầu đã cam kết.

~~~text
Deadline tổng = 3.000 ms
Attempt 1      0 ------------ 1.200 ms   (lỗi tạm)
Backoff                     1.200 -- 1.450 ms
Attempt 2                            1.450 ------ <= 3.000 ms
                                                     |
                                                hết ngân sách
~~~

Hệ thống nên chỉ retry nếu còn đủ thời gian để request mới có cơ hội thành công. Backoff, thời gian thiết lập kết nối, đọc body và xử lý dữ liệu đều phải nằm trong ngân sách cuối cùng.

### Dùng đồng hồ phù hợp

Trong **cùng một tiến trình**, phép đo khoảng thời gian nên dùng **đồng hồ đơn điệu (monotonic clock)** để tránh lỗi do đồng hồ hệ thống bị chỉnh. Nếu cần truyền deadline sang tiến trình khác, có thể truyền **thời gian còn lại** theo một cơ chế đã định nghĩa, hoặc timestamp tuyệt đối có cân nhắc sai lệch đồng hồ và thời gian truyền. Không gửi một timestamp rồi giả định đồng hồ tất cả máy luôn chính xác tuyệt đối.

Trong gRPC có ngữ nghĩa deadline và cơ chế truyền hạn chót được hỗ trợ bởi thư viện tương ứng. Với HTTP/JSON thông thường, **không có một header `Timeout` tùy ý nào được mọi server tự động hiểu như deadline**; muốn truyền ngân sách cần quy ước ứng dụng và triển khai nhất quán ở hai phía.

## 4. Deadline qua gateway, nhiều dịch vụ và hệ thống phụ thuộc

Trong môi trường microservice, một request có thể đi qua gateway, dịch vụ đơn hàng, dịch vụ kho và cơ sở dữ liệu. Nếu mỗi tầng có **timeout riêng 5 giây** nhưng request cấp trên chỉ được phép mất 3 giây, nhiều thao tác có thể tiếp tục chạy dù người dùng không còn chờ.

~~~mermaid
sequenceDiagram
    participant C as Client (deadline 3s)
    participant G as API gateway
    participant O as Orders service
    participant I as Inventory service
    C->>G: GET /orders (còn ~3s)
    G->>O: Chuyển request + giới hạn còn lại
    O->>I: Gọi dependency với budget nhỏ hơn
    Note over I: Có thể chờ DB hoặc service khác
    alt Inventory đáp ứng trong ngân sách
        I-->>O: Kết quả
        O-->>G: Đơn hàng
        G-->>C: 200 OK
    else Hết ngân sách
        C--xG: Client ngừng chờ
        G--xO: Hủy/timeout nếu hỗ trợ
        O--xI: Chuyển tín hiệu hủy nếu hỗ trợ
    end
~~~

Một cấu hình hợp lý thường cần ràng buộc giữa các tầng. Chẳng hạn trong **một kịch bản minh họa**:

| Thành phần | Giới hạn hướng dẫn | Vai trò |
| --- | --- | --- |
| Client end-to-end | 3,0 s | Hạn chót nhìn từ người dùng |
| API gateway | 2,8 s | Có khoảng đệm để gateway trả lỗi hoặc phản hồi |
| Orders handler | 2,5 s | Có thời gian xử lý kết quả và trả về gateway |
| Lời gọi Inventory | ≤ phần ngân sách Orders còn lại, tối đa 1,8 s | Tránh chặn handler quá lâu |

Các con số này **chỉ mang tính minh họa**; không có quy luật mọi hệ thống đều phải chọn khoảng đệm 200–300 ms. Khi triển khai cần đo độ trễ thực tế, xét thời gian mạng, cách gateway tính timeout và tính chất công việc. Với nhiều bước chạy tuần tự, ngân sách phải được phân bổ theo thứ tự; với các bước song song, cùng một deadline có thể giới hạn tất cả.

### Deadline propagation và cancellation

Khi dịch vụ nhận request có deadline còn lại `R`, một lời gọi con có thể áp dụng giới hạn:

~~~text
child_budget = min(parent_remaining_budget, dependency_max_budget)
if child_budget <= 0:
    stop_before_starting_new_work()
else:
    call_dependency_with_deadline(child_budget)
~~~

Các quyết định quan trọng:

- Chuyển deadline hoặc remaining budget qua client library, RPC context hay metadata đã được hệ thống chuẩn hóa.
- Truyền **tín hiệu hủy** tới truy vấn DB, HTTP client hoặc xử lý bất đồng bộ ở nơi có hỗ trợ.
- Không khởi động thêm truy vấn hoặc retry khi thời gian còn lại không đủ để tạo giá trị.
- Nếu hủy chỉ có tác dụng ở một số tầng, ghi nhận rằng các tầng còn lại vẫn có thể tiếp tục.
- Tách **request cần trả nhanh** với **job cần xử lý đến cùng**: tác vụ lâu nên có ID, trạng thái và cơ chế kiểm tra riêng thay vì ép toàn bộ công việc nằm trong deadline ngắn.

**Hủy request không đồng nghĩa rollback giao dịch.** Dịch vụ có thể đã ghi đơn hàng thành công trước khi nhận tín hiệu hủy. Vì vậy, client cần cơ chế lấy lại trạng thái thay vì kết luận “không có đơn hàng”.

## 5. Ví dụ cấu hình timeout trong một HTTP client Go

Đoạn Go dưới đây minh họa sự khác biệt giữa **giới hạn pha kết nối/phản hồi** và **deadline của request**. Các giá trị cần điều chỉnh bằng đo đạc thực tế; trong ví dụ dùng request đọc tài nguyên.

~~~go
package main

import (
    "context"
    "errors"
    "fmt"
    "io"
    "net"
    "net/http"
    "time"
)

func readOrder(parent context.Context, orderID string) error {
    dialer := &net.Dialer{
        Timeout:   500 * time.Millisecond,
        KeepAlive: 30 * time.Second,
    }

    transport := &http.Transport{
        DialContext:           dialer.DialContext,
        TLSHandshakeTimeout:   600 * time.Millisecond,
        ResponseHeaderTimeout: 2 * time.Second,
        MaxIdleConnsPerHost:   20,
        IdleConnTimeout:       90 * time.Second,
    }

    client := &http.Client{
        Transport: transport,
        Timeout:   4 * time.Second, // giới hạn bổ sung từ client
    }

    // Hạn chót của lời gọi này: 3 giây, ngắn hơn Client.Timeout.
    ctx, cancel := context.WithTimeout(parent, 3*time.Second)
    defer cancel()

    url := "https://api.example.com/v1/orders/" + orderID
    req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
    if err != nil {
        return err
    }
    req.Header.Set("Accept", "application/json")

    resp, err := client.Do(req)
    if err != nil {
        if errors.Is(ctx.Err(), context.DeadlineExceeded) {
            return fmt.Errorf("đã hết deadline của lời gọi: %w", err)
        }
        return err
    }
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusOK {
        return fmt.Errorf("HTTP status %d", resp.StatusCode)
    }

    // Ví dụ giới hạn kích thước phản hồi nhằm tránh đọc body vô hạn.
    const maxBodyBytes = 1 << 20 // 1 MiB
    body, err := io.ReadAll(io.LimitReader(resp.Body, maxBodyBytes+1))
    if err != nil {
        return err
    }
    if len(body) > maxBodyBytes {
        return fmt.Errorf("response body quá lớn")
    }

    // Parse và kiểm tra dữ liệu JSON theo schema của API tại đây.
    _ = body
    return nil
}
~~~

Điểm cần hiểu từ mã ví dụ:

1. `Dialer.Timeout` giới hạn việc thiết lập kết nối theo ngữ nghĩa dial của Go; quá trình phân giải địa chỉ có thể nằm trong đường dial tùy trình phân giải/cấu hình. Nó không đợi server xử lý nghiệp vụ.
2. `TLSHandshakeTimeout` chỉ giới hạn TLS handshake; `ResponseHeaderTimeout` giới hạn chờ response headers **sau khi gửi request**, không giới hạn đọc toàn bộ body.
3. `IdleConnTimeout` dành cho kết nối **nhàn rỗi được giữ lại để tái sử dụng**, không phải request đang xử lý.
4. `http.Client.Timeout` là giới hạn tổng cho request do client này thực hiện, trong khi `context.WithTimeout` tạo deadline **theo lời gọi cụ thể**, có thể được truyền từ tác vụ cha. Trong ví dụ deadline 3 giây có hiệu lực trước giới hạn client 4 giây nếu cả hai cùng bắt đầu trong thời điểm minh họa.
5. Context của request vẫn có thể hủy quá trình đọc `resp.Body`. Phải đọc hết phản hồi cần thiết và đóng body đúng cách; chỉ nhận được `resp.StatusCode` chưa chứng minh body đã đọc đầy đủ.

Trong ứng dụng thực tế, **không nên tạo một `Transport` mới cho từng request** như mã minh họa. Hãy tạo và tái sử dụng một transport/client được quản lý theo vòng đời ứng dụng để tận dụng connection pooling; request-specific deadline có thể đặt bằng context như ví dụ. Đồng thời cần giới hạn số kết nối và concurrency phù hợp để tránh quá tải dependency.

### Ví dụ dễ hiểu nhầm với Python Requests

~~~python
import requests

response = requests.get(
    "https://api.example.com/v1/orders/ord_517",
    timeout=(0.5, 2.0)  # connect timeout, read timeout
)
response.raise_for_status()
order = response.json()
~~~

Đối với thư viện `requests`, cặp timeout trên đặt giới hạn kết nối và thời gian chờ đọc theo ngữ nghĩa của thư viện; nó **không phải một hạn chót 2,5 giây cho toàn bộ chuỗi**. Nếu thiết kế yêu cầu deadline cứng cho toàn lời gọi, cần dùng một cơ chế ngân sách/hủy phù hợp với môi trường thực thi, không suy từ phép cộng hai tham số này.

## 6. Client timeout, server timeout và gateway timeout không đồng nghĩa

Một request có thể đi qua các thành phần độc lập, mỗi thành phần có đồng hồ và chính sách riêng:

~~~text
Client --(HTTPS)--> Load balancer / Gateway --(HTTP)--> API service --(RPC)--> DB/service
  |                       |                         |                  |
  | overall deadline      | upstream timeout        | handler timeout  | query timeout
  | connect/read limits   | idle/connection limits  | work cancellation | lock wait limit
~~~

Kết quả có thể khác nhau tùy tầng nào hết thời gian trước:

| Thành phần hết thời gian | Client có thể quan sát | Điều còn chưa chắc chắn |
| --- | --- | --- |
| Chờ pool hoặc kết nối của client | Exception/timeout phía client, có thể không có status HTTP | Request có đến server hay chưa, tùy đã gửi tới đâu |
| Client hết deadline khi đang chờ | Timeout/cancellation phía client | Server có thể tiếp tục xử lý, đã commit hay chưa |
| Gateway chờ upstream quá lâu | Có thể nhận `504 Gateway Timeout` | Upstream có thể vẫn đang chạy |
| Backend chủ động báo bận/không sẵn sàng | Có thể nhận `503 Service Unavailable` | Bao lâu có thể thử lại còn tùy chính sách |
| Server tự hết thời gian xử lý | Có thể trả lỗi theo hợp đồng nếu chưa gửi response | Nếu headers/body đã bắt đầu gửi, không thể “đổi” thành status code mới một cách tùy ý |
| Kết nối bị reset hoặc body bị cắt | Lỗi mạng/lỗi đọc/parse, có thể không có HTTP response hoàn chỉnh | Hiệu ứng nghiệp vụ đã xảy ra hay chưa |

### Những mã HTTP cần phân biệt

- **`408 Request Timeout`:** server không nhận được request hoàn chỉnh trong thời gian muốn chờ theo ngữ nghĩa HTTP; **không đồng nghĩa** với việc server đã mất quá lâu để xử lý nghiệp vụ sau khi nhận request.
- **`504 Gateway Timeout`:** gateway/proxy không nhận được phản hồi kịp thời từ upstream cần thiết để hoàn thành request.
- **`502 Bad Gateway`:** gateway/proxy nhận phản hồi không hợp lệ từ upstream hoặc gặp lỗi khi giao tiếp với upstream theo cách triển khai.
- **`503 Service Unavailable`:** dịch vụ tạm không thể xử lý, ví dụ quá tải hoặc bảo trì; có thể đi kèm `Retry-After`.
- **`429 Too Many Requests`:** phía gọi vượt giới hạn; có thể đi kèm `Retry-After` để điều tiết lần gọi tiếp theo.

Một số proxy ghi mã **`499`** khi client đã đóng kết nối trước khi server trả phản hồi. Đây là **quy ước log không chuẩn hóa của một số hệ thống**, không phải mã HTTP chuẩn mà ứng dụng có thể luôn kỳ vọng nhận được.

Đặc biệt, **khi client tự timeout thì thường không có HTTP status code từ server**. Ứng dụng cần xử lý timeout ở lớp transport/client thay vì chờ một JSON lỗi từ API.

### Lỗi sau khi response đã bắt đầu

Một server có thể đã gửi `200 OK` cùng headers nhưng kết nối hỏng trước khi truyền hết body. Client nhận được status `200` nhưng **không có biểu diễn hợp lệ hoàn chỉnh**. Vì vậy, việc xử lý thành công còn cần xác minh đọc đủ body, parse JSON hợp lệ, đúng schema và, khi cần, kiểm tra checksum hoặc cơ chế toàn vẹn dữ liệu của ứng dụng.

Với streaming, server có thể gửi nhiều phần dữ liệu rồi gặp lỗi. Sau khi headers đã phát, lỗi cần được báo theo giao thức stream, kết thúc luồng hoặc metadata hỗ trợ, chứ không thể bảo đảm đổi lại status ban đầu.

## 7. Deadline hết: không mặc định thao tác nghiệp vụ thất bại

Đây là trường hợp dễ gây lỗi nhất ở API tích hợp có thao tác ghi.

Giả sử ứng dụng gọi tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-order-pos-0091

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

Có thể xảy ra chuỗi sự kiện:

~~~mermaid
sequenceDiagram
    participant C as POS client
    participant O as Orders API
    participant D as Database
    C->>O: POST /orders + Idempotency-Key
    O->>D: Lưu đơn ord_517
    D-->>O: Commit thành công
    Note over O: Chuẩn bị trả 201 Created
    Note over C: Deadline hết, client ngừng chờ
    O--xC: Phản hồi 201 không tới client
    C->>O: Retry cùng key, cùng payload hoặc tra cứu trạng thái
    O-->>C: Kết quả đã lưu / URI ord_517
~~~

**Timeout chỉ cho biết client không nhận được kết quả kịp thời**, không chứng minh thao tác chưa được thực hiện. Nếu client gửi lại `POST` tùy ý và server luôn tạo mới, hệ thống có thể tạo hai đơn cho một ý định mua hàng.

Thiết kế hợp đồng nên hỗ trợ ít nhất một cách khôi phục đáng tin:

1. **Idempotency key:** cùng một khóa trong phạm vi và thời hạn đã công bố, cùng payload hợp lệ sẽ được nhận diện là cùng một ý định tạo; server trả lại kết quả tương ứng thay vì tạo trùng.
2. **Client-generated request ID/business reference:** client có thể tra cứu yêu cầu đã được ghi nhận bằng mã duy nhất, theo quy tắc kiểm tra trùng rõ ràng.
3. **Tài nguyên tác vụ bất đồng bộ:** server trả ID trước khi xử lý lâu; client có thể đọc trạng thái `queued`, `running`, `completed` hoặc `failed`.
4. **Đối soát trạng thái:** API có endpoint đọc để xác minh kết quả sau khi timeout/đứt mạng.

Header `Idempotency-Key` trong ví dụ là **quy ước của API minh họa**. Hợp đồng phải xác định việc lưu khóa, thời gian tồn tại, phạm vi, xử lý cùng khóa khác payload và cách trả kết quả khi lần đầu đã thành công. Không thể mặc định mọi server HTTP hỗ trợ cơ chế này.

### Retry chỉ an toàn khi được thiết kế cùng ngữ nghĩa thao tác

`GET` thường idempotent theo ngữ nghĩa HTTP; `PUT` và `DELETE` cũng có tính idempotent về hiệu ứng yêu cầu. `POST` mặc định không idempotent. Tuy nhiên, **idempotent không có nghĩa retry luôn an toàn trong mọi điều kiện nghiệp vụ hoặc hạ tầng**: phải xét xác thực, xung đột trạng thái, giới hạn tốc độ và deadline còn lại.

Không retry vô hạn khi nhận `400`, `401`, `403` hoặc lỗi dữ liệu sai. Với `429`, `503`, timeout mạng và một số lỗi `5xx`, retry có thể phù hợp nếu có giới hạn, jitter và điều kiện an toàn. Cần tôn trọng `Retry-After` nếu hợp đồng dùng và còn ngân sách thời gian phù hợp.

Ví dụ logic tổng quát:

~~~text
deadline = monotonic_now() + 3 seconds
attempt = 0

while monotonic_now() < deadline:
    remaining = deadline - monotonic_now()
    if remaining < minimum_useful_attempt_budget:
        break

    result = call_api_with_deadline(deadline)

    if result.success:
        return result
    if not retryable(result) or not safe_to_retry(operation):
        return result

    attempt += 1
    if attempt >= max_attempts:
        break

    delay = backoff_with_jitter(attempt)
    if delay + minimum_useful_attempt_budget >= deadline - monotonic_now():
        break
    wait(delay)

return "Outcome unknown or unavailable; reconcile using request ID"
~~~

Đây là **mã giả**, không phải quy tắc cứng cho số lần thử hoặc khoảng backoff. Khi nhiều hệ thống có retry ở mọi tầng (client → gateway → service → dependency), tổng số lần gọi có thể tăng theo cấp số nhân. Nên phân định tầng nào chịu trách nhiệm retry và áp dụng hạn mức tránh “bão retry” lúc hệ thống đang quá tải.

## 8. Thời gian chờ của thao tác dài và giao tiếp streaming

Không phải mọi request được thiết kế để có response ngắn. Đặc biệt với báo cáo, tìm kiếm phức tạp, upload lớn, long polling và stream sự kiện, hợp đồng cần chọn cách quản lý thời gian riêng.

### Job bất đồng bộ: tách thời gian trả lời khỏi thời gian hoàn tất

Thay vì buộc client chờ 2 phút để có báo cáo:

~~~http
POST /v1/export-jobs HTTP/1.1
Content-Type: application/json

{ "reportType": "monthly-orders", "period": "2026-11" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json

{
  "id": "job_901",
  "status": "queued"
}
~~~

Client nhận `jobId` sớm; việc xử lý tiếp diễn độc lập với deadline ngắn của request tạo job. Khi cần kiểm tra:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "completed",
  "resultUrl": "/v1/export-jobs/job_901/result"
}
~~~

Khi server trả `202`, nó chỉ **chấp nhận xử lý**, chưa khẳng định job đã hoàn thành. Cần tài liệu hóa vòng đời job, thời hạn lưu kết quả, cách polling/webhook, mã lỗi và quy tắc hủy. Hạn chót của request tạo job không đồng nghĩa hạn chót hoàn thành job.

### Long polling và streaming

**Long polling** cho phép server giữ một HTTP request chờ đến khi có dữ liệu mới hoặc đến một timeout được định nghĩa. Client phải có thời gian chờ đủ cho một lần long poll bình thường, nhưng cũng cần deadline/hủy tổng ở cấp nghiệp vụ khi thích hợp. Một lần long poll trả “chưa có dữ liệu” có thể là **kết quả hợp lệ**, không nên mặc định là lỗi server.

**SSE, WebSocket hoặc gRPC streaming** có thể duy trì kết nối lâu hơn nhiều request thông thường. Nếu đặt **overall timeout 3 giây** cho một SSE stream cần chạy hàng giờ, luồng sẽ luôn bị ngắt sau 3 giây. Thay vì áp dụng một deadline ngắn cho **toàn thời gian tồn tại stream**, cần định nghĩa riêng:

- Giới hạn **thiết lập kết nối** và handshake.
- Giới hạn **thời gian không có dữ liệu/heartbeat** theo giao thức.
- Chính sách **đóng kết nối và reconnect** sau lỗi.
- Cursor/sequence để **resume** hoặc tải snapshot khi không thể phát lại.
- Giới hạn tổng **phiên làm việc hoặc tác vụ nghiệp vụ** nếu có, tách khỏi chu kỳ kết nối mạng.

Khi upload/download lớn, phải kiểm soát kích thước body, tốc độ tối thiểu hợp lý, timeout chờ hoạt động và deadline theo tính chất tải; không áp dụng máy móc timeout của API JSON nhỏ cho tệp lớn.

## 9. Pool, tái sử dụng kết nối và hiệu năng toàn hệ thống

Trong API có tải cao, mở kết nối TCP/TLS mới cho mọi request vừa tốn độ trễ vừa tăng chi phí CPU. HTTP client thường dùng **connection pooling** và keep-alive để tái sử dụng kết nối.

Tuy nhiên, pool có giới hạn đồng thời cũng có thể trở thành nơi chờ:

~~~text
Có 20 kết nối/slot đang bận
50 request mới cùng đến
→ một số request chờ pool trước khi bắt đầu gửi
→ deadline toàn lời gọi vẫn tiếp tục trôi
~~~

Cần đo riêng thời gian chờ pool, thời gian thiết lập kết nối, độ trễ TTFB và thời gian đọc body. Tăng vô hạn số kết nối không tự giải quyết quá tải: nó có thể chuyển áp lực sang API upstream, database hoặc gateway.

Một số nguyên tắc thực hành:

- **Tái sử dụng HTTP client/transport** khi phù hợp vòng đời ứng dụng; đóng response body đúng cách để trả tài nguyên về pool.
- **Giới hạn concurrency và hàng đợi** để không tích lũy vô hạn request đang chờ.
- Cân nhắc **HTTP/2 multiplexing** và giới hạn số stream đồng thời; không giả định mỗi request tương ứng một kết nối TCP.
- **Làm ấm kết nối** hoặc giảm số kết nối mới ở luồng có yêu cầu độ trễ gắt, nhưng vẫn bảo đảm xử lý DNS và thay đổi endpoint an toàn.
- Đặt thời gian chờ phù hợp **theo dependency**; một endpoint kho nhanh và một endpoint xuất báo cáo lớn không nhất thiết dùng cùng deadline.
- Theo dõi **retry amplification**: tăng số lần gửi có thể làm tail latency tệ hơn khi service quá tải.

Timeout nên đi kèm **admission control, circuit breaker, backpressure, queue limit** hoặc biện pháp bảo vệ tương ứng khi hệ thống đủ phức tạp. Timeout chỉ chấm dứt việc chờ; nếu mọi request sau timeout vẫn tiếp tục thực thi và được retry, tải hệ thống có thể tăng thay vì giảm.

## 10. Quan sát và chẩn đoán timeout từ dữ liệu thực tế

Khi một tích hợp than phiền “API chậm”, cần dữ liệu phân tách được pha nào chậm và lời gọi đã tới đâu. Hợp đồng có thể cung cấp `X-Request-Id` hoặc `traceparent` theo quy ước truy vết để hai bên đối chiếu thời gian và lỗi; không đưa token hoặc thông tin nhạy cảm vào log.

Những chỉ số nên đo:

| Chỉ số | Câu hỏi giúp trả lời |
| --- | --- |
| End-to-end latency (p50, p95, p99) | Client thực sự chờ bao lâu và tail latency cao tới đâu? |
| Pool acquisition wait | Request bị nghẽn trước khi có kết nối hay không? |
| DNS, TCP connect và TLS handshake | Thời gian thiết lập kết nối tăng ở đâu? |
| Time to response headers | Server/gateway/dependency có xử lý chậm không? |
| Response body duration và bytes | Phản hồi lớn hoặc đường truyền chậm có là nguyên nhân? |
| Timeout count theo pha | Connect, response-header, body read hay deadline hết trước? |
| Remaining deadline khi gọi dependency | Có gửi công việc xuống tầng dưới dù gần hết ngân sách? |
| Retry attempts, backoff và idempotency hits | Có bão retry hay yêu cầu ghi trùng? |
| Server in-flight, queue depth, saturation | Backend đang nghẽn hàng đợi, CPU hay DB? |
| Proxy 504/502/503, client cancellations | Điểm nào chủ động chấm dứt giao tiếp? |

### Bảng xử lý sự cố

| Triệu chứng | Hướng kiểm tra đầu tiên |
| --- | --- |
| Chậm đột ngột chỉ ở request mở kết nối mới | DNS, TCP/TLS, proxy, network path, endpoint resolution |
| Request đã có kết nối nhưng TTFB cao | Gateway queue, xác thực, handler, DB, phụ thuộc |
| Headers đến nhanh nhưng parse body mất lâu | Kích thước body, chunked transfer, băng thông, nén, đọc stream |
| Chỉ tải cao mới timeout | Pool wait, giới hạn concurrency, hàng đợi, retry amplification |
| Client timeout nhưng server ghi thành công | Deadline mismatch, cancellation và cơ chế đối soát/idempotency |
| Gateway trả nhiều `504` trong khi backend ghi nhận thành công | Upstream timeout ngắn hơn thời gian backend hoàn tất và trả response |
| SSE/long polling thường bị ngắt sau một khoảng cố định | Idle timeout của proxy/load balancer, heartbeat và stream deadline |

### Log cần nêu rõ “ai hết hạn trước”

Một bản ghi sự cố hữu ích có thể có:

~~~json
{
  "requestId": "req_8e4",
  "operation": "POST /v1/orders",
  "attempt": 1,
  "elapsedMs": 3002,
  "deadlineMs": 3000,
  "phase": "waiting_response",
  "errorCode": "CLIENT_DEADLINE_EXCEEDED",
  "upstreamStatus": null,
  "idempotencyKeyPresent": true
}
~~~

Ví dụ này minh họa dữ liệu chẩn đoán; các trường là **quy ước ứng dụng**, không phải chuẩn HTTP. `upstreamStatus: null` cho biết client **không nhận được status HTTP**, không được suy diễn rằng server đã trả `500` hoặc không ghi đơn. Không nên log toàn bộ idempotency key nếu key có thể chứa thông tin nhạy cảm; có thể chỉ lưu cờ có mặt hoặc giá trị đã băm theo chính sách.

## 11. Tình huống áp dụng: tạo đơn hàng trong giới hạn 3 giây

Một ứng dụng bán hàng cần đưa phản hồi cho người dùng trong **3 giây**. Order API gọi kho và thanh toán; mạng có thể chậm. Thiết kế theo thứ tự sau:

1. **Xác định hợp đồng đầu ra:** nếu hoàn thành trong hạn chót, trả `201 Created` cùng URI đơn. Nếu chưa xác định được kết quả, trả thông báo trạng thái **chưa chắc chắn** ở phía client và dùng quy trình đối soát.
2. **Chọn ID thao tác có thể đối soát:** client tạo idempotency key hoặc client request ID theo hợp đồng; server ghi nhận bền vững trước những hiệu ứng nghiệp vụ cần chống trùng.
3. **Đặt overall deadline 3 giây:** tính từ khi bắt đầu thao tác phía client; mọi lần thử và xử lý body phải nằm trong thời gian này.
4. **Đặt giới hạn pha phụ thuộc:** ví dụ thời gian kết nối, lấy connection pool, phản hồi của kho và xử lý của gateway. Phân bổ theo phần còn lại; chừa thời gian để trả về.
5. **Truyền cancellation khi có thể:** server hạn chế làm công việc vô ích sau khi client bỏ chờ, nhưng không mặc định rollback một giao dịch đã commit.
6. **Thiết kế retry có điều kiện:** chỉ retry lỗi tạm thời khi còn ngân sách, an toàn về idempotency và không vượt giới hạn tải.
7. **Kiểm tra sau timeout:** nếu client không nhận được kết quả, tra cứu bằng ID yêu cầu hoặc retry **cùng idempotency key, cùng payload** theo chính sách. Không cấp một khóa mới chỉ để “thử lại”.
8. **Đo và kiểm tra thực tế:** chạy thử mất mạng sau commit, gateway timeout ngắn hơn handler, DNS chậm, response body bị cắt, retry trùng và traffic đột biến.

Nếu backend thực tế thường mất lâu hơn giới hạn 3 giây, cần xem lại **mô hình tương tác**. Có thể chuyển sang tài nguyên **order creation job** hoặc trạng thái `pending` với cơ chế polling/webhook thay vì ép mọi xử lý hoàn tất đồng bộ. Không nên chỉ tăng timeout mà bỏ qua trải nghiệm người dùng và nguy cơ tạo trùng.

### Một bảng quyết định thiết kế nhỏ

| Phát hiện | Quyết định thường hợp lý |
| --- | --- |
| Ứng dụng gọi nhiều request nội bộ qua cùng SDK | Dùng context/deadline chung, theo dõi remaining budget |
| Request ghi có hiệu ứng nghiệp vụ và có thể timeout sau commit | Có idempotency key và endpoint đối soát |
| Thư viện chỉ có connect/read timeout | Không tuyên bố đã có overall deadline nếu chưa triển khai cơ chế riêng |
| Gateway timeout ngắn hơn handler nhiều lần | Căn chỉnh budget và propagation, giảm công việc vô ích |
| Response streaming lâu dài | Tách handshake, idle/heartbeat và thời hạn nghiệp vụ |
| p99 tăng do chờ connection pool | Đo pool wait và giới hạn concurrency trước khi tăng timeout |

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Connect timeout 1 s, read timeout 2 s nên tổng tối đa 3 s” | Các pha và semantics của read timeout không cộng thành deadline chung | Dùng overall deadline riêng |
| “Đã nhận `200 OK` thì request hoàn tất” | Body có thể chưa đọc hết, kết nối có thể bị ngắt giữa chừng | Chỉ hoàn tất sau khi nhận và kiểm tra dữ liệu cần thiết |
| “Client timeout nghĩa là server không tạo đơn” | Server có thể commit rồi mất phản hồi | Tra cứu kết quả hoặc retry an toàn với key |
| “Retry lần nào cũng cho đủ 3 s” | Tổng nhiều lần vượt thời gian người dùng chấp nhận | Cùng một deadline xuyên suốt các attempt |
| “Đặt timeout rất lớn sẽ hết lỗi” | Che giấu nghẽn, giữ tài nguyên lâu và tăng tail latency | Đo pha chậm, giới hạn tải và cải tiến kiến trúc |
| “IdleConnTimeout kiểm soát request chậm” | Chỉ liên quan kết nối nhàn rỗi theo client/proxy cụ thể | Dùng response/handler/overall deadline phù hợp |
| “Hủy context sẽ rollback mọi việc” | Hủy là tín hiệu; nhiều thao tác không thể đảo ngược | Thiết kế trạng thái, idempotency và đối soát |
| “`504` chắc chắn do backend chưa xử lý” | Upstream có thể đã hoàn tất nhưng gateway không nhận kịp | Xác minh qua log/traces và nguồn trạng thái |
| “SSE cứ để deadline 3 s như JSON API” | Luồng dự kiến chạy lâu sẽ bị cắt liên tục | Tách setup timeout, heartbeat/idle, reconnect |
| “Mọi tầng đều retry cho chắc” | Có thể nhân số request và làm trầm trọng quá tải | Chọn tầng retry có trách nhiệm, áp dụng retry budget |

## 13. Checklist trước khi công bố hợp đồng timeout/deadline

- [ ] Đã xác định từ lúc nào bắt đầu đo **toàn lời gọi** và lúc nào coi là hoàn tất.
- [ ] Đã phân biệt timeout của pool, DNS/connect/TLS, gửi request, response headers, body và idle connection.
- [ ] Có overall deadline phù hợp mục tiêu trải nghiệm, bao gồm xử lý body và retry theo phạm vi công bố.
- [ ] Các service/gateway/dependency được đặt thời gian chờ và cách truyền remaining budget nhất quán.
- [ ] Có chính sách cancellation và mô tả giới hạn của việc hủy tác vụ đã có hiệu ứng.
- [ ] Thao tác ghi có cơ chế idempotency hoặc đối soát khi kết quả không chắc chắn.
- [ ] Retry có điều kiện an toàn, backoff có jitter, giới hạn attempts và tôn trọng `Retry-After` nếu được dùng.
- [ ] API phân biệt lỗi HTTP có response và timeout/cancel/reset ở phía transport không có response.
- [ ] Các tác vụ dài/streaming có mô hình tương tác, timeout và điều kiện kết thúc riêng.
- [ ] Có log/metric/trace cho pha chậm, deadline exhausted, retry và áp lực connection pool.

## 14. Tự luyện

**Tình huống 1:** Một client cấu hình connect timeout 400 ms và read timeout 2 s. Response trả mỗi 1,8 s một đoạn JSON nhỏ, tổng 10 đoạn. Client có chắc dừng sau 2,4 s không?

**Gợi ý:** Không. Tùy ngữ nghĩa thư viện, read timeout có thể được làm mới mỗi lần dữ liệu đến. Muốn giới hạn tổng thời gian cần overall deadline phù hợp.

**Tình huống 2:** API trả `504 Gateway Timeout` lúc 4 giây nhưng log backend cho biết đơn được commit ở giây thứ 4,2. Client nên tự gọi lại `POST` với khóa mới không?

**Gợi ý:** Không. Cần tra cứu kết quả bằng ID yêu cầu hoặc retry an toàn bằng **cùng idempotency key, cùng payload** theo hợp đồng. `504` không chứng minh đơn chưa được tạo.

**Tình huống 3:** Một ứng dụng cần có phản hồi trong 2 giây. Client thử gọi lần đầu 1,4 giây, sau đó backoff 300 ms. Có nên retry với timeout 2 giây mới?

**Gợi ý:** Không. Chỉ còn khoảng 300 ms của ngân sách ban đầu, chưa tính các phần xử lý khác. Cần kiểm tra còn đủ ngân sách hữu ích trước retry hoặc trả trạng thái chưa chắc chắn/đối soát sau đó.

**Tình huống 4:** Hệ thống dùng SSE để gửi cập nhật liên tục 30 phút. Mỗi luồng đều bị ngắt chính xác sau 60 giây. Kiểm tra gì trước?

**Gợi ý:** Kiểm tra deadline/idle timeout của client, gateway và load balancer, heartbeat, buffering và chính sách reconnect. Không chỉ tăng connect timeout vì kết nối đã được thiết lập thành công.

**Tình huống 5:** Một đối tác thấy `200 OK` nhưng JSON parser báo body bị cắt. Có tính là gọi API thành công không?

**Gợi ý:** Chưa. Status đã nhận không bảo đảm toàn bộ biểu diễn hợp lệ. Cần phân loại lỗi đọc/parse, đánh giá khả năng retry, giới hạn body và đối soát nếu thao tác có hiệu ứng ghi.

## Ghi nhớ

**Connection timeout** bảo vệ pha thiết lập kết nối; **response/read timeout** bảo vệ các pha nhận dữ liệu theo ngữ nghĩa thư viện; **overall deadline** giới hạn toàn bộ thời gian một bên còn chấp nhận lời gọi, bao gồm các lần thử lại và công việc còn lại. Khi deadline hết, phải phân biệt **“không nhận được kết quả kịp thời”** với **“nghiệp vụ chắc chắn chưa xảy ra”**. Bằng cách truyền ngân sách thời gian, quản lý cancellation, thiết kế idempotency/đối soát và đo từng pha, API trở thành hợp đồng tích hợp có thể dự đoán và vận hành đáng tin cậy.
