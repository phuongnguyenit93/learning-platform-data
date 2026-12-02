# Ingress, hostname, TLS và reverse proxy

Ingress đưa lưu lượng HTTP/HTTPS tới Keycloak trong Kubernetes. Để đăng nhập hoạt động đúng và an toàn, tầng này phải phối hợp với hostname công khai, TLS, forwarded header và những đường không được công bố như Admin API hoặc management interface.

Một đối tượng Ingress được tạo thành công chưa chứng minh endpoint đã được bảo vệ đúng. Controller, load balancer bên ngoài, Service, NetworkPolicy và cấu hình Keycloak cùng quyết định request đi đâu và server hiểu địa chỉ công khai như thế nào.

Bài học thuộc chương **Triển khai Kubernetes**, trình bày mô hình truy cập và cách kiểm chứng từ trình duyệt/ứng dụng tới pod. Nội dung áp dụng cho nền tảng danh tính Keycloak phục vụ OIDC/SAML, không phụ thuộc ngôn ngữ hoặc framework của client.

## 1. Các thành phần trên đường request

```mermaid
flowchart LR
    USER[Trình duyệt hoặc ứng dụng] --> DNS[DNS: sso.example.com]
    DNS --> LB[Load balancer theo nền tảng]
    LB --> CTRL[Ingress controller / Reverse proxy]
    CTRL --> SVC[Service ClusterIP]
    SVC --> KC[Keycloak pod]
    KC --> DB[(Database)]
    KC <--> PEER[Thành viên cluster qua đường riêng]
```

Trong một số nền tảng, controller và load balancer tích hợp chặt hoặc không xuất hiện như hai hop riêng. Phải xác định topology thực tế.

| Thành phần | Trách nhiệm |
|---|---|
| DNS | Đưa hostname tới điểm truy cập phù hợp |
| Ingress resource | Khai báo host/path/backend và thông tin TLS theo API |
| Ingress controller | Thực thi routing và những tính năng do controller hỗ trợ |
| Service | Đưa lưu lượng tới endpoint/pod phù hợp |
| Keycloak | Thực thi giao thức danh tính và sinh URL theo cấu hình |
| NetworkPolicy/firewall | Giới hạn nguồn có thể đi tới từng listener |

Ingress API và ingress controller không phải một thứ. Các annotation, cách redirect HTTPS, sticky session và backend TLS thường phụ thuộc controller. Không sao chép cấu hình từ một controller khác rồi giả định có cùng hiệu lực.

## 2. Chọn hostname và issuer trước khi viết Ingress

Giả sử địa chỉ công khai là:

```text
https://sso.example.com
```

Với realm `learning`, issuer dự kiến:

```text
https://sso.example.com/realms/learning
```

Hostname này cần ổn định qua restart, thay pod và scale-out. Nó không nên là tên pod, IP Service hoặc hostname riêng của một node.

Cần xác định rõ:

- HTTPS, port công khai và có path prefix hay không.
- Realm nào được công bố qua đường này.
- Ứng dụng/người dùng nội bộ và bên ngoài truy cập bằng tên nào.
- Đường quản trị có policy riêng ra sao.
- TLS kết thúc ở đâu và backend được bảo vệ thế nào.

Ingress rule không tự thay `iss` trong token. Cấu hình hostname của Keycloak phải phản ánh cùng địa chỉ được ứng dụng/API tin cậy.

## 3. Ba mô hình TLS thường gặp

| Mô hình | Đường TLS | Điều cần đánh giá |
|---|---|---|
| TLS kết thúc tại edge/controller | Client HTTPS tới edge, backend có thể HTTP | Bảo vệ mạng backend, scheme công khai và forwarded header |
| TLS tới edge rồi mã hóa lại tới backend | HTTPS ở cả hai chặng, hai quan hệ TLS | Xác thực chứng thư backend, tên server và trust phù hợp |
| TLS passthrough | TLS đi tới Keycloak qua lớp định tuyến tương ứng | Controller có hỗ trợ không, SNI/routing và giới hạn sửa header HTTP |

