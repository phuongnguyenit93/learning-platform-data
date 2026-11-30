# Đánh giá proxy vùng, sao chép và dự phòng theo tính năng sẵn có

Trong một chuỗi build và phát hành phân tán, Nexus Repository có thể trở thành điểm nghẽn khi nhóm ở xa phải tải artifact qua đường truyền liên vùng, khi kho upstream tạm ngừng hoạt động hoặc khi cả một vùng triển khai gặp sự cố. Một kiến trúc phù hợp cần trả lời ba câu hỏi riêng: người dùng ở mỗi vùng lấy artifact nhanh đến đâu, artifact cần thiết đã có sẵn ở vùng đó hay chưa, và dịch vụ có thể phục hồi thế nào khi một node hoặc một vùng bị mất.

Các câu hỏi này tương ứng với những cơ chế khác nhau của Sonatype Nexus Repository: proxy repository để cache theo nhu cầu, Content Replication để chủ động đưa artifact đến một instance khác, High Availability (HA) để duy trì dịch vụ khi node lỗi, và Disaster Recovery (DR) để khôi phục ở địa điểm dự phòng. Không nên xem các cơ chế này là những tên gọi khác nhau của cùng một kiểu sao chép. Chúng bảo vệ các lớp khác nhau và có điều kiện triển khai khác nhau.

Sau bài học, người học có thể:

- Phân biệt cache vùng, content replication, HA và DR theo mục tiêu, luồng dữ liệu và giới hạn.
- Chọn mô hình phân phối artifact cho một hoặc nhiều vùng triển khai.
- Đánh giá ảnh hưởng của cache TTL, cache âm, băng thông và dung lượng lưu trữ.
- Đối chiếu yêu cầu với edition, phiên bản Nexus Repository và hạ tầng dữ liệu đang sử dụng.
- Xây dựng kịch bản kiểm thử, failover và phục hồi có RPO/RTO đo được.

## 1. Phân biệt các lớp sẵn sàng

Trước khi chọn kiến trúc, cần xác định chính xác thành phần nào phải tiếp tục hoạt động khi có sự cố.

| Cơ chế | Mục tiêu chính | Cách dữ liệu đến nơi phục vụ | Phạm vi bảo vệ | Giới hạn quan trọng |
|---|---|---|---|---|
| Proxy repository vùng | Giảm độ trễ và tải đọc liên vùng | Tải artifact khi client yêu cầu; lưu cache tại instance vùng | Đường đọc artifact, nhất là dependency đã được cache | Cache lạnh hoặc artifact chưa có vẫn cần upstream; không sao chép toàn bộ cơ sở dữ liệu và cấu hình |
| Content Replication | Làm artifact có sẵn trước tại instance đích | Instance đích chủ động lấy artifact từ repository hosted nguồn theo lịch | Phân phối trước các artifact được chọn giữa nhiều instance | Cần Nexus Repository Pro, PostgreSQL ở cả hai đầu và mạng đủ băng thông; không phải cơ chế DR |
| High Availability (HA) | Duy trì endpoint khi một node ứng dụng lỗi | Nhiều node hoạt động với cơ sở dữ liệu và blob store dùng chung | Lỗi node trong một cụm HA | HA của Nexus Repository được thiết kế trong cùng data center/region; không kéo một cụm qua nhiều region |
| Disaster Recovery (DR) | Khôi phục sau sự cố lớn ở site hoặc region chính | Backup/restore hoặc sao chép dữ liệu sang site dự phòng, sau đó chuyển dịch vụ | Mất site, region, dữ liệu hoặc hạ tầng chính | Cần runbook, đồng bộ database và blob store, cùng kiểm thử failover/failback |

Một proxy cache có thể giúp người dùng tiếp tục tải những artifact đã có trong cache khi upstream gặp vấn đề, tùy trạng thái cache và chính sách kiểm tra tính mới. Điều đó không chứng minh instance đã được dự phòng đầy đủ: artifact chưa từng được tải, metadata đã hết hạn, thao tác publish hoặc dữ liệu quản trị có thể vẫn phụ thuộc hệ thống chính. Tương tự, HA xử lý lỗi node trong phạm vi cụm nhưng không thay thế bản sao lưu chống xóa nhầm hay DR khi cả region mất.

## 2. Mô hình hub-and-spoke với proxy vùng

Khi một tổ chức có một Nexus Repository trung tâm và nhiều nhóm ở các địa điểm khác nhau, mô hình star (hub-and-spoke) thường là điểm bắt đầu hợp lý. Vùng trung tâm là nơi quản lý nguồn artifact có thẩm quyền và thực hiện thao tác ghi. Mỗi vùng từ xa có một Nexus Repository instance chủ yếu làm proxy đến repository hoặc group repository ở trung tâm.

