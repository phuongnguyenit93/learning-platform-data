# Thiết lập tính nhất quán phiên bản bằng cookie, header hoặc định danh phù hợp

Trong quá trình Rolling Update, Blue-Green hoặc Canary, một người dùng có thể gửi nhiều request trong cùng một hành trình. Nếu bộ định tuyến chọn phiên bản độc lập cho từng request, người dùng có thể vào `v1` ở bước đầu rồi sang `v2` ở bước tiếp theo. Điều này gây lỗi khi hai phiên bản lưu session khác nhau, xử lý một quy trình theo trạng thái khác nhau hoặc chưa tương thích hoàn toàn.

Để giữ hành trình nhất quán, hệ thống có thể gắn một định danh ổn định với người dùng hoặc phiên làm việc, sau đó dùng cookie, header tin cậy hoặc khóa định danh để chọn cùng một nhóm phiên bản qua nhiều request. Bài học này thuộc chương **Điều phối lưu lượng** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, tập trung vào cách chọn khóa affinity, bảo vệ dữ liệu định tuyến, cấu hình cookie/header và kiểm soát các giới hạn của session stickiness trên Kubernetes hoặc cloud.

## 1. Tính nhất quán phiên bản là gì?

Giả sử một người dùng bắt đầu tạo đơn hàng trên `checkout-api:v1`. Request đầu tiên tạo một trạng thái tạm, request tiếp theo xác nhận địa chỉ và request cuối cùng thanh toán. Nếu request thứ hai được định tuyến tới `v2` nhưng `v2` chưa hiểu session hoặc trạng thái do `v1` tạo, hành trình có thể thất bại.

**Version affinity** (gắn người dùng/phiên với phiên bản) là quy tắc để những request có cùng khóa định danh được đưa tới cùng một phiên bản hoặc cùng một cohort trong một khoảng thời gian xác định. Khóa có thể là cookie, header được tin cậy, user ID, tenant ID hoặc một định danh phiên đã được xác thực.

```text
Người dùng / Client
       |
       | Cookie / identity / trusted header
       v
Gateway / Router
       |
       +---- cohort=stable ----> Service stable ----> Pods v1
       |
       +---- cohort=canary ----> Service canary ----> Pods v2
```

Ví dụ, gateway gán một browser session vào cohort `canary-v2`. Các request tiếp theo có cùng cookie định tuyến vẫn vào cohort đó, kể cả khi tỷ lệ traffic tổng thay đổi từ 5% lên 10%. Khi cần dừng Canary, gateway có thể chuyển cohort này về stable theo chính sách đã thiết kế.

Affinity giúp giữ tuyến nhất quán. Nó không tự đồng bộ session, database, cache hoặc message giữa các phiên bản; cũng không bảo đảm một người dùng luôn tới cùng một Pod cụ thể. Cần phân biệt rõ **gắn vào phiên bản** với **gắn vào instance**.

## 2. Phân biệt version affinity, session affinity và load balancing

Các khái niệm liên quan nhưng giải quyết những vấn đề khác nhau:

| Khái niệm | Khóa thường dùng | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| Load balancing | Thuật toán round-robin, least connections, hash hoặc weight | Phân phối tải giữa các backend | Chia request tới nhiều Pod healthy |
| Session affinity / sticky session | Cookie của load balancer, source IP hoặc session key | Giữ client gắn với một backend/instance | Browser tiếp tục tới cùng một target |
| Version affinity | Cookie cohort, user/tenant ID hoặc release key | Giữ hành trình gắn với một phiên bản/nhóm phiên bản | Người dùng Canary tiếp tục vào `v2` |
| Session store | Session ID và kho lưu trữ dùng chung | Lưu trạng thái phiên để nhiều instance có thể đọc | Redis hoặc database lưu giỏ hàng |

Sticky session ở load balancer thường chọn cùng một target instance. Nếu target instance bị loại khỏi pool hoặc không healthy, load balancer có thể chọn target khác. Điều đó không đồng nghĩa người dùng sẽ luôn ở cùng release. Ngược lại, version affinity có thể chọn cohort `v2`, sau đó load balancer vẫn cân bằng request giữa nhiều Pod `v2`.