Passthrough hoặc backend TLS không được biểu diễn/thực thi giống nhau trên mọi controller. Phải dùng cấu hình của sản phẩm/nền tảng đang được vận hành.

### TLS kết thúc tại edge không làm backend tự an toàn

Nếu backend HTTP đi qua mạng mà nguồn không được tin có thể truy cập, credential hoặc token trên đường có thể chịu rủi ro tương ứng. Cần policy mạng và cân nhắc TLS backend theo yêu cầu.

Ngược lại, backend HTTPS mà bỏ kiểm tra danh tính server cũng chưa hoàn tất xác thực endpoint. Kiểm tra trust và hostname/SNI thay vì chỉ thấy kết nối có mã hóa.

### Passthrough không thể tùy ý sửa HTTP header bên trong

Khi TLS chưa kết thúc tại proxy, proxy thường không thấy nội dung HTTP để ghi đè forwarded header như ở mô hình termination. Không trộn cấu hình của hai mô hình rồi yêu cầu Keycloak tin dữ liệu header không tồn tại hoặc không đúng nguồn.

## 4. Ví dụ cấu hình Keycloak cho TLS termination

Với phiên bản có các tùy chọn tương ứng, ví dụ cho mô hình edge HTTPS và backend HTTP không dùng prefix là:

```text
KC_HOSTNAME=https://sso.example.com
KC_HOSTNAME_STRICT=true
KC_PROXY_HEADERS=xforwarded
KC_HTTP_ENABLED=true
```

Ý nghĩa:

- Khai báo đầy đủ URL công khai.
- Giữ hostname cố định thay vì phụ thuộc tùy ý vào request.
- Chọn đúng họ proxy header mà tầng proxy được kiểm soát tạo ra.
- Cho phép listener HTTP backend theo topology đã chọn.

Đây không phải cấu hình production đầy đủ. Database, secret, cluster/cache, tài nguyên, probes và những tùy chọn khác vẫn cần được chuẩn bị theo phiên bản.

Nếu dùng TLS backend hoặc passthrough, phải chọn cấu hình listener/TLS phù hợp thay vì áp dụng nguyên ví dụ trên.

Không dùng development mode để bỏ qua các lỗi hostname/TLS. Cần sửa ranh giới truy cập thực tế.

## 5. Service và Ingress minh họa cho đường công khai

Ví dụ sau giả định:

- Namespace `iam` đã có workload với label `app: keycloak` và container port tên `http`.
- Keycloak được cấu hình theo mô hình TLS termination nêu trên.
- IngressClass `public-edge` là controller đã được tổ chức chuẩn bị.
- Secret TLS `sso-public-tls` có chứng thư và private key phù hợp, ở đúng namespace.
- Đường công khai này chỉ cần realm `learning` cùng tài nguyên giao diện tương ứng.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: keycloak-public
  namespace: iam
spec:
  type: ClusterIP
  selector:
    app: keycloak
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: keycloak-public
  namespace: iam
spec:
  ingressClassName: public-edge
  tls:
    - hosts:
        - sso.example.com
      secretName: sso-public-tls
  rules:
    - host: sso.example.com
      http:
        paths:
          - path: /realms/learning
            pathType: Prefix
            backend:
              service:
                name: keycloak-public
                port:
                  name: http
          - path: /resources
            pathType: Prefix
            backend:
              service:
                name: keycloak-public
                port:
                  name: http