```mermaid
flowchart LR
  subgraph A[Region A - vùng trung tâm]
    CI_A[CI/CD và nhóm phát hành]
    HOST_A[Hosted repositories\nartifact nội bộ]
    EXT_A[Proxy repositories\nnguồn bên ngoài]
    GROUP_A[Group repositories\nendpoint đọc chung]
    CI_A --> HOST_A
    HOST_A --> GROUP_A
    EXT_A --> GROUP_A
  end

  subgraph B[Region B - vùng người dùng]
    CI_B[Build agents và developer]
    PROXY_B[Proxy repository\ntrỏ về group Region A]
    GROUP_B[Group repository cục bộ]
    CI_B --> GROUP_B
    GROUP_B --> PROXY_B
  end

  subgraph C[Region C - vùng người dùng]
    CI_C[Build agents và runtime]
    PROXY_C[Proxy repository\ntrỏ về group Region A]
    GROUP_C[Group repository cục bộ]
    CI_C --> GROUP_C
    GROUP_C --> PROXY_C
  end

  PROXY_B -->|cache miss hoặc cần làm mới| GROUP_A
  PROXY_C -->|cache miss hoặc cần làm mới| GROUP_A
```

Trong mô hình này, client ở Region B truy cập endpoint cục bộ. Nếu artifact đã có trong cache của proxy B và còn được xem là hợp lệ theo chính sách cache, Nexus trả nội dung từ vùng B. Nếu chưa có, proxy B gửi request đến group ở Region A, lấy artifact rồi lưu cache để phục vụ các lần tải sau. Region C hoạt động tương tự. Group repository giúp client dùng một endpoint theo định dạng, trong khi các repository hosted và proxy thành viên được quản trị ở phía sau.

Ví dụ, Region A có thể công bố các endpoint `maven-public`, `npm-public` và `docker-public`. Region B tạo proxy tương ứng trỏ đến các endpoint này, sau đó tạo group cục bộ để client chỉ cần biết URL của Region B. Maven, npm và Docker vẫn cần repository đúng định dạng; một group Maven không thể thay thế group npm hoặc Docker.

### 2.1. Khi nào proxy vùng phù hợp?

Proxy vùng phù hợp khi phần lớn lưu lượng là đọc, nhiều nhóm tải lặp lại cùng dependency, hoặc đường truyền từ vùng xa đến kho trung tâm có độ trễ cao. Mô hình này giảm số lượt tải lặp qua liên vùng, phân tán tải đọc và giữ một nguồn phát hành có thẩm quyền tại trung tâm. Nó cũng hữu ích cho môi trường triển khai hạn chế truy cập Internet: workload chỉ cần truy cập Nexus cục bộ đã được kiểm soát.

Tài liệu Sonatype mô tả star pattern như một máy chủ trung tâm và các máy chủ vùng lấy artifact từ máy chủ đó. Với proxy nodes dùng để mở rộng tải đọc trong cùng một data center hoặc availability zone, Sonatype khuyến nghị đặt các proxy gần primary node để giảm độ trễ. Đây là hai cách áp dụng proxy cho hai nhu cầu khác nhau: phân phối liên vùng và mở rộng lớp đọc trong cùng vùng.

### 2.2. Giới hạn của cache

Proxy repository là cache theo nhu cầu, không phải bản sao đầy đủ được tạo ngay khi cấu hình. Một artifact chỉ được cache sau khi có request hoặc được đưa đến instance bằng một cơ chế chủ động khác. Vì vậy cần đánh giá hai trạng thái:

- **Cache nóng (warm cache):** artifact thường dùng đã được tải và còn được giữ lại. Các request tiếp theo có thể được phục vụ tại vùng gần client.
- **Cache lạnh (cold cache):** instance mới, cache vừa bị dọn hoặc artifact chưa từng được yêu cầu. Request đầu tiên phải đi qua upstream; nếu upstream không truy cập được thì artifact đó không thể được lấy chỉ nhờ proxy.

Cache của các proxy node độc lập không tự động dùng chung. Nếu load balancer phân phối request sang một node có cache lạnh, node đó có thể phải tải artifact từ primary dù một node khác trong cùng pool đã có bản cache. Khi nhân bản hoặc thêm proxy node, cần tính đến thời gian làm nóng cache, phân bố request và dung lượng ổ đĩa. Sonatype mô tả việc clone một proxy node đã có cache bằng backup/restore hoặc snapshot hạ tầng như một cách giảm thời gian làm nóng; cần thử nghiệm quy trình này với phiên bản và nền tảng đang chạy.

Proxy node trong kiến trúc scaling cần độc lập với primary và các proxy peer. Không dùng chung blob storage, application folder hoặc external database giữa các proxy node theo mô hình này. Mỗi proxy cần có cấu hình repository tương ứng với endpoint người dùng được phép truy cập ở primary. Nếu primary thay đổi repository, các proxy cần được cập nhật đồng bộ; có thể dùng Repositories REST API để tự động hóa việc thêm, sửa và xóa cấu hình.

### 2.3. Điều chỉnh cache age và negative cache

Ba thiết lập cache cần được hiểu trước khi đặt TTL:

| Thiết lập | Ý nghĩa | Hệ quả khi đặt quá dài | Hệ quả khi đặt quá ngắn |
|---|---|---|---|
| Maximum Component Age | Khoảng thời gian Nexus có thể dùng component đã cache trước khi kiểm tra lại remote | Thay đổi ở upstream có thể được nhận biết muộn | Tăng request kiểm tra upstream và phụ thuộc mạng |
| Maximum Metadata Age | Thời gian dùng metadata đã cache, ví dụ danh sách version hoặc chỉ mục package | Version mới có thể chưa xuất hiện ở client | Metadata được hỏi lại thường xuyên, tăng tải và độ trễ |
| Not Found Cache / Negative Cache TTL | Thời gian lưu kết quả không tìm thấy artifact (HTTP 404) | Artifact vừa được publish có thể tiếp tục bị xem là không tồn tại đến khi cache hết hạn hoặc bị invalidate | Nhiều request lặp cho artifact không tồn tại có thể đi lên upstream |

