# Triển khai một vùng, nhiều vùng sẵn sàng và nhiều cụm

Một topology Keycloak có thể chịu được mất một process nhưng vẫn dừng hoàn toàn khi mất một availability zone hoặc một tầng điều phối. Để chọn kiến trúc phù hợp, cần nói rõ miền lỗi muốn chịu được, trạng thái nào phải giữ và thời gian khôi phục chấp nhận được.

Nhiều instance, nhiều vùng sẵn sàng và nhiều cụm là các lựa chọn khác nhau. Chúng không tự tạo cùng mức bảo vệ, cũng không thay thế chiến lược database, cache, DNS, khóa và khôi phục sau sự cố.

Bài học thuộc chương **HA và hiệu năng**, giúp so sánh các mô hình triển khai Keycloak theo phạm vi lỗi và yêu cầu vận hành. Nội dung áp dụng cho nền tảng danh tính chung phục vụ OIDC/SAML, không phụ thuộc ngôn ngữ hay framework của các ứng dụng tích hợp.

## 1. Thống nhất thuật ngữ trước khi thiết kế

Từ “vùng” có thể được dùng để chỉ region hoặc availability zone. Trong bài này:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Region, vùng địa lý | Một khu vực hạ tầng địa lý theo mô hình nhà cung cấp |
| Availability zone, AZ, vùng sẵn sàng | Một miền hạ tầng được thiết kế để có mức độc lập lỗi nhất định trong một region |
| Instance/node | Một process/máy/container chạy Keycloak |
| Cụm Keycloak/cache | Nhóm thành viên phối hợp trạng thái theo topology sản phẩm hỗ trợ |
| Cụm điều phối | Ví dụ một cluster nền tảng container, có control plane và tài nguyên riêng |
| Deployment/site | Một đơn vị triển khai/vận hành, có thể bao gồm nhiều thành phần |

Một cụm điều phối có thể chứa nhiều Keycloak instance. Hai cụm điều phối không tự trở thành một cụm Keycloak, và hai cụm Keycloak không tự có dữ liệu nhất quán chỉ vì cùng một hostname.

Mức độc lập của AZ cũng phải đối chiếu hạ tầng thực tế. Chia node vào hai nhãn có tên khác nhau không chứng minh chúng nằm ở hai miền lỗi vật lý độc lập.

## 2. Chọn theo miền lỗi và mục tiêu dịch vụ

Trước khi chọn số cụm, xác định:

- Có cần chịu mất một node, một host, một AZ hay cả region không?
- Login mới, refresh, client credentials và quản trị có mục tiêu giống nhau không?
- Chấp nhận mất dữ liệu bao lâu và mất loại dữ liệu nào?
- Phiên đang hoạt động có cần tiếp tục hay được yêu cầu đăng nhập lại?
- Nhân lực có đủ vận hành topology phức tạp trong lúc sự cố không?
- Các dependency ngoài Keycloak có đạt cùng mục tiêu không?

**RTO** là thời gian mục tiêu để khôi phục dịch vụ theo phạm vi đã định. **RPO** là mức mất dữ liệu theo thời gian có thể chấp nhận.

Đối với hệ thống danh tính, RPO không chỉ là mất một số người dùng mới. Nó còn có thể bao gồm:

- Mất thay đổi thu hồi quyền hoặc khóa tài khoản.
- Khôi phục lại client secret hoặc khóa đã bị loại bỏ.
- Mất cập nhật credential/MFA.
- Mất trạng thái phiên hoặc audit liên quan.

Cần ghi rõ ý nghĩa an ninh của mất dữ liệu, không chỉ ghi “RPO 15 phút” trong sơ đồ.

## 3. Các topology chính