```

Đây là mẫu routing, không phải gói triển khai hoàn chỉnh. Cần kiểm thử các flow đang dùng, tài nguyên, các path bổ sung thật sự cần thiết và hành vi mặc định của controller.

Mẫu không mở một route `/` chuyển mọi request vào Keycloak. Nhờ đó, nhóm `/admin/...` không được route bởi chính Ingress này. Tuy nhiên, vẫn phải kiểm tra không có Ingress/route khác cùng host hoặc endpoint khác mở lại đường đó.

### Tại sao không đưa mọi endpoint vào cùng một Service công khai?

Service trên chỉ công bố application port theo ý định. Cluster transport và management interface nên có đường phù hợp riêng, không được đưa vào public Ingress vì tiện kiểm tra.

Service `ClusterIP` không phải cơ chế xác thực và không tự giới hạn các pod khác trong cluster. NetworkPolicy và quyền tạo/sửa workload/service vẫn cần được quản lý.

### Đường quản trị cần được thiết kế đầy đủ

Nếu Admin Console cần đăng nhập qua realm quản trị khác, allowlist chỉ có realm `learning` có thể không đủ cho flow đó. Thiết kế private edge/VPN, split DNS hoặc chính sách truy cập được hỗ trợ để thiết bị quản trị đi tới đúng endpoint chuẩn qua đường được phép.

Không xử lý lỗi console bằng cách mở toàn bộ `/admin/` và mọi realm trên Internet. Cấu hình hostname quản trị riêng cũng không tự tạo ACL; routing và mạng phải thực thi ranh giới đó.

## 6. TLS Secret và vòng đời chứng thư

TLS Secret thường chứa `tls.crt` và `tls.key` theo loại secret tương ứng. Private key trong đó là vật liệu nhạy cảm; không đưa nội dung vào manifest công khai, log hoặc ticket.

Kiểm tra:

- Chứng thư bao phủ đúng hostname trong SAN.
- Chuỗi chứng thư được client hỗ trợ tin cậy.
- Private key khớp chứng thư.
- Secret nằm ở namespace và tên mà controller thực sự đọc.
- Cơ chế gia hạn/cập nhật được kiểm chứng trước hạn hết hiệu lực.
- Quyền đọc/ghi Secret và quyền cấu hình Ingress được giới hạn.

`tls.hosts` không tự cấp chứng thư, không tự bảo đảm DNS đúng và không chứng minh controller đã nạp secret thành công.

Cũng không mặc định mọi controller sẽ cưỡng chế chuyển HTTP sang HTTPS chỉ vì có phần `tls`. Cấu hình redirect hoặc từ chối HTTP theo khả năng controller và kiểm thử từ client.

### Gia hạn phải kiểm chứng tại endpoint cuối

Secret mới được tạo chưa đủ. Kiểm tra chứng thư mà client thực sự nhận được ở điểm truy cập công khai, bao gồm các replica của edge và những load balancer nằm phía trước.

Không dùng tùy chọn bỏ qua xác thực TLS trong phép thử tiêu chuẩn để làm cho một chứng thư sai có vẻ hoạt động.

## 7. Forwarded header phải có nguồn tin cậy

Khi TLS kết thúc ngoài Keycloak, server cần hiểu scheme/host/port công khai để xử lý URL và những quyết định liên quan đúng.

Những header như `Forwarded` hoặc `X-Forwarded-*` chỉ nên được tin khi:

1. Keycloak nhận request từ proxy được phép.
2. Proxy ghi đè hoặc xử lý an toàn dữ liệu do client ngoài gửi vào.
3. Keycloak được cấu hình đúng loại header.
4. Chuỗi nhiều proxy được thiết kế rõ, không ghép tùy ý các giá trị.

Không chuyển nguyên `X-Forwarded-Host` hoặc `X-Forwarded-Proto` do client Internet khai báo vào backend. Cũng không tin IP nguồn từ header nếu một tầng trước có thể giả mạo nó.

### Khi có nhiều hop

Ví dụ cloud load balancer đứng trước ingress controller. IP peer mà controller thấy có thể là IP load balancer, không phải người dùng. Scheme giữa hai tầng cũng có thể khác scheme công khai.

Cần cấu hình tập proxy tin cậy theo sản phẩm/nền tảng. Không có một annotation chung của Kubernetes Ingress bảo đảm mọi controller xử lý chuỗi này giống nhau.

Hostname cố định giảm một số phụ thuộc vào header cho URL công khai, nhưng không làm việc bảo vệ forwarded header trở nên không cần thiết.

## 8. Path prefix và rewrite phải thống nhất

Nếu công bố Keycloak dưới:

```text
https://identity.example.com/auth
```

cần chọn rõ backend có phục vụ `/auth` hay proxy bỏ prefix trước khi chuyển tiếp. Cấu hình URL công khai và đường phục vụ nội bộ phải khớp mô hình đó.

Các lỗi phổ biến:

- Proxy bỏ `/auth`, nhưng backend cũng được cấu hình theo cách khiến path không còn đúng.
- Hai tầng cùng thêm prefix, tạo `/auth/auth/...`.
- Discovery đúng nhưng tài nguyên giao diện hoặc logout thiếu prefix.
- Một replica dùng cấu hình cũ nên lỗi chỉ xuất hiện trên một phần request.

Không dùng thao tác thay chuỗi trong response để chữa issuer sai. Token đã được ký vẫn mang `iss` theo server, và những URL khác có thể không được sửa tương ứng.

Ưu tiên mô hình path đơn giản khi có thể. Nếu cần prefix, kiểm thử toàn bộ flow thay vì chỉ trang gốc.

## 9. HTTP routing cần giữ nguyên hợp đồng giao thức

Endpoint Keycloak không phải tất cả đều là trang HTML. Token, introspection, userinfo hoặc callback có yêu cầu về method, body, query và response riêng.

Cần tránh:

- Viết lại hoặc làm mất tham số OAuth/OIDC/SAML.
- Áp dụng một cơ chế external authentication của ingress lên mọi endpoint rồi trả HTML đăng nhập cho client cần JSON.
- Cache response chứa token, cookie hoặc dữ liệu riêng theo cách không phù hợp.
- Retry tự động mọi POST khi không biết backend đã xử lý hay chưa.
- Thêm redirect khiến client máy-máy không còn thực hiện đúng flow.

Một authorization code hoặc refresh token có ràng buộc sử dụng; lỗi `502/504` không tự chứng minh request chưa được xử lý. Retry phải theo ngữ nghĩa giao thức và caller, không chỉ theo một thiết lập chung ở proxy.

## 10. Timeout, buffer và giới hạn request

Ingress có thể giới hạn thời gian, body, URL hoặc header. Giá trị cần dựa trên flow và tải thật.

Ví dụ vấn đề cần xem xét:

- SAML response hoặc request có kích thước khác các request OIDC thông thường.
- Cookie/header lớn có thể gặp giới hạn ở một tầng proxy.
- IdP/LDAP chậm có thể làm request backend vượt timeout.
- Login tương tác gồm nhiều request, không phải một HTTP connection giữ suốt thời gian người dùng nhập MFA.

Không đặt mọi giới hạn thành không giới hạn để sửa lỗi. Xác định request cụ thể, lý do kích thước/thời gian và tác động tài nguyên.

Timeout của client, edge và phụ thuộc cần được phối hợp. Nếu edge bỏ cuộc nhưng backend tiếp tục xử lý lâu, retry có thể làm tải dồn thêm.

Các annotation/tùy chọn tương ứng phụ thuộc controller. Kiểm tra cấu hình hiệu lực, không chỉ sự tồn tại của một annotation trong manifest.

## 11. Affinity không thay thế cluster đúng

Một controller có thể hỗ trợ sticky session theo cookie hoặc cơ chế tương ứng. Affinity có thể giúp chuỗi tương tác ít chuyển node hơn, tùy mô hình cache/state.

Nhưng:

- Nó không sao chép dữ liệu.
- Nó không làm một node đã chết trở lại.
- Nó không sửa các node đang dùng database hoặc issuer khác nhau.
- Nó có thể làm tải lệch nếu không có chính sách xử lý phù hợp.

Chọn cách affinity được Keycloak/controller hỗ trợ và kiểm thử failover. Không hardcode tên/định dạng cookie từ một phiên bản cũ mà không xác minh.

Khi drain/rollout, node không còn sẵn sàng phải được loại khỏi nhận request mới theo thời gian dự kiến, kể cả khi client còn cookie affinity.

## 12. Bảo vệ các đường không đi qua Ingress

Một public Ingress được cấu hình đúng vẫn có thể bị bỏ qua qua:

- Service khác kiểu LoadBalancer hoặc NodePort.
- HostPort/hostNetwork hoặc port publish ngoài ý định.
- Ingress khác cùng host/path.
- DNS phụ và ingress class không được kiểm soát.
- Đường trực tiếp từ workload không được phép trong cluster.
- Endpoint dự phòng còn mở từ một lần kiểm thử.

Rà soát IPv4/IPv6 và các vùng triển khai theo phạm vi. Không dựa vào việc ClusterIP hoặc pod IP khó đoán.

NetworkPolicy cần cho phép đúng đường: application traffic từ edge, cluster transport giữa thành viên, probes/monitoring và các egress cần thiết. Một policy chỉ cho HTTP từ ingress có thể vô tình chặn cluster nếu không bổ sung những đường hợp lệ.

Phải xác minh CNI thực thi policy như dự kiến; khai báo YAML không có tác dụng bảo vệ nếu nền tảng không áp dụng cơ chế tương ứng.

## 13. Kiểm chứng từ phía client

### Đọc discovery công khai

Ví dụ chỉ đọc metadata của hostname minh họa:

```bash
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Kiểm tra không có HTTP ngoài dự kiến, hostname pod/Service, port backend hoặc prefix sai trong kết quả.