Một thiết kế tốt thường dùng version affinity để chọn nhóm phiên bản, sau đó dùng load balancing thông thường bên trong nhóm. Session state nên được lưu ở nơi dùng chung hoặc có cơ chế tương thích giữa các phiên bản, để một Pod hỏng không làm mất toàn bộ hành trình.

## 3. Chọn khóa định danh phù hợp

Khóa affinity cần ổn định trong thời gian hành trình, có phạm vi phù hợp và không dễ bị giả mạo. Không có một loại khóa phù hợp cho mọi client.

| Khóa | Phù hợp khi | Ưu điểm | Rủi ro / giới hạn |
| --- | --- | --- | --- |
| Cookie phiên/cohort | Browser hoặc web app | Tồn tại qua nhiều request; có thể giới hạn theo domain/path | Bị xóa, hết hạn, không tự dùng chung giữa domain khác; cần bảo vệ cookie |
| User ID đã xác thực | Người dùng đã đăng nhập | Ổn định qua thiết bị nếu identity dùng chung | Cần tránh lộ ID; một user có thể có nhiều phiên hoặc tenant |
| Tenant/organization ID | SaaS có dữ liệu và chính sách theo tenant | Giữ toàn bộ người trong tenant ở cùng cohort nếu cần | Một tenant lớn có thể tạo tải không cân bằng; cần kiểm tra tác động nhiều người dùng |
| Header nội bộ tin cậy | API gateway hoặc service-to-service | Dễ truyền cohort qua nhiều service | Client có thể giả mạo nếu gateway không xóa và ghi đè header đầu vào |
| Token claim đã ký | API dùng JWT/OIDC hoặc token tương tự | Có thể mang cohort trong claim được xác thực | Thay đổi cohort có thể cần cấp token mới; không đưa dữ liệu nhạy cảm vào claim |
| Hash định danh ổn định | Cần phân nhóm có tính lặp lại | Cùng khóa thường vào cùng cohort mà không cần lưu mapping từng user | Thay đổi salt/thuật toán có thể làm người dùng đổi nhóm |
| Source IP | Một số client không có identity khác | Dễ lấy ở tầng mạng | NAT, proxy, mạng di động và IP thay đổi làm khóa không ổn định; có thể gom nhiều người dùng |

Không nên dùng request ID, timestamp hoặc số ngẫu nhiên mới cho mỗi request làm khóa affinity; chúng khiến mỗi request có thể rơi vào nhóm khác. Địa chỉ IP cũng không nên là lựa chọn mặc định cho người dùng cuối vì nhiều người có thể chia sẻ một IP qua NAT và một người dùng có thể đổi IP khi chuyển mạng.

### Chọn theo loại ứng dụng

- **Browser chưa đăng nhập:** dùng cookie cohort ngẫu nhiên, có thời hạn phù hợp và được gateway hoặc ứng dụng tin cậy phát hành.
- **Browser đã đăng nhập:** có thể dùng user ID hoặc session ID đã xác thực; cookie có thể chứa một mã cohort thay vì thông tin tài khoản.
- **API client:** dùng tenant ID hoặc claim trong access token nếu quy tắc phân nhóm gắn với tài khoản/tenant.
- **Service-to-service:** truyền release cohort qua header nội bộ do gateway hoặc service có thẩm quyền thiết lập.
- **Ứng dụng đa tenant:** chọn tenant affinity khi cần tránh một tenant bị chuyển qua nhiều phiên bản trong cùng quy trình; đánh giá riêng tenant lớn và tenant có yêu cầu cách ly.

Khóa nên được chọn theo đơn vị cần giữ nhất quán: một browser session, một người dùng, một tenant hay một quy trình nghiệp vụ. Gắn cả tenant vào cùng phiên bản có thể hữu ích cho dữ liệu dùng chung, nhưng có thể làm một tenant lớn chiếm tỷ lệ Canary vượt dự kiến.