| Mô hình | Có thể bảo vệ trước | Giới hạn nổi bật |
|---|---|---|
| Một instance trong một AZ | Một số lỗi được xử lý bằng restart/restore | Không có dự phòng process/node tại thời điểm lỗi |
| Nhiều instance trong một AZ | Mất process/host nếu placement và dung lượng phù hợp | Mất AZ hoặc dependency chung vẫn có thể dừng hệ thống |
| Một cụm trải nhiều AZ trong một region | Mất một miền AZ theo topology và dependency đã thiết kế | Phụ thuộc control plane, database/cache và mạng liên AZ |
| Nhiều cụm trong cùng region | Tách một số lỗi cụm điều phối/triển khai | Cần điều phối dữ liệu, cache, routing và vận hành giữa cụm |
| Nhiều region active/passive | Khôi phục khi region chính không dùng được | RPO/RTO, độ trễ replication và quy trình chuyển quyền phục vụ |
| Nhiều region active/active | Có thể phục vụ tại nhiều vị trí nếu toàn bộ topology được hỗ trợ | Yêu cầu nhất quán, độ trễ, partition và vận hành rất cao |

Từ “có thể” có ý nghĩa quan trọng: nhiều bản sao chỉ có giá trị khi không cùng thất bại và phần còn lại đủ điều kiện phục vụ.

## 4. Nhiều instance trong một AZ

Mô hình này thường là bước cải thiện đầu tiên so với một instance:

```mermaid
flowchart TB
    U[Client] --> LB[Load balancer]
    subgraph AZ1[Một AZ]
        LB --> A[Keycloak A]
        LB --> B[Keycloak B]
        A --> DB[(Database)]
        B --> DB
    end
```

Nó có thể giúp khi một process hoặc host dừng, nhưng chỉ nếu:

- Các instance không cùng nằm trên một host lỗi duy nhất.
- Load balancer nhận biết backend không sẵn sàng.
- Cluster/state được phối hợp đúng.
- Instance còn lại đủ dung lượng tại tải mục tiêu.
- Database và đường mạng vẫn hoạt động.

Mô hình này không nên được mô tả là chịu mất AZ nếu mọi thành phần nằm trong AZ đó. Backup ở nơi khác giúp phục hồi nhưng không biến đường phục vụ hiện tại thành dự phòng tức thời.

## 5. Một cụm trải nhiều AZ trong cùng region

Một cụm có thể phân bố instance qua nhiều AZ theo mô hình được hỗ trợ và điều kiện mạng phù hợp.

```mermaid
flowchart TB
    CLIENT[Client] --> EDGE[Điểm truy cập có dự phòng]
    EDGE --> A[Keycloak tại AZ A]
    EDGE --> B[Keycloak tại AZ B]
    EDGE --> C[Keycloak tại AZ C]
    A <--> STATE[Cluster/cache theo topology hỗ trợ]
    B <--> STATE
    C <--> STATE
    A --> DATA[(Tầng dữ liệu có kế hoạch nhiều AZ)]
    B --> DATA
    C --> DATA
```

### Placement phải bao phủ cả dữ liệu

Phân bố pod không đủ nếu primary database, volume, cache hoặc proxy quan trọng vẫn phụ thuộc vào một AZ. Rà soát từng thành phần và đường kết nối.

Với dữ liệu có bản sao/owner trong cache, cần hiểu cơ chế đặt bản sao theo miền lỗi. Có hai bản sao trên hai node không tự bảo đảm chúng thuộc hai AZ khác nhau.

Các nhãn topology, anti-affinity và cấu hình cache/database chỉ có tác dụng khi được thành phần tương ứng thực sự sử dụng. Kiểm tra placement thực tế và diễn tập mất AZ.

### Độ trễ liên AZ

Trao đổi trạng thái và giao dịch database có thể đi qua đường liên AZ. Cần đo latency, băng thông, chi phí truyền và tác động tới p95/p99 của flow quan trọng.

Không kết luận chỉ từ ping rằng topology phù hợp. Một lần login có thể tạo nhiều tương tác liên tiếp và khuếch đại tác động độ trễ.

### Control plane vẫn có thể là dependency chung

Một cluster nền tảng trải nhiều AZ có thể cung cấp khả năng chịu lỗi tốt, nhưng cấu hình sai hoặc sự cố ở control plane/chính sách triển khai vẫn có thể tác động toàn bộ workload. Cần hiểu ranh giới mà việc dùng một cluster điều phối duy nhất tạo ra.

## 6. Nhiều cụm trong cùng region

Nhiều cụm điều phối có thể giúp tách lỗi như một lần nâng cấp nền tảng, policy sai hoặc control plane của một cluster. Tuy nhiên, Keycloak cần một kiến trúc dữ liệu/cache được hỗ trợ để các cụm cùng phục vụ một authority.