### Quan sát đường quản trị công khai

Trong phạm vi được phép, thử request không chứa credential tới nhóm đường bị cấm và đối chiếu log edge/backend. Mục tiêu là chứng minh route bị chặn đúng tầng.

Một `401/403` từ Keycloak có thể chỉ chứng minh API quản trị vẫn được đưa tới backend rồi bị thiếu quyền. Nếu thiết kế yêu cầu public edge không phục vụ API đó, cần xác minh quyết định routing chứ không chỉ nhìn mã HTTP.

### Kiểm tra header giả mạo

Gửi request metadata với forwarded header do client ngoài khai báo trong môi trường kiểm thử. Kết quả phải giữ URL chuẩn hoặc bị từ chối theo chính sách, không đổi issuer/endpoint sang địa chỉ tùy ý.

### Kiểm tra từng đường phục vụ

Bao phủ các edge replica, AZ và failover theo thiết kế. Một lần truy cập thành công không chứng minh mọi controller/backend có cùng cấu hình.

## 14. Ma trận kiểm thử trước khi mở dịch vụ

| Tình huống | Kết quả mong đợi |
|---|---|
| DNS/HTTPS hostname chuẩn | Đi tới đúng edge, chứng thư hợp lệ |
| HTTP công khai | Bị redirect/từ chối theo chính sách đã chọn |
| Discovery | Issuer và endpoint đúng topology |
| Login/OIDC callback | Không mất tham số, đúng redirect và scheme |
| SAML nếu được dùng | Binding, body và response hoạt động với giới hạn đã chọn |
| Logout/account flow | Các đường cần thiết còn truy cập được |
| Admin qua public edge | Bị chặn theo thiết kế đường riêng |
| Health/metrics công khai | Không bị xuất bản ngoài ý định |
| Backend trực tiếp | Nguồn không được phép không đi tới được |
| Forwarded header giả | Không thay đổi quan hệ tin cậy hoặc URL ngoài ý muốn |
| Rollout/đổi pod | Backend mới có đúng hostname và nhận tải khi sẵn sàng |
| Gia hạn chứng thư | Client nhận chứng thư mới hợp lệ, không có replica edge giữ sai ngoài kế hoạch |