## 4. Định tuyến bằng cookie

Cookie phù hợp với browser vì client tự gửi lại cookie trong các request tiếp theo tới domain/path phù hợp. Cookie affinity có thể do load balancer, gateway hoặc ứng dụng phát hành.

Một cookie chỉ nên chứa mã cohort hoặc token ngắn, ví dụ `release_cohort=canary-v2`. Tránh nhúng email, tên, user ID dạng rõ, quyền truy cập hoặc dữ liệu nghiệp vụ vào cookie định tuyến. Nếu giá trị cookie ảnh hưởng đến quyết định bảo mật hoặc phân quyền, cần xác thực tính toàn vẹn bằng chữ ký hoặc token có xác thực.

Các thuộc tính bảo vệ thường cần xem xét:

- `Secure`: chỉ gửi cookie qua HTTPS.
- `HttpOnly`: ngăn JavaScript phía client đọc cookie nếu không cần truy cập từ script.
- `SameSite`: kiểm soát cookie được gửi trong các ngữ cảnh cross-site; chọn `Lax`, `Strict` hoặc `None` theo luồng đăng nhập và tích hợp thực tế. `SameSite=None` cần `Secure` trên các trình duyệt hiện đại.
- `Path` và `Domain`: giới hạn nơi cookie được gửi; tránh mở rộng phạm vi không cần thiết.
- `Max-Age` hoặc `Expires`: xác định thời hạn gắn cohort; không để cookie tồn tại lâu hơn chính sách phát hành.

Ví dụ response đặt cookie cohort:

```http
Set-Cookie: release_cohort=canary-v2; Path=/; Max-Age=86400; Secure; HttpOnly; SameSite=Lax
```

Đây là ví dụ cho một browser app chạy HTTPS và không cần gửi cookie trong ngữ cảnh cross-site. Thời hạn 24 giờ chỉ minh họa; chọn thời hạn theo vòng đời session và rollback window. Nếu người dùng cần duy trì hành trình dài hơn, phải thiết kế gia hạn và thu hồi cookie có kiểm soát.

### Gán cohort ở request đầu tiên

Khi request đầu tiên chưa có cookie, gateway hoặc ứng dụng cần quyết định nhóm mặc định. Có thể chọn stable, chọn cohort bằng hash của định danh sẵn có hoặc cấp mã ngẫu nhiên rồi lưu mapping. Sau đó phản hồi `Set-Cookie` để request tiếp theo dùng lại quyết định.

Nếu gateway phải quyết định backend trước khi request tới ứng dụng, việc cấp cookie trong response đầu tiên có thể khiến request đầu tiên đi vào stable còn các request sau đi vào Canary. Nếu điều đó không phù hợp, hãy dùng cơ chế gán cohort ngay tại gateway, identity service hoặc edge worker trước bước chọn upstream.

### Ví dụ NGINX định tuyến theo cookie

Đoạn cấu hình minh họa dưới đây dùng cookie `release_cohort` để chọn upstream. `map` và các khối `upstream` được đặt trong ngữ cảnh `http` của NGINX:

```nginx
map $cookie_release_cohort $checkout_backend {
    default   checkout_stable;
    canary-v2 checkout_canary;
}

upstream checkout_stable {
    server checkout-stable.internal:8080;
}

upstream checkout_canary {
    server checkout-canary.internal:8080;
}

server {
    listen 443 ssl;
    server_name checkout.example.com;

    location / {
        proxy_pass http://$checkout_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Release-Cohort $cookie_release_cohort;
    }
}
```

Trong ví dụ này, cookie không có hoặc có giá trị không nhận diện sẽ vào stable. Chỉ giá trị `canary-v2` mới chọn upstream Canary. Cấu hình thật cần có TLS, timeout, logging, health monitoring và chính sách phát hành cookie phù hợp. Kiểm tra cấu hình bằng `nginx -t` trước khi reload và xác minh request thực tới đúng upstream.