Cần phân biệt hai mục tiêu:

1. **Nhiều deployment phục vụ cùng authority:** dữ liệu, khóa, trạng thái và issuer phải được phối hợp theo topology phù hợp.
2. **Nhiều authority độc lập:** mỗi deployment có dữ liệu và ranh giới tin cậy riêng; quan hệ giữa chúng là federation/brokering hoặc tích hợp được thiết kế riêng.

Không lấy hai database độc lập, đặt cùng tên realm rồi đưa sau một load balancer chung để thực hiện mục tiêu thứ nhất.

### Những điều có thể phải thiết kế riêng

Tùy phiên bản và mô hình multi-cluster được hỗ trợ, kiến trúc có thể yêu cầu thành phần cache ngoài, cơ chế replication, điều kiện độ trễ và mô hình database cụ thể. Không suy rằng mọi cấu hình embedded cache một cụm đều mở rộng được thành multi-cluster bằng cách thêm địa chỉ peer.

Phải đối chiếu hướng dẫn của đúng phiên bản và kiểm chứng toàn bộ topology. Một khả năng được hỗ trợ trong cùng region với mạng độ trễ thấp không tự được hỗ trợ giữa hai region xa.

### Dependency chung còn lại

Dù hai cụm điều phối độc lập, chúng có thể vẫn dùng chung:

- Database và endpoint kết nối.
- Global/regional load balancer.
- DNS và chứng thư.
- Secret manager hoặc kho khóa.
- Tài khoản cloud, hệ thống policy hoặc pipeline triển khai.

Một topology có hai cụm nhưng mọi dependency chung đều có một đường lỗi vẫn cần được đánh giá như vậy.

## 7. Nhiều region active/passive

Trong active/passive, một site phục vụ chính, site còn lại được chuẩn bị để nhận vai trò khi đủ điều kiện. Passive có thể ở mức lạnh, ấm hoặc sẵn sàng hơn tùy RTO và chi phí.

```mermaid
flowchart LR
    USER[Client] --> ROUTE[Routing theo site phục vụ]
    ROUTE --> PRIMARY[Site chính]
    ROUTE -. Khi chuyển đổi .-> DR[Site dự phòng]
    PRIMARY --> DB1[(Dữ liệu chính)]
    DB1 -. Replication/backup theo thiết kế .-> DB2[(Dữ liệu phục hồi)]
    DR --> DB2
```

Cần định nghĩa rõ điều kiện để site dự phòng được mở:

- Đã xác định site cũ không còn được phép ghi/phục vụ ngoài thiết kế.
- Dữ liệu đã được phục hồi/promote tới mốc được chấp nhận.
- Image, provider, cấu hình và key/secret provider phù hợp.
- Issuer/hostname và TLS đúng.
- Những thay đổi thu hồi bảo mật cần thiết đã được áp dụng.
- Site dự phòng đủ dung lượng và đường mạng tới dependency cần thiết.

### Fencing

Fencing là cơ chế ngăn bên cũ tiếp tục thực hiện quyền ghi/phục vụ trái với quyết định chuyển đổi. Cách thực hiện phụ thuộc hạ tầng và topology: quyền truy cập dữ liệu, routing, nguồn cấp credential hoặc cơ chế phối hợp được hỗ trợ.

Một quyết định DNS không tự bảo đảm mọi client đã ngừng gọi site cũ. Cache DNS, kết nối tồn tại và đường nội bộ có thể tiếp tục đưa lưu lượng tới đó.

Không để hai site cùng nghĩ mình là bên duy nhất có quyền ghi khi topology không hỗ trợ điều đó.

## 8. Active/active cần nhiều hơn routing toàn cầu

Active/active cho cùng authority có thể yêu cầu cả hai site cùng tiếp nhận những thao tác liên quan đến người dùng, client, credential và phiên. Khó khăn không nằm riêng ở việc đưa request tới site gần nhất.

Những tình huống phải có câu trả lời:

- Người dùng đổi mật khẩu ở site A rồi đăng nhập tại B ngay sau đó.
- Tài khoản hoặc client bị vô hiệu tại A nhưng B chưa nhận thay đổi.
- Role đặc quyền được thu hồi trong lúc network partition.
- Refresh token được sử dụng từ hai site theo chính sách rotation.
- Một flow đăng nhập nhiều bước đi qua các site khác nhau.
- Khóa ký hoặc cấu hình identity provider được thay đổi.

Replication bất đồng bộ có thể tạo cửa sổ dữ liệu cũ. Replication đồng bộ có thể tăng latency và buộc lựa chọn rõ khi đường mạng bị chia cắt. Không có một mẫu “active/active” duy nhất tự giải quyết mọi trade-off.

Chỉ triển khai theo topology được phiên bản Keycloak và các tầng dữ liệu/cache hỗ trợ, với giới hạn mạng cụ thể. Nếu không chứng minh được yêu cầu, active/passive có thể là lựa chọn dễ vận hành và kiểm chứng hơn.

## 9. Issuer và khóa tạo thành một phần của authority

Nếu các site cùng đại diện một authority, public issuer phải nhất quán theo thiết kế. Chuyển traffic từ site chính sang dự phòng không nên vô tình đổi:

```text
https://sso.example.com/realms/learning
```

thành một issuer riêng của site ngoài kế hoạch.

Cần quản lý:

- Hostname, scheme, port, path prefix và realm.
- Discovery/JWKS và các endpoint được công bố.
- Khóa ký đang dùng và tập public key mà các bên nhận tin.
- Khả năng sử dụng key provider ngoài tại site phục vụ.
- Những khóa đã bị loại bỏ vì lộ hoặc vì chính sách.

Một bản sao database/realm cũ có thể khôi phục lại khóa hoặc secret đã bị thu hồi. Site dự phòng phải áp dụng các thay đổi bắt buộc trước khi nhận tải.

Nếu mục tiêu là hai authority độc lập, dùng issuer và quan hệ tin cậy rõ ràng. Không chia sẻ cùng private key/issuer chỉ để làm cho API không nhận ra sự khác biệt dữ liệu.

## 10. Phiên và token có mức liên tục khác nhau

Không gộp các mục tiêu sau thành một câu “không mất session”:

| Trạng thái/hành vi | Câu hỏi cần kiểm chứng |
|---|---|
| Access token đang được API xác thực cục bộ | Token còn được chấp nhận theo chữ ký/claim/chính sách không? |
| Refresh token | Site mới có đủ trạng thái và chính sách để xử lý đúng không? |
| Phiên SSO | Có được lưu/replicate trong mô hình đã chọn không? |
| Authentication flow đang dở | Có tiếp tục được hay cần thực hiện lại một số bước? |
| Offline session/token | Dữ liệu và thu hồi được phục hồi tới mốc nào? |
| Session riêng của ứng dụng | Ứng dụng xử lý site chuyển đổi và logout ra sao? |

Token JWT cũ còn dùng được tại API không chứng minh Keycloak đã phục hồi khả năng cấp mới. Ngược lại, người dùng đăng nhập lại thành công không chứng minh mọi offline session đã được phục hồi đúng.

Không kéo dài access token hoặc cấp offline access vô điều kiện để che một kiến trúc chưa đạt HA. Điều đó thay đổi cửa sổ truy cập và rủi ro thu hồi.

## 11. Tính RTO theo toàn bộ chuỗi phục hồi

RTO thực tế có thể gồm nhiều phần:

```text
T_phát_hiện
+ T_ra_quyết_định_và_fencing
+ T_phục_hồi_dữ_liệu
+ T_khởi_động_và_kiểm_chứng
+ T_chuyển_routing
+ T_client_hội_tụ
```

Một số phần có thể chồng lấp, nhưng không được bỏ qua chúng khi lập kế hoạch.

DNS TTL ngắn không bảo đảm mọi client chuyển ngay. Resolver, connection pool và các tầng proxy có thể giữ trạng thái theo cách riêng. Cần đo từ phía client trong tình huống thật, không chỉ đo lúc thao tác đổi bản ghi hoàn tất.

RPO phải dựa trên dữ liệu đã tới đích hoặc mốc backup/log có thể phục hồi, không chỉ lịch cấu hình “replicate mỗi phút”. Theo dõi lag và khả năng phục hồi thực tế.