Kiểm thử cả request token mới và trình duyệt mới. Token cache hoặc session cũ có thể che lỗi đường callback/cấp token mới.

## 15. Chẩn đoán các lỗi thường gặp

### `502/503` từ ingress

Kiểm tra Service selector, EndpointSlice, targetPort, pod readiness và giao thức backend. Backend HTTPS được cấu hình nhầm thành HTTP hoặc ngược lại cũng có thể gây lỗi kết nối.

Không cấp thêm quyền Keycloak hoặc mở firewall rộng trước khi xác định hop nào thất bại.

### Redirect về HTTP hoặc địa chỉ nội bộ

Kiểm tra public hostname đầy đủ, proxy headers, topology kết thúc TLS và cấu hình realm riêng nếu có. So sánh các replica khi lỗi không xuất hiện đồng đều.

### Trang login mở nhưng CSS/ảnh không tải

Kiểm tra routing tài nguyên, prefix, CSP và URL do server sinh. Không mở mọi path chỉ để bỏ qua việc thiếu một nhóm đường cụ thể.

### Console quản trị không đăng nhập được qua đường riêng

Theo dõi chuỗi redirect tới realm đăng nhập quản trị, tài nguyên và API. Có thể canonical hostname của authentication endpoint đang đi vào public allowlist không chứa realm đó. Sửa thiết kế private routing/DNS/policy phù hợp, không công khai Admin API như giải pháp tạm vô thời hạn.