Không có một TTL tối ưu cho mọi repository. Dependency bên thứ ba ít thay đổi có thể chấp nhận thời gian metadata dài hơn. Repository phát hành nội bộ, nơi version mới xuất hiện thường xuyên, cần metadata được làm mới nhanh hơn. Nếu một pipeline vừa publish một version nhưng build khác vẫn nhận 404, hãy kiểm tra negative cache và metadata age trước khi kết luận artifact bị mất.

Trong kiến trúc proxy nodes mà Sonatype mô tả, negative cache thường được giữ ở giá trị mặc định; khi publish version mới thường xuyên, có thể giảm Maximum Metadata Age hoặc đặt bằng 0 để proxy kiểm tra primary thường xuyên hơn. Sau khi thay đổi TTL, hãy đo request outbound, cache hit/miss, độ trễ và tỷ lệ lỗi để xác nhận tác động. Không nên đặt mọi TTL về 0 theo thói quen vì điều đó có thể biến cache thành lớp chuyển tiếp tạo thêm request đến upstream.

### 2.4. Cleanup và tính sẵn sàng khi upstream lỗi

Proxy vùng thường không phải system of record cho artifact. Vì vậy có thể áp dụng cleanup policy tích cực hơn ở proxy so với hosted repository trung tâm. Tuy nhiên, nếu mục tiêu là duy trì khả năng tải trong một khoảng gián đoạn upstream, cleanup không được xóa các dependency quan trọng trước khi chúng được thay thế hoặc có kế hoạch phân phối khác.

Hãy xác định tập artifact cần sẵn sàng trong sự cố: dependency của các nhánh đang phát hành, image nền của workload production, plugin build và công cụ triển khai. Có thể dùng lịch build đại diện để làm nóng cache, hoặc cân nhắc Content Replication khi cần chủ động đưa một tập artifact được chọn đến vùng đích. Kiểm thử cả trường hợp cache nóng và cache lạnh; không suy ra rằng proxy sẽ luôn trả mọi nội dung cũ khi remote mất kết nối. Cách xử lý artifact đã quá hạn cần được xác nhận trên phiên bản đang sử dụng.

## 3. Content Replication: đưa artifact đến trước

Proxy cache thông thường chỉ lấy artifact khi có request. Content Replication giải quyết tình huống một artifact cần có sẵn tại vùng đích trước khi build hoặc triển khai bắt đầu. Theo mô hình Sonatype, artifact mới được publish ở repository hosted nguồn; task replication trên instance đích chạy theo lịch, phát hiện asset mới và gửi proxy request để kéo asset về trước. Client tại vùng đích sau đó đọc artifact từ repository cục bộ.

```mermaid
sequenceDiagram
  participant CI as CI/CD Region A
  participant S as Hosted repository nguồn
  participant T as Proxy repository đích Region B
  participant B as Build/Deploy Region B
  CI->>S: Publish artifact đã được kiểm tra
  Note over T: Replication task chạy theo lịch
  T->>S: Request các asset mới cần sao chép
  S-->>T: Trả artifact qua HTTP
  T->>T: Lưu artifact vào cache cục bộ
  B->>T: Pull dependency hoặc image
  T-->>B: Trả artifact tại Region B
```

Content Replication đặc biệt hữu ích cho artifact phát hành nội bộ có kích thước lớn, image container được triển khai đồng loạt hoặc bộ dependency cần sẵn sàng trước một đợt release. Nó giảm khả năng build/deploy ở vùng xa phải chờ một lượt tải lớn qua liên vùng đúng thời điểm cao tải.

### 3.1. Điều kiện và giới hạn

Theo tài liệu Content Replication Pattern của Sonatype, cần kiểm tra các điều kiện sau trước khi thiết kế:

- Tính năng yêu cầu Nexus Repository Pro; edition Pro+ và Enterprise cũng liệt kê khả năng Pro tương ứng.
- Cả instance nguồn và đích đều phải dùng PostgreSQL.
- Hai instance phải chạy cùng phiên bản Nexus Repository.
- Repository nguồn phải là hosted repository và không được là writable member của group repository.
- Repository đích phải là proxy repository.
- Kết nối mạng giữa hai instance cần băng thông cao; phải chọn lọc repository cần replication vì dữ liệu lớn có thể tiêu thụ đáng kể băng thông.

Tài liệu tính năng mô tả task đích chạy định kỳ (ví dụ chu kỳ mỗi phút) để tìm asset mới. Đây là phân phối chủ động theo lịch, không có nghĩa mọi thay đổi ở nguồn lập tức xuất hiện ở đích. Khi cần triển khai ngay sau publish, pipeline phải xác nhận artifact đã có ở đích hoặc chờ task hoàn tất trước khi chuyển bước.