Ngay cả khi thiết kế hướng tới không mất dữ liệu theo cơ chế đồng bộ, vẫn có thể có request đang dở bị lỗi hoặc response bị mất. RPO và trải nghiệm không gián đoạn là hai thước đo khác nhau.

## 12. Dung lượng sau khi mất một AZ hoặc một site

Topology dự phòng chỉ hữu ích nếu phần còn lại đủ dung lượng. Cần tính tải đỉnh sau sự cố, không chỉ chia đều ở trạng thái bình thường.

Ví dụ, ba AZ chia đều tải. Khi mất một AZ, hai AZ còn lại phải nhận phần tăng thêm, cùng chi phí cache/data recovery và những lần client retry.

Đánh giá:

- Năng lực Keycloak còn lại theo profile login/token thật.
- Tổng connection pool tới database khi node scale-up.
- Quota database, cache, kho khóa và provider ngoài.
- Băng thông/latency liên AZ hoặc liên site.
- Thời gian tạo node mới và khả năng lấy image/secret khi control plane lỗi.
- Các thành phần vận hành cần thiết trong chính sự cố đó.

Không đặt mọi site ở mức sử dụng gần tối đa rồi kỳ vọng một site còn lại nhận toàn bộ tải mà không giảm chất lượng.

## 13. Quy trình failover và failback

### Failover

Một runbook cần ghi rõ:

1. Tín hiệu nào đủ để quyết định chuyển site và ai/cơ chế nào ra quyết định.
2. Làm sao ngăn site cũ tiếp tục hoạt động ngoài topology cho phép.
3. Mốc dữ liệu và mức mất dữ liệu nào được chấp nhận.
4. Cách chuẩn bị cấu hình, khóa, secret và thay đổi thu hồi tại site mới.
5. Phép thử nào phải qua trước khi mở traffic.
6. Cách chuyển routing và theo dõi client hội tụ.
7. Điều kiện dừng hoặc khôi phục nếu kiểm chứng không đạt.

Tự động hóa có thể giảm thời gian nhưng chỉ có giá trị khi điều kiện quyết định đúng. Một health check yếu gây failover qua lại có thể làm sự cố nặng hơn.

### Failback

Quay lại site cũ không nên chỉ đảo DNS. Site đó có thể thiếu dữ liệu phát sinh trong thời gian dự phòng phục vụ hoặc còn chứa credential/quyền cũ.

Cần xác định lại nguồn dữ liệu đúng, đồng bộ/khôi phục theo topology hỗ trợ, kiểm chứng fencing và thực hiện chuyển đổi có kiểm soát. Nếu có xung đột dữ liệu, không tự ghép bảng Keycloak bằng script tùy ý.

Sau khi hoàn tất, xác nhận không còn route tạm, credential khẩn cấp hoặc quyền mở rộng được để lại.

## 14. Ma trận kiểm thử theo miền lỗi

| Sự cố | Điều cần chứng minh |
|---|---|
| Mất một process | Routing loại node và flow còn lại đạt mục tiêu |
| Mất một host | Placement không làm mất mọi replica cùng lúc |
| Mất một AZ | Database/cache/edge và dung lượng còn lại đáp ứng topology |
| Mất control plane một cluster | Workload và khả năng vận hành có hành vi đúng thiết kế |
| Mất database primary | Failover, pool và dữ liệu đúng RPO/RTO |
| Mất liên lạc giữa site | Không có quyền ghi/phục vụ trái với chính sách nhất quán |
| Mất region chính | Site dự phòng khôi phục đủ phụ thuộc và authority |
| Mất secret/key service | Chức năng liên quan có hành vi rõ, không bỏ qua kiểm tra bảo mật |
| Chuyển site rồi quay lại | Không mất dữ liệu mới, không khôi phục credential đã thu hồi |
| Sự cố trong rollout | Không trộn phiên bản/topology ngoài đường hỗ trợ |

Trong mỗi tình huống, kiểm tra login mới, token request mới, refresh và các flow quan trọng. Đánh giá riêng những request đã bắt đầu trước lỗi và những request bắt đầu sau chuyển đổi.