### Chứng thư đúng ở Secret nhưng sai ở endpoint

Kiểm tra controller thực sự xử lý IngressClass, load balancer phía trước, hostname/SNI và khả năng reload chứng thư. Nguồn trả chứng thư có thể là một tầng khác với tầng mà người vận hành đang xem.

### Một annotation không có tác dụng

Kiểm tra controller, phiên bản, quyền cấu hình và log liên quan. Ingress API không định nghĩa mọi annotation nên một giá trị bị bỏ qua vẫn có thể tồn tại trong YAML.

## 16. Ví dụ triển khai nền tảng học tập

Một nền tảng dùng public hostname `sso.example.com`, backend Service ClusterIP và Keycloak nhiều pod. Edge kết thúc TLS; mạng backend chỉ cho các nguồn được chọn.

Đội triển khai chốt URL công khai tại Keycloak, chọn họ forwarded header đúng với edge và giới hạn route public cho những realm/chức năng thực sự cần. Đường quản trị được kiểm thử riêng, bao gồm cả bước đăng nhập của quản trị viên.

Trong một lần thay ingress class, discovery bắt đầu sinh URL sai scheme do chuỗi proxy header thay đổi. Nhóm sửa cấu hình trust/overwrite tại edge và xác nhận issuer cùng redirect. Họ không thêm HTTP issuer vào API để làm token được chấp nhận.

Ở một lần kiểm tra khác, phát hiện một Service LoadBalancer cũ cho phép đi thẳng backend. Public Ingress đúng chưa đủ; Service cũ được xử lý theo quy trình và policy mạng được kiểm chứng lại.

## 17. Tiêu chí hoàn thành

Một cấu hình Ingress/hostname/TLS đủ cơ sở phục vụ cần có bằng chứng rằng:

- DNS, IngressClass, controller, Service và endpoint tạo đúng đường truy cập.
- TLS hợp lệ ở các chặng theo mô hình đã chọn, có quy trình gia hạn được thử.
- Keycloak công bố hostname/issuer nhất quán qua mọi replica.
- Forwarded header chỉ được tin từ proxy đúng và được xử lý an toàn.
- Path/prefix, body/query và response giao thức được giữ đúng.
- Admin, management và cluster transport không bị công bố ngoài ý định.
- Backend không có đường bypass và chính sách mạng được thực thi.
- Timeout/affinity/rollout giữ được hành vi đã kiểm chứng.

Ingress là một phần của ranh giới tin cậy của hệ thống danh tính. Cấu hình đúng cần làm cho địa chỉ công khai, danh tính phát hành và đường vận chuyển nội bộ khớp nhau, đồng thời giới hạn rõ những gì được đưa ra ngoài.