Content Replication không phải DR. Nó không thay thế bản sao database, cấu hình, quyền truy cập, trạng thái repository hay quy trình khôi phục toàn bộ Nexus. Tài liệu Sonatype cũng nêu rõ pattern này không phù hợp cho disaster recovery. Nếu mục tiêu là phục hồi sau mất region, cần một thiết kế DR riêng cho database và blob store.

### 3.2. Phân biệt các loại sao chép

Từ “replication” có thể chỉ nhiều luồng dữ liệu khác nhau. Cần ghi rõ đối tượng được sao chép và mục tiêu của nó trong tài liệu vận hành.

| Loại | Dữ liệu được sao chép | Dùng để | Không tự giải quyết |
|---|---|---|---|
| Proxy cache | Artifact được request từ upstream | Giảm lượt tải lặp và độ trễ đọc | Đưa trước mọi artifact chưa được yêu cầu |
| Content Replication | Asset được chọn từ hosted repository nguồn sang proxy repository đích | Chuẩn bị artifact cho nhóm ở vùng khác | Khôi phục database, cấu hình, identity hoặc toàn bộ site |
| Blob/object storage replication | Object/blob ở lớp lưu trữ, ví dụ S3 bucket | Có bản dữ liệu lưu trữ ở vùng khác | Đồng bộ metadata trong PostgreSQL hoặc tự chuyển endpoint ứng dụng |
| PostgreSQL replication | Metadata và trạng thái database | Chuẩn bị database replica cho DR | Đảm bảo blob store đã đồng bộ cùng thời điểm |
| HA cluster | Các node cùng truy cập database và blob store dùng chung | Chuyển request khỏi node ứng dụng bị lỗi | Chống mất toàn bộ region hoặc lỗi logic/xóa nhầm |

Một DR liên vùng cần database và blob store cùng đạt trạng thái nhất quán đủ để khởi động dịch vụ. Có thể có blob được sao chép nhưng database chưa cập nhật, hoặc database đã ghi nhận asset mà blob tương ứng chưa đến vùng đích. Đây là lý do cần theo dõi replication lag và chạy bước kiểm tra/repair consistency theo hướng dẫn của Sonatype sau khi failover.

## 4. High Availability trong phạm vi một vùng

HA giúp Nexus tiếp tục nhận request khi một node ứng dụng bị lỗi. Mô hình triển khai HA hiện hành dùng nhiều Nexus Repository node, load balancer, external PostgreSQL và blob store mà các node đang hoạt động cùng truy cập. Các node phải đáp ứng yêu cầu tài nguyên, chạy cùng phiên bản và có cấu hình tương thích. Khi một node ngừng hoạt động, load balancer chuyển traffic sang các node còn khỏe.

```mermaid
flowchart TB
  CLIENT[CI/CD, developers, runtime]
  LB[Load balancer]
  subgraph DC[Region / data center duy nhất]
    N1[Nexus node 1]
    N2[Nexus node 2]
    N3[Nexus node 3]
    DB[(External PostgreSQL)]
    BLOB[(Shared blob store)]
    N1 --- DB
    N2 --- DB
    N3 --- DB
    N1 --- BLOB
    N2 --- BLOB
    N3 --- BLOB
  end
  CLIENT --> LB
  LB --> N1
  LB --> N2
  LB --> N3
```

Theo yêu cầu HA do Sonatype công bố, HA deployment cần Nexus Repository Pro, load balancer, external PostgreSQL và blob store có thể truy cập từ các node. Các node được triển khai trên các máy chủ riêng. HA được giới hạn trong một data center; triển khai các node của cùng cụm qua nhiều region có thể tạo độ trễ database lớn và rủi ro mất dữ liệu. Để phục vụ region khác, dùng mô hình phân phối vùng, federation hoặc kiến trúc DR phù hợp thay vì kéo cụm HA qua khoảng cách địa lý.

HA giảm gián đoạn khi node ứng dụng lỗi, nhưng database, blob store, network và load balancer vẫn là các thành phần cần thiết kế dự phòng. Nếu database hoặc storage dùng chung bị lỗi, nhiều node ứng dụng có thể cùng mất khả năng phục vụ. Cũng cần backup riêng vì HA có thể đồng bộ cả thao tác xóa nhầm hoặc dữ liệu đã hỏng đến mọi node.

## 5. Disaster Recovery giữa các site hoặc region

DR xử lý sự cố vượt quá phạm vi một node hoặc một cụm, chẳng hạn mất data center, mất region cloud, hỏng database hoặc mất blob store. Hai chỉ số cần thống nhất với chủ dịch vụ trước khi chọn giải pháp:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường đo bằng khoảng thời gian kể từ điểm dữ liệu phục hồi gần nhất.
- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục dịch vụ đến trạng thái có thể sử dụng, có thể bao gồm giai đoạn chỉ đọc trước khi khôi phục đầy đủ.

Ví dụ, nếu pipeline phát hành artifact liên tục và RPO là 5 phút, backup mỗi ngày không đáp ứng yêu cầu. Nếu RTO là 15 phút, quy trình khôi phục thủ công một máy chủ đơn lẻ có thể không đạt mục tiêu. RPO/RTO phải được dùng để quyết định tần suất backup, độ trễ replication chấp nhận được, mức tự động hóa và chi phí hạ tầng.