Diễn tập cần phạm vi, dữ liệu và quyền phù hợp. Không coi một lần restart thành công là bằng chứng đã chịu được mất AZ hoặc region.

## 15. Những lỗi thiết kế thường gặp

### Đếm replica thay vì đếm miền lỗi

Ba pod cùng host hoặc cùng AZ có thể cùng mất. Dự phòng phải gắn với placement thực tế của cả dữ liệu và đường mạng.

### Chỉ nhân đôi tầng Keycloak

Database, cache ngoài, DNS, edge hoặc kho khóa có thể vẫn là dependency chung duy nhất. Cần nhìn toàn bộ đường danh tính.

### Hai cụm dùng hai database độc lập sau cùng issuer

Không có cơ chế nhất quán được hỗ trợ thì đây không phải một authority hoạt động đúng. Người dùng, quyền và khóa có thể khác nhau theo request.

### Coi WAN như mạng nội vùng

Một topology thiết kế cho độ trễ thấp không tự phù hợp qua khoảng cách địa lý lớn. Kiểm tra giới hạn hỗ trợ và tải thực.

### Dùng DNS làm fencing duy nhất

Client có thể tiếp tục gọi site cũ. Cần cơ chế ngăn quyền phục vụ/ghi không phù hợp với quyết định failover.

### Phục hồi dữ liệu cũ mà quên thay đổi bảo mật

Thu hồi secret, khóa tài khoản và thay đổi quyền có thể bị mất theo RPO. Cần nguồn đối chiếu và bước áp dụng lại trước khi mở site.

### Tuyên bố “không gián đoạn” chỉ từ token cache

API còn nhận token cũ không chứng minh login và cấp token mới hoạt động. Phải đo những đường thực sự phụ thuộc Keycloak.

## 16. Ví dụ lựa chọn theo nhu cầu nền tảng học tập

Một nền tảng học tập cần chịu mất một AZ trong giờ học nhưng có thể chấp nhận quy trình khôi phục có kiểm soát nếu cả region gặp sự cố.

Thiết kế được lựa chọn sau thử nghiệm:

- Triển khai phục vụ chính được phân bố qua các AZ theo topology được phiên bản hỗ trợ.
- Database, cache/cluster và edge có kế hoạch chịu lỗi tương ứng.
- Dung lượng phần còn lại được thử với tải đỉnh khi mất một AZ.
- Region dự phòng có artifact/configuration và phương án dữ liệu theo RPO/RTO đã chốt.
- Issuer công khai ổn định; việc chuyển site đi kèm fencing và kiểm chứng khóa/thu hồi.
- Runbook failback được diễn tập thay vì chỉ có bước đổi DNS.

Mô hình này không được mô tả là active/active toàn cầu nếu region dự phòng chưa nhận ghi/phục vụ thường xuyên theo topology đó. Cách mô tả chính xác giúp đội vận hành và người dùng hiểu điều gì có thể bảo đảm.

Nếu sau này yêu cầu thay đổi sang phục vụ đồng thời ở nhiều region, đó là một quyết định kiến trúc mới về dữ liệu, cache và nhất quán, không chỉ là thêm backend vào global load balancer.

## 17. Tiêu chí hoàn thành quyết định topology

Một topology được chọn có đủ cơ sở khi:

- Region, AZ, cụm điều phối và cụm Keycloak được phân biệt rõ.
- Miền lỗi, RPO/RTO và các loại flow cần duy trì đã được chốt.
- Database/cache/key provider phù hợp topology được phiên bản hỗ trợ.
- Issuer, khóa và chính sách thu hồi giữ đúng trong chuyển đổi.
- Phần còn lại đủ dung lượng khi mất miền lỗi mục tiêu.
- Failover có fencing và failback có kế hoạch dữ liệu rõ ràng.
- Dependency chung đã được nhận diện, không bị che bởi số cụm.
- Có bằng chứng diễn tập và giới hạn được ghi nhận theo từng loại sự cố.

Kiến trúc phù hợp là kiến trúc chịu được đúng những lỗi đã cam kết với một quy trình mà đội vận hành có thể thực hiện. Nhiều AZ hoặc nhiều cụm chỉ có giá trị khi trạng thái, lòng tin và quyền phục vụ vẫn được kiểm soát khi hạ tầng thay đổi.