Không tin cookie do client tự sửa nếu giá trị đó cho phép truy cập tính năng chưa được phép. Nếu cohort chỉ phục vụ mục tiêu định tuyến, vẫn cần giới hạn cohort được cấp bởi hệ thống và có cơ chế kiểm tra chữ ký hoặc mapping phía server khi cần.

## 5. Định tuyến bằng header

Header hữu ích cho API và service-to-service vì có thể truyền thông tin cohort qua nhiều lớp. Ví dụ, gateway xác định user thuộc Canary rồi thêm header nội bộ `X-Release-Cohort: canary-v2` trước khi chuyển request tới backend.

Điểm quan trọng là header dùng cho affinity phải được tạo bởi thành phần đáng tin cậy. Nếu client có thể tự gửi `X-Release-Cohort: canary-v2` và gateway giữ nguyên, người dùng có thể tự đưa request vào Canary hoặc ép hệ thống chọn một backend không được phép.

Quy trình ở edge nên là:

1. Xóa header định tuyến do client gửi từ Internet, ví dụ `X-Release-Cohort`.
2. Xác thực người dùng/tenant hoặc đọc cookie đã được kiểm chứng.
3. Áp dụng chính sách cohort ở gateway hoặc identity layer.
4. Ghi đè header bằng giá trị nội bộ đã được cho phép.
5. Chỉ cho phép backend nhận header từ gateway/service đáng tin cậy qua network policy hoặc mTLS.
6. Ghi log cohort/release nhưng không ghi token, cookie hoặc thông tin xác thực thô.

Ví dụ Gateway API `HTTPRoute` định tuyến một header đã được gateway tin cậy gắn vào request:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - headers:
            - type: Exact
              name: x-release-cohort
              value: canary-v2
      backendRefs:
        - name: checkout-canary
          port: 80
    - backendRefs:
        - name: checkout-stable
          port: 80
```

Ví dụ giả định Gateway API controller hỗ trợ `HTTPRoute` header match và hai Service đã tồn tại. Rule đầu chọn Canary khi header chính xác là `canary-v2`; rule tiếp theo là tuyến mặc định tới stable. Phải cấu hình gateway để xóa/ghi đè header đầu vào trước khi đánh giá route. Nếu controller có thứ tự ưu tiên hoặc tính năng bổ sung riêng, kiểm tra tài liệu implementation và trạng thái route.

Không truyền header định tuyến qua mạng công cộng mà không có xác thực. Với nhiều service nội bộ, cần quy định service nào được phép đặt hoặc thay đổi cohort header và cách xử lý khi header thiếu, sai định dạng hoặc không còn hợp lệ.

## 6. Định tuyến bằng user ID, tenant ID hoặc hash ổn định

Nếu người dùng đã đăng nhập, router có thể dùng định danh đã xác thực để gán cohort nhất quán. Một cách phổ biến là hash một khóa ổn định cùng salt/seed và ánh xạ kết quả vào bucket.

Ví dụ logic:

```text
identity = authenticated_user_id
bucket = stable_hash(identity, rollout_seed) modulo 100

if bucket < 5:
    cohort = "canary-v2"
else:
    cohort = "stable"