### 5.1. Backup và restore

Nexus Repository lưu nội dung artifact trong blob store và lưu metadata/cấu hình trong database. Backup chỉ database hoặc chỉ blob store đều không đủ. Hai phần cần được bảo vệ tại các thời điểm gần nhau để khi restore, metadata không trỏ đến blob không tồn tại và blob không bị thiếu metadata tương ứng.

Kế hoạch backup nên bao gồm:

1. Database đang sử dụng, theo quy trình backup tương ứng với PostgreSQL hoặc H2.
2. Blob store chứa artifact, gồm file storage hoặc object storage theo hạ tầng triển khai.
3. Cấu hình Nexus, thông tin triển khai, chứng thư, secret và các thành phần phụ trợ cần thiết để dựng lại dịch vụ.
4. Bản backup ở vị trí tách biệt với site chính, có kiểm soát quyền truy cập và thời hạn lưu giữ.
5. Lịch restore thử nghiệm để đo RTO thực tế và kiểm tra khả năng đọc artifact sau phục hồi.

Với PostgreSQL, dùng công cụ backup/restore native của PostgreSQL hoặc dịch vụ cloud tương ứng. Với H2, tuân thủ quy trình backup được hỗ trợ; một số thao tác cần dừng Nexus hoặc tạm ngưng ghi. Khi backup blob store riêng, cần tránh backup trùng dữ liệu nếu thư mục blob đã được loại trừ khỏi bản backup data directory tổng thể.

### 5.2. Site dự phòng dạng cold standby

Mô hình DR site có một node standby ở data center hoặc cloud region khác. Khi site chính gặp sự cố, đội vận hành dựng hoặc khởi động Nexus ở site dự phòng, phục hồi database và blob store phù hợp rồi chuyển traffic sang endpoint mới. Mô hình này dễ hiểu và có thể kiểm soát chi phí, nhưng RTO có thể dài vì nhiều bước phải thực hiện khi sự cố đã xảy ra. Tài liệu Sonatype nêu external PostgreSQL là điều kiện tiên quyết cho pattern DR site được mô tả và yêu cầu phải kiểm thử trước khi dùng trong production.

### 5.3. Cross-region DR với PostgreSQL và object storage

Một ví dụ cụ thể trong tài liệu Sonatype sử dụng AWS: region chính chạy active Nexus cluster với RDS PostgreSQL; region phụ có cluster ở trạng thái passive, PostgreSQL read replica và bucket S3 tương ứng. S3 replication và PostgreSQL replication duy trì bản dữ liệu ở region phụ. Khi chuyển vùng, runbook cần xác nhận database replication đã bắt kịp, xác nhận S3 không còn object ở trạng thái pending, dừng hệ thống chính để tránh hai phía cùng ghi, promote database replica rồi mới khởi động Nexus ở region phụ.

Sau khi khởi động, trạng thái database và blob store vẫn cần được kiểm tra. Sonatype hướng dẫn chạy tác vụ Verify and Repair Data Consistency để so sánh database với blob store trong khoảng thời gian sự cố và lập kế hoạch sửa chênh lệch. Sau bước đồng bộ, có thể cần chạy tác vụ rebuild browse/search hoặc reconcile metadata của định dạng như npm và Yum. Tên tác vụ có thể thay đổi theo phiên bản; từ Nexus Repository 3.84.0, Sonatype đổi tên một số tác vụ data repair, vì vậy phải đối chiếu giao diện và tài liệu đúng phiên bản.

Kiến trúc AWS này là một ví dụ triển khai dùng dịch vụ hạ tầng cụ thể, không phải cấu hình DR tự động áp dụng nguyên xi cho mọi cloud hoặc on-premises. Với nhà cung cấp khác, cần thiết kế tương đương cho PostgreSQL, object storage, network, secrets, DNS và quy trình promote/failback. Nếu dùng S3 replication hai chiều, phải kiểm tra versioning, replication metrics và delete-marker replication; nếu bỏ sót delete marker, bucket dự phòng có thể giữ lại object đã bị xóa ở nguồn.

## 6. Chọn mô hình theo nhu cầu và edition

Không có một kiến trúc duy nhất tối ưu cho mọi tổ chức. Hãy bắt đầu từ phạm vi sự cố cần chịu được và luồng dữ liệu cần phục vụ.

| Nhu cầu | Mô hình nên đánh giá | Điều cần xác nhận |
|---|---|---|
| Nhóm ở xa thường xuyên tải cùng dependency | Star pattern với proxy repository vùng | Cache hit rate, độ trễ đến primary, cache cold và cleanup policy |
| Một đợt release cần artifact có sẵn tại nhiều vùng trước giờ triển khai | Content Replication | Pro, PostgreSQL ở cả hai đầu, cùng phiên bản, source hosted, target proxy, băng thông và độ trễ task |
| Một node Nexus lỗi nhưng dịch vụ trong cùng data center phải tiếp tục chạy | HA cluster | Pro, external PostgreSQL, shared blob store, load balancer, năng lực và kiểm thử failover |
| Mất toàn bộ data center hoặc cloud region | DR site hoặc cross-region DR | RPO/RTO, database và blob replication, runbook failover/failback, data repair |
| Nhiều vùng cùng phát hành và cần chia sẻ một phần artifact | Bi-directional proxying hoặc federated repositories | Quyền ghi, namespace, cấu trúc repository, cleanup và phục hồi độc lập từng vùng |

Edition và phiên bản ảnh hưởng trực tiếp đến khả năng triển khai. Ma trận Sonatype hiện hành liệt kê HA/clustering và Disaster Recovery Replication ở Pro, Pro+ và Enterprise; Community Edition không có hai khả năng này. Content Replication được Sonatype mô tả là tính năng Pro. Proxy repository là chức năng nền tảng để tạo cache; tài liệu ma trận không liệt kê “regional proxy” như một entitlement riêng. Dù vậy, cần kiểm tra loại repository, phiên bản và giới hạn sử dụng của bản cài đặt thực tế trước khi chốt thiết kế.

| Khả năng | Community Edition | Pro | Pro+ / Enterprise |
|---|---|---|---|
| Proxy repository và mô hình cache vùng | Có thể xây dựng từ repository proxy cơ bản; kiểm tra format/version | Có | Có |
| Content Replication | Không | Có | Có |
| HA và clustering | Không | Có | Có |
| Disaster Recovery Replication theo ma trận edition | Không | Có | Có |

Không nên đánh giá chỉ dựa vào tên gói license. Cần ghi lại edition, phiên bản chính xác, loại database, loại blob store và mô hình triển khai. Tài liệu tính năng được Sonatype cập nhật theo thời gian; ma trận hiện hành trong tài liệu tham khảo ở cuối bài có ngày sửa đổi 05-11-2026. Khi nâng cấp hoặc chuyển edition, hãy đối chiếu release notes và feature matrix tại thời điểm triển khai.

Nếu nhiều nhóm ở các region khác nhau cùng publish, star pattern một chiều có thể không đáp ứng. Bi-directional proxying hoặc federated repositories cho phép các site lấy nội dung từ nhau theo nhu cầu và chia sẻ một phần artifact. Mô hình federation đòi hỏi cấu trúc repository tương ứng giữa các site, quản lý quyền và user token riêng, cleanup độc lập, và tăng độ phức tạp khi có nhiều định dạng hoặc nhiều vùng. Mỗi region vẫn cần kế hoạch resiliency và recovery riêng.

## 7. Ví dụ thiết kế cho chuỗi CI/CD nhiều vùng

Giả sử tổ chức có một vùng phát hành trung tâm và hai vùng build/deploy. Nexus trung tâm quản lý artifact nội bộ Maven, package npm và image Docker; đồng thời proxy các nguồn public đã được cho phép. Hai vùng từ xa có nhu cầu đọc cao nhưng chỉ vùng trung tâm được quyền publish release chính thức.

Một thiết kế có thể triển khai theo các bước sau:

1. **Chuẩn hóa endpoint tại trung tâm.** Tạo hosted repository cho artifact nội bộ theo từng format; tạo proxy repository cho nguồn public; gom các repository được phép đọc vào group endpoint theo format. Đặt routing rule và quyền truy cập phù hợp để kiểm soát namespace và nguồn tải.
2. **Tạo proxy tại mỗi vùng.** Tạo proxy repository tương ứng trỏ đến group endpoint ở trung tâm. Nếu cần endpoint đơn giản cho client, tạo group cục bộ theo format. Cấu hình DNS/TLS và firewall để client chỉ truy cập endpoint vùng.
3. **Cấu hình client theo vùng.** Maven, npm và Docker dùng URL vùng gần nhất. Ví dụ Maven có thể dùng mirror trong `settings.xml`:

   ```xml
   <settings>
     <mirrors>
       <mirror>
         <id>nexus-region-b</id>
         <mirrorOf>*</mirrorOf>
         <url>https://nexus-b.example.net/repository/maven-public/</url>
       </mirror>
     </mirrors>
   </settings>
   ```

   Cấu hình thực tế cần tính đến repository plugin, repository nội bộ và chính sách mirror của dự án; không sao chép nguyên ví dụ vào mọi build mà chưa kiểm tra.
4. **Chọn artifact cần đưa trước.** Nếu một image hoặc release artifact phải có mặt tại vùng B trước rollout, đánh giá Content Replication với source là hosted repository và target là proxy repository. Chỉ chọn các repository và artifact có nhu cầu rõ ràng để tránh sao chép toàn bộ nội dung không cần thiết.
5. **Tách yêu cầu HA và DR.** Nếu Nexus trung tâm là dịch vụ trọng yếu, đánh giá HA trong cùng region và DR sang region thứ hai. Proxy vùng giúp đọc nhanh hơn, nhưng không thay thế endpoint DR khi vùng trung tâm mất hoàn toàn.
6. **Đo trước khi mở rộng.** Thu thập cache hit/miss, request inbound/outbound, thời gian tải p50/p95, tỷ lệ lỗi, dung lượng blob store, độ trễ database và replication lag. Dùng dữ liệu này để quyết định số proxy node, dung lượng cache, TTL và tần suất replication.