```

Với cùng `identity` và `rollout_seed`, kết quả sẽ ổn định qua các request. `rollout_seed` cần được quản lý như một phần cấu hình release; thay đổi seed giữa chừng có thể làm người dùng đổi cohort. Nếu cần tăng tỷ lệ từ 5% lên 10% mà giữ nhóm cũ trong Canary, thiết kế bucket cần bảo đảm nhóm mới là phần bổ sung, không xáo trộn toàn bộ mapping.

Không dùng hash không khóa để bảo vệ dữ liệu nhạy cảm. Nếu ID có thể đoán được, hash thường vẫn có thể bị dò ngược bằng cách thử các ID khả dĩ. Dùng HMAC với secret được quản lý an toàn hoặc một cohort mapping ngẫu nhiên phía server nếu cần tránh suy đoán. Không đưa secret vào client.

### Ví dụ phân nhóm tăng dần

Giả sử hash trả về bucket từ 0 tới 99:

| Bucket | Cohort ở tỷ lệ 5% | Cohort khi tăng lên 10% |
| --- | --- | --- |
| 0–4 | Canary | Canary |
| 5–9 | Stable | Canary |
| 10–99 | Stable | Stable |

Cách chia này giữ nguyên cohort cũ khi tăng tỷ lệ. Khi giảm từ 10% về 5%, người dùng ở bucket 5–9 quay về stable; cần xác minh session và dữ liệu của họ tương thích với phiên bản stable.

Với tenant, dùng `tenant_id` có thể giữ tất cả người trong một tổ chức ở cùng release. Tuy nhiên, phân nhóm theo tenant có thể tạo phân phối lệch nếu có một vài tenant chiếm phần lớn lưu lượng. Hãy đo request và tải theo tenant trước khi chọn khóa này.

## 7. Giữ cohort nhất quán qua nhiều service

Trong kiến trúc microservice, một request tới `checkout-api` có thể gọi `pricing-service`, `inventory-service` và `promotion-service`. Nếu mỗi service tự chọn phiên bản dựa trên một thuật toán hoặc cookie khác nhau, một hành trình có thể đi qua tổ hợp phiên bản không được kiểm thử.

Khi cần version affinity xuyên service:

- Xác định một thành phần có thẩm quyền để gán cohort, thường là edge gateway hoặc release router.
- Truyền cohort qua header nội bộ hoặc metadata RPC đã được xác thực.
- Định nghĩa service nào phải tuân theo cohort và service nào có thể dùng stable chung.
- Giữ API/event contract tương thích giữa các phiên bản; affinity không thay thế contract compatibility.
- Gắn `trace_id`, `release_id` và `cohort` vào trace/log để theo dõi toàn bộ request chain.
- Xử lý callback, webhook và message queue vì chúng có thể không mang cookie của browser.

Không nhất thiết mọi microservice đều cần chạy cùng một phiên bản. Có thể chỉ pin những service có thay đổi hành vi hoặc dữ liệu phụ thuộc lẫn nhau; các service không đổi vẫn dùng phiên bản stable chung. Phạm vi pinning quá rộng làm tăng số tổ hợp cần vận hành và có thể gây mất cân bằng tải.

Với event-driven workflow, message cần mang version/schema metadata phù hợp. Consumer phải hiểu được message đang tồn tại trong queue; việc truyền cohort header trong HTTP không tự chuyển được message đã phát trước đó.

## 8. Cookie/header affinity và session state

Một lỗi thiết kế thường gặp là dùng cookie affinity như thể nó là nơi lưu session. Cookie cohort chỉ trả lời “request này nên tới nhóm phiên bản nào”; nó không chứa hoặc đồng bộ giỏ hàng, trạng thái thanh toán hay dữ liệu người dùng.

Nếu session state nằm trong memory của Pod, sticky routing có thể giữ request tới cùng Pod trong điều kiện bình thường, nhưng Pod có thể restart, bị reschedule hoặc bị loại khỏi pool. Người dùng khi đó có thể mất session. Các giải pháp bền vững hơn gồm:

- Lưu session ở kho dùng chung như Redis hoặc database với TTL và kiểm soát truy cập phù hợp.
- Dùng token stateless có chữ ký và thời hạn ngắn khi dữ liệu phù hợp để đưa vào token.
- Bảo đảm cả phiên bản cũ và mới đọc được session format trong cửa sổ rollout/rollback.
- Thiết kế session migration hoặc fallback khi schema session thay đổi.
- Dùng idempotency key cho thao tác ghi để request retry sau reconnect không tạo giao dịch trùng.

Không nhúng dữ liệu nhạy cảm vào cookie chỉ vì cookie được gửi lại tự động. `HttpOnly` ngăn JavaScript đọc cookie nhưng không tự mã hóa cookie; `Secure` bảo vệ đường truyền qua HTTPS nhưng không xác thực nội dung. Dữ liệu cần tính toàn vẹn phải được ký hoặc dùng token có xác thực; dữ liệu cần bí mật phải được mã hóa phù hợp.

## 9. Giới hạn và trường hợp affinity bị mất

Affinity không phải cam kết vĩnh viễn. Các tình huống sau có thể làm request chuyển nhóm:

- Người dùng xóa cookie, dùng cửa sổ riêng tư hoặc đổi trình duyệt/thiết bị.
- Cookie hết hạn, đổi domain/path hoặc bị chặn bởi chính sách trình duyệt.
- User đăng xuất/đăng nhập tài khoản khác hoặc chuyển tenant.
- Header nội bộ bị thiếu do một proxy không truyền tiếp.
- Token hết hạn hoặc được cấp lại với claim cohort mới.
- Backend được đánh dấu unhealthy, bị xóa hoặc không còn đủ capacity.
- Router đổi seed, thuật toán hash hoặc bảng mapping.
- Canary bị dừng và chính sách chủ động chuyển cohort về stable.

Phải định nghĩa hành vi fallback khi khóa không có hoặc không hợp lệ. Thông thường, request chưa có cohort nên được đưa tới stable theo mặc định; không nên chọn Canary chỉ vì không đọc được cookie/header. Nếu một cohort đã bị thu hồi, router cần chuyển sang release đang được hỗ trợ và ghi nhận quyết định đó.

Affinity cũng có thể làm mất cân bằng tải. Nếu một tenant lớn hoặc một nhóm người dùng hoạt động mạnh bị gắn vào một Pod, backend đó có thể quá tải dù tỷ lệ người dùng nhìn chung nhỏ. Dùng affinity ở cấp phiên bản rồi cân bằng giữa nhiều Pod trong phiên bản đó thường giảm rủi ro hơn pin tới một instance cụ thể.

## 10. Thu hồi hoặc thay đổi cohort khi rollback

Khi Canary có lỗi, đội vận hành cần có cách chuyển cohort Canary về stable. Chỉ thay đổi weight chung có thể không đủ nếu cookie hoặc header đang ép người dùng vào Canary.

Một chính sách thu hồi nên xác định:

1. Danh sách cohort/release đang được hỗ trợ và trạng thái của chúng.
2. Cách đánh dấu `canary-v2` không còn hợp lệ.
3. Router xử lý cookie/header cũ bằng cách nào: ghi đè sang stable, xóa cookie hoặc đổi mapping phía server.
4. Thời gian cần để các gateway/proxy nhận chính sách mới.
5. Cách xử lý kết nối dài và request đã vào Canary trước khi thu hồi.
6. Cách kiểm tra session và dữ liệu do Canary đã ghi.

Ví dụ, nếu gateway nhận cookie `release_cohort=canary-v2` nhưng release đó đã bị thu hồi, gateway có thể chọn stable và trả cookie mới:

```http
Set-Cookie: release_cohort=stable; Path=/; Max-Age=86400; Secure; HttpOnly; SameSite=Lax
```

Nếu dùng user/tenant hash, có thể cập nhật rollout policy để cohort Canary trở về 0%. Nếu dùng mapping lưu ở server, cập nhật mapping hoặc trạng thái release. Cần bảo đảm tất cả router dùng cùng một policy version và ghi log thay đổi.

Chuyển người dùng về stable chỉ an toàn khi stable có thể đọc dữ liệu/session hiện tại. Nếu Canary đã ghi schema hoặc trạng thái không tương thích, cần roll forward hoặc migration sửa dữ liệu trước khi ép toàn bộ người dùng về phiên bản cũ.

## 11. Thực hành trên Kubernetes: giữ một cohort vào Canary

**Bối cảnh:** `checkout-api:v1` là stable, `checkout-api:v2` là Canary. Hệ thống có Gateway API controller hỗ trợ header match, hai Service riêng và một edge gateway có thể xác thực user rồi ghi header `X-Release-Cohort`.

### Phần A — Chuẩn bị hai backend

1. Tạo Deployment và Service riêng cho stable và Canary.
2. Gắn label/release ID khác nhau để quan sát metric và log.
3. Xác nhận hai phiên bản có đủ capacity, readiness đạt và dữ liệu tương thích.
4. Kiểm tra trực tiếp từng Service trong môi trường thử nghiệm.

### Phần B — Gán cohort

1. Ở edge gateway, xóa header `X-Release-Cohort` do client gửi.
2. Xác thực user hoặc tenant và áp dụng rollout policy.
3. Ghi header `X-Release-Cohort: canary-v2` cho cohort được chọn; các request còn lại nhận `stable` hoặc không có header.
4. Cấu hình HTTPRoute để header `canary-v2` tới Service Canary và tuyến mặc định tới Service stable.
5. Kiểm tra request của cùng user/tenant qua nhiều lần gọi vẫn nhận cùng cohort.

### Phần C — Kiểm tra giới hạn

1. Gửi request với header giả từ client và xác minh gateway ghi đè header.
2. Xóa cookie hoặc đăng nhập user khác; xác minh hành vi fallback đúng.
3. Thử gọi một service nội bộ và xác minh cohort được truyền qua metadata tin cậy.
4. Tắt một Pod Canary; kiểm tra load balancer chọn Pod khác trong cùng cohort mà không làm đổi phiên bản.
5. Kiểm tra session có thể đọc được sau khi request được chuyển sang Pod khác.

### Phần D — Thu hồi cohort Canary

1. Đánh dấu `canary-v2` không còn được hỗ trợ trong rollout policy.
2. Chuyển cohort đó về stable và ghi cookie/header mới nếu cần.
3. Xác minh request mới không còn tới Canary, kể cả client giữ cookie cũ.
4. Drain request đang mở và đối soát các giao dịch đã được Canary xử lý.

### Phiếu ghi kết quả

| Phép kiểm | Bằng chứng cần lưu |
| --- | --- |
| Khóa affinity | Cookie, user ID, tenant ID, token claim hay header nội bộ; lý do chọn |
| Phạm vi pinning | Session, user, tenant hay toàn bộ workflow |
| Quy tắc gán | Hash/seed, mapping hoặc chính sách gateway và giá trị mặc định |
| Bảo vệ đầu vào | Header/cookie client có bị giả mạo được không; cách xác thực/ghi đè |
| Tính nhất quán | Cùng định danh có vào cùng cohort qua nhiều request/service không |
| Session state | Nơi lưu session, TTL, khả năng đọc giữa các phiên bản/Pod |
| Fallback | Hành vi khi cookie/header thiếu, hết hạn hoặc cohort bị thu hồi |
| Rollback | Thời gian chuyển cohort về stable, kết nối còn lại và đối soát dữ liệu |

## 12. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích version affinity và phân biệt nó với load balancing, sticky session và session store.
2. Chọn được khóa định danh phù hợp với browser, API, user hoặc tenant.
3. Thiết kế cookie có thời hạn và thuộc tính bảo vệ phù hợp; không nhúng dữ liệu nhạy cảm không cần thiết.
4. Định tuyến theo header chỉ sau khi gateway xóa và ghi lại header từ client bằng chính sách tin cậy.
5. Dùng user/tenant ID hoặc hash ổn định để giữ cohort qua nhiều request.
6. Truyền cohort qua service-to-service và kiểm tra các luồng callback/queue liên quan.
7. Giải thích vì sao affinity không thay thế session store hoặc tương thích dữ liệu.
8. Xử lý cookie/header cũ khi Canary bị thu hồi và xác minh request quay về stable.

Cookie, header và định danh chỉ là các cách mang khóa định tuyến. Để hành trình người dùng nhất quán, khóa phải ổn định và đáng tin cậy, router phải áp dụng cùng một chính sách, còn session và dữ liệu nghiệp vụ phải được thiết kế để tồn tại qua thay đổi phiên bản hoặc sự cố backend.