Với Docker, cần kiểm thử cả manifest và các layer của image; một manifest đã cache không đảm bảo tất cả layer cần thiết đều có ở vùng đích. Với Maven và npm, kiểm tra metadata/version list cùng artifact file. Build thành công trên cache nóng nhưng thất bại trên cache lạnh là dấu hiệu cần xem lại phụ thuộc upstream hoặc kế hoạch prefetch.

## 8. Kiểm thử failover và vận hành

Một kiến trúc chỉ được xem là đáp ứng yêu cầu khi có thể chứng minh bằng kiểm thử. Mỗi bài test nên ghi lại thời điểm bắt đầu, phạm vi sự cố, hành động, thời gian phục hồi, dữ liệu có thể bị mất và kết quả xác minh artifact.

| Kịch bản | Cách kiểm thử | Kết quả cần quan sát |
|---|---|---|
| Proxy vùng mới, cache lạnh | Tạo proxy test hoặc dọn cache trong môi trường thử nghiệm, sau đó chạy build đại diện | Request đầu tiên đi upstream; ghi nhận thời gian tải và lỗi khi upstream không sẵn sàng |
| Proxy vùng, cache nóng | Tải trước dependency/image rồi tạm chặn upstream trong môi trường thử nghiệm | Xác định artifact nào vẫn đọc được, artifact nào bị lỗi do cache age hoặc thiếu metadata |
| Một proxy node bị lỗi | Dừng một node trong pool và tiếp tục tải artifact | Load balancer loại node lỗi; đo gián đoạn và tỷ lệ cache miss ở node còn lại |
| Primary repository gián đoạn | Chặn kết nối từ proxy vùng đến primary | Xác nhận giới hạn thực tế của cache và khả năng build; không giả định mọi artifact đều còn khả dụng |
| Content Replication bị trễ | Tạo artifact mới ở source và quan sát target trước/sau task | Đo thời gian từ publish đến khi artifact có thể tải tại target; kiểm tra cảnh báo khi quá ngưỡng |
| Một node trong HA cluster lỗi | Dừng một node theo quy trình thử nghiệm | Load balancer chuyển traffic; các thao tác đọc/ghi hợp lệ tiếp tục sau thời gian gián đoạn mục tiêu |
| Mất region chính | Thực hiện DR game day theo runbook đã duyệt | Đo RPO/RTO, xác nhận database/blob store, quyền truy cập, TLS, endpoint và pipeline hoạt động tại site phụ |
| Restore từ backup | Khôi phục vào môi trường cô lập | Kiểm tra tính toàn vẹn database/blob, tìm kiếm, browse, download và metadata theo định dạng |

### 8.1. Các chỉ số cần theo dõi

- **Tính sẵn sàng endpoint:** tỷ lệ health check thành công, thời gian phản hồi và số lần failover.
- **Hiệu quả cache:** cache hit/miss, request inbound so với outbound, dung lượng sử dụng và tốc độ tăng trưởng cache. Sonatype mô tả cách tính cache hit/miss từ dữ liệu tại metrics endpoint `./service/metrics/data`.
- **Chất lượng kết nối:** độ trễ giữa client và proxy vùng, giữa proxy vùng và primary, số timeout, HTTP 4xx/5xx và lỗi DNS/TLS.
- **Database và storage:** trạng thái PostgreSQL, connection pool, dung lượng blob store, lỗi I/O, object replication pending và database replica lag.
- **Độ trễ phân phối:** thời gian từ publish ở source đến khi artifact sẵn sàng ở target; số artifact quan trọng còn thiếu tại vùng đích.
- **Mức đáp ứng mục tiêu:** RPO/RTO đo được trong lần kiểm thử gần nhất và thời điểm lần kiểm thử tiếp theo.

### 8.2. Runbook xử lý sự cố

Khi build hoặc deploy không tải được artifact, trước tiên xác định lỗi nằm ở client, proxy vùng, primary, nguồn remote hay lớp database/storage. Kiểm tra DNS, TLS, quyền truy cập, health endpoint, log và request ID trước khi chuyển traffic. Nếu proxy vùng lỗi, chuyển client sang proxy khỏe khác hoặc endpoint trung tâm theo quy trình đã định; cần tính đến cache lạnh và tải phát sinh lên primary.

Nếu primary mất kết nối, xác định artifact nào đã có trong cache và liệu metadata còn hợp lệ. Không thay đổi TTL hàng loạt trong lúc sự cố nếu chưa hiểu tác động, vì thao tác đó có thể tạo đợt request dồn lên upstream. Với artifact quan trọng còn thiếu, dùng quy trình phát hành dự phòng đã được kiểm chứng hoặc chờ khôi phục nguồn có thẩm quyền.

Nếu phải chuyển sang DR region, tuân thủ trình tự dừng ghi ở site chính, xác nhận replication đã đạt ngưỡng, promote database, xác nhận blob store, khởi động Nexus, chạy data consistency repair và chuyển endpoint. Trước failback, đồng bộ dữ liệu theo chiều ngược lại và xác nhận không còn writer hoạt động ở site phụ. Chỉ chuyển traffic về site chính sau khi database và blob store đã nhất quán và các kiểm tra đọc/ghi đạt yêu cầu.

## 9. Những lỗi thiết kế thường gặp

1. **Coi cache proxy là bản sao dự phòng đầy đủ.** Cache chỉ chứa những gì đã được tải hoặc được đưa đến; nó không bao gồm đầy đủ database, cấu hình và quyền truy cập của Nexus.
2. **Dùng Content Replication thay cho DR.** Content Replication phục vụ phân phối artifact; nó không khôi phục trạng thái toàn hệ thống và được Sonatype nêu rõ là không phù hợp cho DR.
3. **Triển khai HA cluster xuyên region.** HA của Nexus Repository yêu cầu các node trong cùng data center do phụ thuộc database độ trễ thấp. Dùng proxy/federation cho phân phối vùng và thiết kế DR riêng cho sự cố liên vùng.
4. **Chỉ backup database hoặc blob store.** Hai phần có liên kết metadata; cần backup gần cùng thời điểm và thử restore thực tế.
5. **Đặt TTL giống nhau cho mọi repository.** Metadata của dependency ổn định và metadata của repository phát hành liên tục có yêu cầu khác nhau.
6. **Dọn cache mà không tính đến outage window.** Cleanup quá mạnh có thể xóa artifact cần thiết đúng lúc upstream không truy cập được.
7. **Bật replication cho toàn bộ repository.** Điều này làm tăng băng thông, thời gian đồng bộ và chi phí lưu trữ. Chọn tập artifact theo nhu cầu triển khai.
8. **Bỏ qua nhất quán database/blob store sau failover.** Replication ở hai lớp có thể có độ trễ khác nhau; cần chạy bước data repair và kiểm tra metadata sau phục hồi.
9. **Không kiểm tra quyền và cấu hình giữa các site.** Proxy node hoặc region mới có thể thiếu role, privilege, content selector, user token, chứng thư hoặc cấu hình repository tương ứng.
10. **Chỉ kiểm thử node failure.** Cần kiểm thử cả mất upstream, mất primary, mất region, database lỗi, storage lỗi, restore và failback.

## 10. Quy trình ra quyết định

Khi đánh giá một đề xuất proxy vùng, replication hoặc dự phòng, hãy đi theo trình tự sau:

1. Xác định đối tượng cần bảo vệ: artifact read path, publish path, node ứng dụng, database, blob store hay toàn bộ region.
2. Chốt RPO/RTO cho từng lớp dịch vụ và xác định thời gian gián đoạn tối đa mà pipeline có thể chấp nhận.
3. Xác định mô hình ghi: một vùng trung tâm là system of record, hay nhiều vùng cùng publish và chia sẻ artifact.
4. Chọn proxy vùng nếu mục tiêu là tăng tốc đọc; chọn Content Replication nếu cần prefetch artifact; chọn HA cho lỗi node trong một region; chọn DR cho sự cố site/region.
5. Kiểm tra edition, phiên bản Nexus, PostgreSQL, blob store, băng thông, DNS, TLS, IAM và yêu cầu hạ tầng.
6. Thiết kế cache/cleanup/replication scope và ghi rõ artifact nào phải có sẵn trong từng vùng.
7. Viết runbook failover, failback và data repair; chỉ định người chịu trách nhiệm và tiêu chí chuyển traffic.
8. Chạy game day, đo RPO/RTO, kiểm tra build/deploy với Maven, npm và Docker, sau đó cập nhật thiết kế theo kết quả.

Một quyết định tốt cần nói rõ kiến trúc bảo vệ được sự cố nào, artifact nào vẫn có thể truy cập, thao tác publish có còn hoạt động không, và điều kiện nào buộc phải chuyển sang DR. Khi những câu trả lời này được ghi thành tiêu chí đo được, nhóm vận hành có thể cân bằng tốc độ phân phối, mức sẵn sàng, độ phức tạp và chi phí dựa trên nhu cầu thật của chuỗi build và phát hành.

## Tài liệu tham khảo

- [Sonatype - Repository Types](https://help.sonatype.com/en/repository-types.html): cách hoạt động của hosted, proxy và group repository.
- [Sonatype - Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): vị trí proxy node, tính độc lập, cache, load balancer và giới hạn tìm kiếm.
- [Sonatype - Star Pattern](https://help.sonatype.com/en/star-pattern.html): mô hình hub-and-spoke cho các vùng địa lý.
- [Sonatype - Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum Component Age, Maximum Metadata Age và negative cache.
- [Sonatype - Content Replication Pattern](https://help.sonatype.com/en/content-replication-pattern.html): điều kiện, mục tiêu và giới hạn của Content Replication.
- [Sonatype - Nexus Repository Professional Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): mô tả tính năng Content Replication và HA trong Pro.
- [Sonatype - Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html): điều kiện license, database, storage, load balancer và phạm vi data center của HA.
- [Sonatype - Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): ma trận khả năng theo edition; trang được cập nhật ngày 05-11-2026.
- [Sonatype - Resiliency](https://help.sonatype.com/en/resiliency-and-high-availability.html): RPO, RTO, HA, backup, monitoring và failure scenarios.
- [Sonatype - Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) và [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): phạm vi backup database và blob store.
- [Sonatype - Cross-Region Disaster Recovery](https://help.sonatype.com/en/cross-region-disaster-recovery.html): ví dụ DR liên vùng dùng PostgreSQL và S3 trên AWS.
- [Sonatype - Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): kiểm tra và sửa chênh lệch giữa database và blob store.
