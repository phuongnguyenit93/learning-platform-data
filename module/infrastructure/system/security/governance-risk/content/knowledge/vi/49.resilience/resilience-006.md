# Tập trung phụ thuộc

Tập trung phụ thuộc (dependency concentration) là tình trạng nhiều dịch vụ, hệ thống hoặc quy trình của tổ chức cùng dựa vào một số ít thành phần, năng lực, nhà cung cấp hoặc failure domain. Khi một điểm phụ thuộc chung gặp sự cố, bị xâm phạm, mất khả năng cung cấp hoặc không thể truy cập, nhiều hoạt động có thể bị ảnh hưởng đồng thời.

Trong module **SECURITY_GOVERNANCE_RISK**, quản trị tập trung phụ thuộc là một phần của resilience governance. Tổ chức cần hiểu các phụ thuộc trực tiếp và gián tiếp, nhận diện nguyên nhân chung, đo mức phơi lộ của dịch vụ trọng yếu, đánh giá khả năng thay thế và kiểm chứng rằng phương án dự phòng thực sự độc lập. Mục tiêu là duy trì năng lực thiết yếu khi một thành phần hoặc một nhóm thành phần cùng gặp sự cố.

Tập trung phụ thuộc không chỉ là có một nhà cung cấp chiếm tỷ trọng lớn. Một tổ chức có thể mua dịch vụ từ nhiều nhà cung cấp nhưng tất cả cùng dùng một nền tảng cloud, một dịch vụ định danh, một tuyến mạng, một hệ thống quản lý khóa hoặc một nhóm chuyên gia vận hành. Bề ngoài có nhiều lựa chọn, nhưng một sự cố tại điểm chung vẫn có thể làm gián đoạn tất cả.

Câu hỏi quản trị cốt lõi là: **Những dịch vụ và mục tiêu nào sẽ cùng bị ảnh hưởng nếu một phụ thuộc chung không còn sẵn sàng, mất tính toàn vẹn hoặc bị xâm phạm; và tổ chức có thể duy trì hoặc khôi phục các năng lực đó trong thời gian chấp nhận được hay không?**

## 1. Vai trò của tập trung phụ thuộc trong resilience

Resilience là khả năng chuẩn bị, chống chịu, thích ứng, phục hồi và tiếp tục cung cấp các hoạt động quan trọng khi có gián đoạn. Một tổ chức khó đạt được khả năng này nếu không hiểu các phụ thuộc tạo nên dịch vụ.

Phân tích tập trung phụ thuộc giúp:

- Nhận diện điểm lỗi đơn và nguyên nhân chung có thể ảnh hưởng nhiều dịch vụ.
- Hiểu tác động dây chuyền giữa công nghệ, dữ liệu, con người và nhà cung cấp.
- Đánh giá tính độc lập của hạ tầng chính và dự phòng.
- Xác định năng lực cần duy trì khi một nhà cung cấp hoặc nền tảng ngừng hoạt động.
- Ưu tiên đầu tư vào dự phòng, đa dạng hóa và khả năng chuyển đổi.
- Thiết kế kịch bản stress test và diễn tập phục hồi.
- Hỗ trợ quyết định chấp nhận tập trung có điều kiện hoặc giảm phụ thuộc.
- Cung cấp bằng chứng cho BIA, risk register và kế hoạch liên tục.

Một dịch vụ có thể đạt SLA cao trong điều kiện bình thường nhưng vẫn dễ bị gián đoạn diện rộng nếu các thành phần dự phòng cùng phụ thuộc một failure domain. Vì vậy, resilience cần được đánh giá qua kịch bản thất bại và khả năng duy trì chức năng, không chỉ qua số liệu uptime.

## 2. Phân biệt dependency concentration với các khái niệm liên quan

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Dependency | Thành phần hoặc năng lực mà dịch vụ cần để hoạt động | Ứng dụng cần DNS và cơ sở dữ liệu |
| Dependency concentration | Nhiều dịch vụ cùng phụ thuộc một số ít thành phần hoặc failure domain | Nhiều ứng dụng cùng dùng một hệ thống định danh |
| Single point of failure | Một thành phần mà khi lỗi có thể làm mất chức năng quan trọng do thiếu phương án thay thế hữu hiệu | Một gateway duy nhất không có dự phòng |
| Common-cause failure | Một nguyên nhân có thể làm nhiều thành phần cùng thất bại | Mất điện ảnh hưởng cả hai cụm máy chủ cùng địa điểm |
| Vendor concentration | Phụ thuộc tập trung vào nhà cung cấp hoặc nhóm nhà cung cấp | Phần lớn dịch vụ trọng yếu dùng một CSP |
| Correlated failure | Các lỗi có xu hướng xảy ra cùng nhau do phụ thuộc hoặc điều kiện chung | Hai vùng dự phòng cùng chịu ảnh hưởng của một control plane |
| Systemic risk | Rủi ro lan rộng trong một hệ sinh thái hoặc mạng lưới | Sự cố nền tảng dùng chung ảnh hưởng nhiều tổ chức |
| Resilience | Khả năng duy trì, thích ứng và phục hồi | Chuyển workload sang môi trường thay thế đã kiểm thử |

Các khái niệm có liên quan nhưng không đồng nghĩa. Một điểm lỗi đơn là trường hợp phụ thuộc tập trung có thể quan sát rõ; dependency concentration có thể tồn tại ở cấp mạng lưới và chỉ lộ ra khi nhiều dịch vụ cùng bị ảnh hưởng.

## 3. Các chiều tập trung phụ thuộc

Phụ thuộc có thể tập trung theo nhiều chiều cùng lúc. Chỉ đếm số nhà cung cấp hoặc máy chủ không phản ánh đầy đủ mức phơi lộ.

| Chiều | Câu hỏi cần đánh giá | Ví dụ |
|---|---|---|
| Nhà cung cấp | Nhiều dịch vụ có cùng dựa vào một bên không? | Nhiều SaaS cùng dùng một CSP |
| Hạ tầng | Các hệ thống có chung cụm, mạng, điện hoặc trung tâm dữ liệu không? | Cả hệ thống chính và dự phòng cùng một site |
| Địa lý | Các thành phần có cùng chịu tác động bởi thiên tai hoặc sự kiện khu vực không? | Hai vùng triển khai nằm trong cùng vùng rủi ro thiên tai |
| Công nghệ | Nhiều dịch vụ có dùng chung nền tảng hoặc thành phần phần mềm không? | Nhiều ứng dụng dùng cùng thư viện xác thực |
| Danh tính và quyền quản trị | Một dịch vụ định danh hoặc tài khoản quản trị có thể ảnh hưởng nhiều hệ thống không? | Một IdP cấp quyền cho toàn bộ ứng dụng |
| Dữ liệu | Nhiều quy trình có phụ thuộc cùng kho dữ liệu hoặc khóa mã hóa không? | Nhiều ứng dụng dùng chung một KMS |
| Kết nối | Nhiều dịch vụ có cùng tuyến mạng, DNS hoặc CDN không? | Một tuyến kết nối duy nhất đến cloud |
| Nhân sự và tri thức | Một nhóm hoặc cá nhân có nắm năng lực vận hành không thể thay thế không? | Chỉ một kỹ sư hiểu hệ thống cũ |
| Chuỗi cung ứng | Nhiều nhà cung cấp trực tiếp có cùng phụ thuộc nhà thầu phụ không? | Các dịch vụ cùng dùng một nền tảng gửi thông báo |
| Quy trình | Nhiều hoạt động có cùng dựa vào một quy trình thủ công hoặc phê duyệt không? | Mọi khôi phục đều cần một người phê duyệt duy nhất |

Cần ghi nhận cả phụ thuộc kỹ thuật và phụ thuộc tổ chức. Một phương án dự phòng có hạ tầng riêng nhưng không có người đủ quyền và kỹ năng để kích hoạt vẫn có thể không hoạt động khi cần.

## 4. Xác định phạm vi phân tích

Trước khi lập bản đồ, cần xác định phạm vi và đơn vị phân tích. Có thể bắt đầu từ một dịch vụ trọng yếu, một quy trình nghiệp vụ, một nền tảng công nghệ hoặc toàn bộ danh mục dịch vụ.

Cần xác định:

- Dịch vụ hoặc quy trình cần duy trì.
- Mục tiêu phục hồi và mức dịch vụ tối thiểu.
- Tài sản, dữ liệu và thành phần hỗ trợ.
- Nhà cung cấp trực tiếp và gián tiếp.
- Địa điểm, vùng, mạng và tiện ích thiết yếu.
- Danh tính, quyền và hệ thống quản trị.
- Nhân sự, kỹ năng và tri thức cần thiết.
- Các phụ thuộc chung với dịch vụ khác.
- Khoảng thời gian và kịch bản gián đoạn được xem xét.

Phạm vi phải đủ rộng để nhận diện nguyên nhân chung nhưng đủ cụ thể để xác định hành động. Nếu chỉ xem một ứng dụng riêng lẻ, có thể bỏ qua dịch vụ định danh hoặc DNS dùng chung. Nếu chỉ lập bản đồ toàn doanh nghiệp ở mức rất cao, khó xác định thành phần nào cần dự phòng.

## 5. Phân loại phụ thuộc

Một danh mục phụ thuộc nên có taxonomy nhất quán để dễ phân tích và so sánh.

Các nhóm có thể gồm:

- **Technology dependency:** phần cứng, phần mềm, nền tảng, runtime, database.
- **Infrastructure dependency:** điện, làm mát, mạng, trung tâm dữ liệu, cloud region.
- **External service dependency:** SaaS, CSP, dịch vụ thanh toán, DNS, CDN, viễn thông.
- **Data dependency:** dữ liệu chủ, kho dữ liệu, backup, KMS và metadata.
- **Identity dependency:** IdP, directory, MFA, PAM và federation.
- **People dependency:** chuyên gia, người phê duyệt, đội hỗ trợ và nhà thầu.
- **Process dependency:** phê duyệt, đối soát, vận hành thủ công và quy trình khẩn cấp.
- **Supply-chain dependency:** nhà cung cấp phụ, thư viện, package và dịch vụ nền.
- **Facility dependency:** địa điểm làm việc, site phục hồi và thiết bị vật lý.

Một phụ thuộc có thể thuộc nhiều nhóm. Ví dụ, một dịch vụ cloud vừa là external service, vừa là technology/infrastructure dependency, đồng thời có thể tạo phụ thuộc dữ liệu và danh tính. Nên ghi loại chính và các nhãn bổ sung thay vì ép mọi phụ thuộc vào một nhóm duy nhất.

## 6. Lập dependency register

Dependency register là danh mục các phụ thuộc quan trọng và quan hệ của chúng với dịch vụ, tài sản và nhà cung cấp. Danh mục này là đầu vào cho phân tích tập trung, BIA, continuity planning và risk assessment.

Các trường thông tin gợi ý:

| Trường | Mục đích |
|---|---|
| Dependency ID | Định danh ổn định |
| Tên và loại | Nhận diện thành phần hoặc năng lực |
| Owner | Chủ sở hữu nghiệp vụ/kỹ thuật |
| Provider | Nhà cung cấp hoặc đơn vị vận hành |
| Dependent services | Các dịch vụ sử dụng phụ thuộc |
| Criticality | Mức độ trọng yếu |
| Failure domain | Miền lỗi hoặc nguyên nhân chung |
| Location/region | Vị trí và vùng liên quan |
| Data/access | Dữ liệu và quyền truy cập |
| Upstream/downstream | Phụ thuộc trước và sau |
| Alternatives | Phương án thay thế |
| Recovery targets | RTO/RPO hoặc thời gian khôi phục |
| Evidence | Hợp đồng, sơ đồ, kiểm thử và xác nhận |
| Review date | Ngày rà soát tiếp theo |

Danh mục cần được cập nhật khi có thay đổi kiến trúc, nhà cung cấp, luồng dữ liệu, vùng triển khai hoặc mô hình vận hành. Một danh sách tĩnh sẽ nhanh chóng lỗi thời khi hệ thống được mở rộng.

## 7. Lập bản đồ phụ thuộc trực tiếp và gián tiếp

Phụ thuộc trực tiếp là thành phần mà dịch vụ gọi hoặc sử dụng trực tiếp. Phụ thuộc gián tiếp nằm phía sau một thành phần khác nhưng vẫn có thể ảnh hưởng đến dịch vụ.

Ví dụ, một ứng dụng có thể trực tiếp sử dụng SaaS CRM. SaaS CRM lại dùng CSP, dịch vụ định danh, nền tảng gửi email và nhà thầu phụ hỗ trợ. Nếu một trong các thành phần phía sau gặp sự cố, ứng dụng của tổ chức vẫn có thể bị ảnh hưởng.

Bản đồ nên thể hiện:

- Dịch vụ nghiệp vụ ở lớp trên.
- Ứng dụng và nền tảng ở lớp giữa.
- Nhà cung cấp, hạ tầng và tiện ích ở lớp dưới.
- Luồng dữ liệu, xác thực và kết nối.
- Quan hệ đồng phụ thuộc giữa các dịch vụ.
- Miền lỗi, vị trí và quyền quản trị.
- Mức độ chắc chắn của thông tin.

Không nên chỉ vẽ các kết nối kỹ thuật. Cần ghi rõ một phụ thuộc có thực sự cần cho chức năng hay chỉ phục vụ một tính năng phụ. Điều này giúp xác định chức năng nào có thể duy trì khi một thành phần mất sẵn sàng.

~~~mermaid
flowchart TD
    A[Dịch vụ trọng yếu] --> B[Phụ thuộc trực tiếp]
    B --> C[Phụ thuộc gián tiếp]
    C --> D[Failure domain và nguyên nhân chung]
    D --> E[Kịch bản tác động dây chuyền]
    E --> F[Đánh giá criticality và residual risk]
    F --> G[Đa dạng hóa, dự phòng hoặc fallback]
    G --> H[Kiểm thử phục hồi và cập nhật risk register]
~~~

## 8. Failure domain và nguyên nhân chung

Failure domain là phạm vi các thành phần có thể cùng bị ảnh hưởng bởi một lỗi hoặc một sự kiện. Xác định failure domain giúp kiểm tra phương án dự phòng có độc lập hay không.

Các failure domain thường gặp:

- Một máy chủ, cụm máy chủ hoặc rack.
- Một availability zone hoặc region.
- Một trung tâm dữ liệu hoặc khu vực địa lý.
- Một tài khoản cloud, tenant hoặc control plane.
- Một dịch vụ định danh hoặc hệ thống quản trị.
- Một tuyến mạng, nhà mạng hoặc DNS provider.
- Một nhà cung cấp điện hoặc tiện ích.
- Một nền tảng lưu trữ hoặc quản lý khóa.
- Một pipeline build/deploy hoặc artifact registry.
- Một nhóm nhân sự, nhà thầu hoặc đơn vị phê duyệt.

Common-cause failure xảy ra khi một nguyên nhân tác động đến nhiều thành phần. Ví dụ, hai cụm máy chủ được đặt ở hai phòng khác nhau nhưng cùng dùng một nguồn điện và một hệ thống làm mát. Hai cụm có vẻ tách biệt nhưng vẫn chia sẻ failure domain.

Cần xác định nguyên nhân chung theo kiến trúc và vận hành thực tế, không chỉ dựa trên sơ đồ logical.

## 9. Nhận diện điểm lỗi đơn

Single point of failure (SPOF) là thành phần mà khi mất hoặc hỏng có thể làm mất một chức năng quan trọng do không có phương án thay thế hữu hiệu.

Ví dụ:

- Một router duy nhất kết nối đến nhà cung cấp cloud.
- Một DNS resolver không có phương án dự phòng độc lập.
- Một tài khoản quản trị duy nhất có quyền khôi phục toàn bộ hệ thống.
- Một kho backup mà cả môi trường chính và dự phòng cùng phụ thuộc.
- Một người duy nhất nắm thông tin vận hành và khóa truy cập.
- Một quy trình thủ công chỉ có thể được thực hiện bởi một nhóm.

Không phải mọi SPOF đều có thể hoặc cần loại bỏ ngay. Cần đánh giá mức trọng yếu, khả năng xảy ra, thời gian phục hồi, chi phí và phương án giảm thiểu. Với SPOF không thể loại bỏ, cần có kiểm soát bù đắp, giám sát và quyết định residual risk rõ ràng.

## 10. Phân biệt redundancy với independence

Redundancy là có thành phần hoặc năng lực dự phòng. Independence là mức độ độc lập của phương án dự phòng trước các nguyên nhân có thể làm thành phần chính thất bại.

Một hệ thống có hai máy chủ vẫn có thể thiếu độc lập nếu cả hai:

- Cùng đặt tại một site.
- Cùng dùng một nguồn điện hoặc tuyến mạng.
- Cùng sử dụng một control plane.
- Cùng dùng một kho lưu trữ hoặc khóa mã hóa.
- Cùng được quản trị bởi một tài khoản duy nhất.
- Cùng triển khai từ một pipeline bị xâm phạm.

Vì vậy, cần đánh giá redundancy theo failure domain. Có nhiều bản sao không đồng nghĩa có khả năng phục hồi trước mọi nguyên nhân. Một phương án dự phòng chỉ có giá trị khi có thể được kích hoạt, có đủ công suất và không phụ thuộc vào chính thành phần đang gặp sự cố.

## 11. Đánh giá mức độ trọng yếu của phụ thuộc

Criticality phản ánh mức độ quan trọng của một phụ thuộc đối với việc duy trì mục tiêu nghiệp vụ.

Các tiêu chí có thể gồm:

- Số lượng dịch vụ phụ thuộc.
- Mức trọng yếu của các dịch vụ đó.
- Mức độ cần thiết để thực hiện chức năng tối thiểu.
- Thời gian gián đoạn có thể chấp nhận.
- Dữ liệu và quyền truy cập mà phụ thuộc nắm giữ.
- Khả năng thay thế và thời gian chuyển đổi.
- Mức độ lan truyền khi lỗi.
- Mức độ độc lập của phương án dự phòng.
- Nghĩa vụ pháp lý và hợp đồng.
- Khả năng phục hồi và bằng chứng kiểm thử.

Một phụ thuộc có thể ít quan trọng với một ứng dụng nhưng rất trọng yếu ở cấp tổ chức nếu nhiều ứng dụng cùng sử dụng. Cần đánh giá cả criticality cục bộ và criticality tổng hợp.

## 12. Đo lường mức phơi lộ tập trung

Không có một chỉ số duy nhất phản ánh đầy đủ tập trung phụ thuộc. Nên đo theo nhiều chiều và công bố phạm vi, mẫu số cùng giả định.

### 12.1. Tỷ trọng dịch vụ trọng yếu phụ thuộc một thành phần

\[
\text{Exposure}_d =
\frac{\text{Số dịch vụ trọng yếu phụ thuộc }d}
{\text{Tổng số dịch vụ trọng yếu trong phạm vi}}
\times 100\%
\]

Chỉ số đơn giản giúp phát hiện một thành phần có độ bao phủ rộng. Tuy nhiên, nó coi mọi dịch vụ có trọng số như nhau; nếu mức trọng yếu khác nhau, cần dùng trọng số.

### 12.2. Phơi lộ có trọng số

\[
\text{Weighted Exposure}_d =
\frac{\sum_{i \in d} w_i}
{\sum_{i=1}^{n} w_i}
\times 100\%
\]

Trong đó \(w_i\) là trọng số của dịch vụ \(i\), được xác định theo BIA hoặc tiêu chí đã phê duyệt. Nếu một dịch vụ có nhiều phụ thuộc, cần quy tắc phân bổ để tránh cộng trùng.

### 12.3. Số lượng phụ thuộc chung

Đếm số dịch vụ, quy trình hoặc nhà cung cấp trực tiếp cùng dựa vào một thành phần phía sau. Chỉ số này hữu ích để nhận diện điểm tập trung nhưng cần đi kèm mức criticality và khả năng thay thế.

### 12.4. Thời gian thay thế

Đo thời gian ước tính hoặc đã kiểm thử để chuyển sang phương án thay thế. Cần phân biệt thời gian trên kế hoạch với kết quả diễn tập thực tế.

### 12.5. Chỉ số tập trung theo tỷ trọng

Có thể sử dụng HHI khi các nhóm được đo cùng một đơn vị và cùng phạm vi:

\[
HHI = \sum_{i=1}^{n} s_i^2
\]

Trong đó \(s_i\) là tỷ trọng của từng nhà cung cấp hoặc nhóm phụ thuộc. HHI mô tả mức phân bố tập trung nhưng không phản ánh quan hệ nguyên nhân chung, criticality hay khả năng phục hồi. Không nên dùng ngưỡng HHI của phân tích cạnh tranh thị trường để tự động kết luận mức rủi ro resilience.

## 13. Phân tích mức tập trung theo mạng lưới

Khi có nhiều lớp phụ thuộc, nên xem hệ thống như một mạng lưới thay vì một danh sách phẳng. Các node biểu diễn dịch vụ, thành phần, nhà cung cấp hoặc failure domain; các edge biểu diễn quan hệ cần thiết để hoạt động.

Phân tích mạng lưới giúp nhận diện:

- Node có nhiều dịch vụ phụ thuộc.
- Thành phần trung gian có thể làm gián đoạn nhiều đường đi.
- Nhóm dịch vụ cùng phụ thuộc một node phía sau.
- Các đường thay thế và điểm nghẽn.
- Phụ thuộc vòng hoặc quan hệ phức tạp.
- Thành phần có quyền quản trị trên nhiều miền.

Một node có nhiều kết nối chưa chắc là rủi ro cao nếu có phương án độc lập và dễ thay thế. Ngược lại, một node ít kết nối có thể rất trọng yếu nếu nó là đường duy nhất đến một chức năng thiết yếu.

Nên kết hợp phân tích đồ thị với kịch bản lỗi và BIA. Sơ đồ giúp đặt câu hỏi; đánh giá rủi ro và kiểm thử mới xác nhận khả năng chịu đựng.

## 14. Tập trung ở nền tảng cloud và control plane

Cloud có thể cung cấp khả năng mở rộng và nhiều vùng sẵn sàng, nhưng vẫn có các phụ thuộc chung ở cấp dịch vụ và quản trị.

Cần xem xét:

- Cloud account, tenant và organization hierarchy.
- Control plane và dịch vụ quản lý.
- IAM, federation và tài khoản quản trị.
- Region, availability zone và kết nối giữa vùng.
- DNS, CDN, network gateway và service endpoint.
- KMS, secret manager và certificate authority.
- Backup, snapshot và storage control plane.
- Pipeline triển khai và artifact registry.
- Dịch vụ nền tảng được dùng chung giữa các workload.

Multi-region không tự động bảo đảm độc lập. Hai region có thể cùng phụ thuộc một identity provider, một control plane, một cấu hình mạng hoặc một khóa quản trị. Cần xác định các dịch vụ nào có thể tiếp tục hoạt động khi control plane bị gián đoạn và cách khôi phục quyền quản trị an toàn.

## 15. Tập trung ở danh tính và quyền quản trị

Identity provider, directory, MFA và PAM thường là điểm phụ thuộc chung vì nhiều ứng dụng dùng chúng để xác thực và cấp quyền.

Rủi ro có thể gồm:

- IdP không sẵn sàng khiến người dùng không thể truy cập nhiều dịch vụ.
- Tài khoản quản trị bị xâm phạm tạo phạm vi ảnh hưởng rộng.
- MFA hoặc federation lỗi làm gián đoạn đăng nhập.
- Quy trình khôi phục danh tính phụ thuộc cùng hệ thống bị lỗi.
- Tài khoản break-glass không được kiểm thử hoặc không có giám sát.

Cần đánh giá phương án truy cập khẩn cấp, quản lý danh tính đặc quyền, khả năng phục hồi directory, lưu trữ credential dự phòng và kiểm soát khi IdP chính không hoạt động. Break-glass phải được bảo vệ, kiểm thử và ghi log; không nên tạo một tài khoản dự phòng có quyền rộng mà không có giám sát.

## 16. Tập trung ở mạng, DNS và viễn thông

Kết nối mạng và phân giải tên thường là phụ thuộc nền tảng của nhiều dịch vụ.

Các điểm cần xem xét:

- Nhà mạng và tuyến kết nối vật lý.
- Router, firewall và gateway.
- DNS authoritative và recursive.
- CDN, WAF và dịch vụ chống DDoS.
- VPN và remote access.
- Kết nối riêng đến cloud hoặc đối tác.
- Thiết bị và cấu hình quản trị mạng.
- Hệ thống cấp phát địa chỉ và chứng thư.

Hai đường truyền có thể cùng đi qua một tuyến cáp, cùng nhà mạng hoặc cùng điểm trao đổi. Hai DNS resolver có thể cùng phụ thuộc một nhà cung cấp. Cần kiểm tra đa dạng hóa ở cấp vật lý, nhà cung cấp, cấu hình và vận hành.

## 17. Tập trung dữ liệu, lưu trữ và khóa mã hóa

Nhiều dịch vụ có thể phụ thuộc một kho dữ liệu, hệ thống lưu trữ, nền tảng backup hoặc dịch vụ quản lý khóa. Nếu điểm chung mất sẵn sàng hoặc tính toàn vẹn, cả hệ thống chính và phương án phục hồi có thể bị ảnh hưởng.

Cần đánh giá:

- Data store và hệ thống lưu trữ dùng chung.
- Backup repository và immutable backup.
- KMS/HSM và quyền quản trị khóa.
- Metadata, catalog và hệ thống quản lý schema.
- Replication và cơ chế đồng bộ.
- Vùng lưu trữ và failure domain.
- Quyền xóa, sửa và khôi phục dữ liệu.
- Khả năng phục hồi khi khóa hoặc control plane không sẵn sàng.

Bản sao lưu chỉ có giá trị nếu dữ liệu có thể đọc và khôi phục khi môi trường chính gặp sự cố. Nếu backup dùng chung credential, khóa hoặc miền quản trị với hệ thống chính, một sự cố có thể ảnh hưởng cả hai.

## 18. Tập trung ở phần mềm và chuỗi cung ứng

Các ứng dụng có thể độc lập về nghiệp vụ nhưng cùng sử dụng thư viện, framework, container image, package registry hoặc pipeline triển khai.

Rủi ro tập trung có thể xuất hiện khi:

- Một thư viện dùng chung có lỗ hổng ảnh hưởng nhiều sản phẩm.
- Một package registry không sẵn sàng làm gián đoạn build.
- Một artifact bị xâm phạm được triển khai vào nhiều dịch vụ.
- Một pipeline hoặc signing key có quyền trên nhiều môi trường.
- Một nhà cung cấp phần mềm ngừng hỗ trợ thành phần quan trọng.

Cần duy trì SBOM hoặc inventory thành phần phù hợp, theo dõi phiên bản thực tế, bảo vệ nguồn artifact, phân tách pipeline và quản lý signing key. Có thể cần bản sao artifact đáng tin cậy hoặc quy trình build phục hồi khi registry chính không hoạt động.

Không nên chỉ đếm số package. Cần xem thành phần nào nằm trên đường thực thi, có thể ảnh hưởng dịch vụ nào và có phương án thay thế hay không.

## 19. Tập trung ở con người và tri thức

Phụ thuộc con người thường ít được ghi nhận nhưng có thể làm chậm hoặc ngăn phục hồi.

Ví dụ:

- Chỉ một người biết cách khôi phục hệ thống cũ.
- Một cá nhân nắm thông tin liên hệ và quyền của nhà cung cấp.
- Chỉ một nhóm được phép phê duyệt thay đổi khẩn cấp.
- Một chuyên gia duy nhất hiểu định dạng dữ liệu độc quyền.
- Runbook không được cập nhật và chỉ người vận hành lâu năm hiểu.

Cần xác định kỹ năng trọng yếu, người thay thế, quyền ủy quyền, tài liệu vận hành và kế hoạch chuyển giao tri thức. Cross-training và diễn tập giúp giảm phụ thuộc cá nhân. Tuy nhiên, tài liệu không thay thế hoàn toàn kinh nghiệm; cần kiểm tra người khác có thể thực hiện quy trình theo tài liệu hay không.

## 20. Tập trung ở nhà cung cấp và chuỗi cung ứng

Nhiều nhà cung cấp trực tiếp có thể cùng dựa vào một nhà thầu phụ hoặc nền tảng. Vì vậy, số lượng hợp đồng không phản ánh mức đa dạng thực tế.

Cần nhận diện:

- Công ty mẹ và các đơn vị liên kết.
- Nhà thầu phụ xử lý dữ liệu hoặc vận hành.
- CSP, nền tảng định danh và dịch vụ kết nối dùng chung.
- Dịch vụ thanh toán, email, SMS hoặc thông báo.
- Đơn vị hỗ trợ và trung tâm vận hành.
- Khu vực địa lý và pháp nhân thực hiện.
- Khả năng thay thế nhà cung cấp phụ.
- Quyền thông báo khi thay đổi chuỗi cung ứng.

Nếu không thể có thông tin đầy đủ, cần ghi rõ phần chưa biết, mức độ bất định và điều kiện cần để chấp nhận. Không nên mặc định các nhà cung cấp độc lập chỉ vì thương hiệu khác nhau.

## 21. Đánh giá khả năng thay thế và mức lock-in

Khả năng thay thế phản ánh tổ chức có thể chuyển khỏi phụ thuộc hiện tại trong thời gian và điều kiện cần thiết hay không.

Các yếu tố:

- Có nhà cung cấp hoặc công nghệ thay thế khả thi không?
- Dữ liệu có thể xuất và nhập đầy đủ không?
- Cấu hình và workflow có thể tái tạo không?
- Có phụ thuộc API hoặc định dạng độc quyền không?
- Có đủ kỹ năng và nhân sự để vận hành giải pháp mới không?
- Thời gian chuyển đổi có phù hợp RTO không?
- Có thể chạy song song trong giai đoạn chuyển tiếp không?
- Hợp đồng có quy định hỗ trợ thoát và chi phí không?
- Có thể duy trì dịch vụ khi nhà cung cấp hiện tại không hợp tác không?

Exit plan cần được kiểm thử. Điều khoản cho phép chấm dứt hợp đồng không chứng minh tổ chức có thể chuyển dữ liệu hoặc tiếp tục nghiệp vụ.

## 22. Liên kết với BIA, MTPD, RTO và RPO

BIA xác định quy trình nào quan trọng, tác động khi gián đoạn và thời gian tổ chức có thể chịu đựng. Phân tích tập trung phụ thuộc sử dụng BIA để xác định phụ thuộc nào có thể làm mục tiêu phục hồi thất bại.

- **MTPD/MAO:** khoảng thời gian gián đoạn tối đa có thể chấp nhận trước khi tác động trở nên không thể chấp nhận.
- **RTO:** thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng.
- **RPO:** mức mất dữ liệu tối đa được chấp nhận, biểu diễn theo thời gian.
- **MBCO:** mức hoạt động tối thiểu cần duy trì trong gián đoạn.

Cần kiểm tra phụ thuộc có thể khôi phục trong RTO của dịch vụ hay không. Nếu ứng dụng có RTO hai giờ nhưng dịch vụ định danh cần sáu giờ để phục hồi, mục tiêu của ứng dụng có thể không thực tế.

RPO cũng phụ thuộc vào đường đi dữ liệu và hệ thống lưu trữ. Sao lưu dữ liệu nhưng không sao lưu cấu hình, metadata hoặc khóa có thể khiến khôi phục không hoàn chỉnh.

## 23. Phân tích kịch bản và tác động dây chuyền

Kịch bản tập trung phụ thuộc nên mô tả điểm chung, sự kiện, các dịch vụ bị ảnh hưởng và hậu quả.

Cấu trúc gợi ý:

**Phụ thuộc chung → nguyên nhân/sự kiện → thành phần mất hoặc suy giảm → dịch vụ phụ thuộc → tác động nghiệp vụ và an toàn thông tin.**

Ví dụ:

> Nhiều ứng dụng trọng yếu cùng sử dụng một IdP. Nếu IdP không sẵn sàng hoặc quyền quản trị của IdP bị xâm phạm, người dùng có thể không đăng nhập được hoặc kẻ tấn công có thể mở rộng quyền truy cập trên nhiều ứng dụng, dẫn đến gián đoạn đồng thời và nguy cơ truy cập dữ liệu ngoài thẩm quyền.

Kịch bản cần ghi:

- Dependency ID và failure domain.
- Dịch vụ, tài sản và dữ liệu liên quan.
- Nguyên nhân và điều kiện kích hoạt.
- Phạm vi lan truyền và thời gian.
- Kiểm soát hiện hữu.
- Phương án dự phòng và giới hạn.
- RTO/RPO và tác động.
- Risk owner và action owner.

Không nên giả định mọi dịch vụ sẽ cùng thất bại nếu chưa xác định cơ chế chung. Kịch bản cần dựa trên kiến trúc, dữ liệu vận hành và bằng chứng.

## 24. Đánh giá rủi ro theo xác suất và tác động

Tập trung phụ thuộc có thể làm tăng tác động của một sự cố vì nhiều dịch vụ cùng bị ảnh hưởng. Likelihood cần xét khả năng sự kiện tại phụ thuộc chung; impact cần xét tổng hậu quả và tương quan.

Các yếu tố đánh giá:

- Độ tin cậy và lịch sử sự cố của phụ thuộc.
- Khả năng xảy ra nguyên nhân chung.
- Mức phơi lộ và khả năng bị tấn công.
- Số lượng dịch vụ và quy trình phụ thuộc.
- Criticality của từng dịch vụ.
- Khả năng cô lập và chuyển đổi.
- Thời gian phát hiện và phục hồi.
- Tính độc lập của phương án dự phòng.
- Mức độ tập trung quyền quản trị.
- Nghĩa vụ và tác động khách hàng.

Không nên cộng cơ học impact của các dịch vụ nếu chúng có thể trùng lặp hoặc tương quan. Cần xác định kịch bản tổng hợp và tránh đếm hai lần cùng một hậu quả. Risk scoring phải theo phương pháp đã được tổ chức phê duyệt.

## 25. Đa dạng hóa và thiết kế phương án thay thế

Các chiến lược giảm tập trung có thể gồm:

- Dùng nhà cung cấp hoặc nền tảng độc lập cho một số dịch vụ trọng yếu.
- Phân tán workload qua failure domain thực sự khác nhau.
- Duy trì phương án vận hành nội bộ hoặc manual fallback.
- Chuẩn hóa dữ liệu và API để tăng portability.
- Phân tách quyền quản trị và thông tin xác thực.
- Lưu backup độc lập với môi trường chính.
- Duy trì bản sao artifact và tài liệu vận hành.
- Đào tạo nhiều người cho năng lực trọng yếu.
- Thiết lập hợp đồng và quyền hỗ trợ exit.
- Loại bỏ phụ thuộc không cần thiết.

Không phải lúc nào cũng cần đa dạng hóa mọi thành phần. Đa dạng hóa có thể làm tăng độ phức tạp, chi phí, bề mặt tấn công và gánh nặng vận hành. Cần so sánh lợi ích resilience với rủi ro mới và năng lực thực tế của tổ chức.

## 26. Multi-cloud và multi-provider không tự động tạo resilience

Sử dụng nhiều CSP hoặc nhiều nhà cung cấp có thể giảm một số phụ thuộc nhưng cũng tạo ra thách thức về tích hợp và vận hành.

Cần xác minh:

- Các provider có failure domain độc lập không?
- Có dùng chung IdP, DNS, mạng hoặc KMS không?
- Backup có nằm ngoài miền lỗi của workload chính không?
- Đội vận hành có kỹ năng và quyền trên từng môi trường không?
- Có thể chuyển dữ liệu và cấu hình trong RTO không?
- Các chính sách bảo mật có nhất quán không?
- Giám sát có bao phủ toàn bộ môi trường không?
- Có kiểm thử chuyển đổi thực tế không?

Nếu cả hai cloud cùng dùng một tài khoản quản trị liên kết, một pipeline hoặc một nhà mạng, nhiều rủi ro chung vẫn tồn tại. Mục tiêu không phải số lượng provider mà là khả năng tiếp tục chức năng khi một failure domain bị mất.

## 27. Dự phòng, failover và graceful degradation

Có nhiều cách duy trì dịch vụ khi phụ thuộc gặp sự cố:

- **Active-active:** nhiều thành phần cùng xử lý tải.
- **Active-passive:** thành phần dự phòng chờ kích hoạt.
- **Warm standby:** môi trường dự phòng được duy trì ở trạng thái gần sẵn sàng.
- **Cold standby:** môi trường dự phòng cần thời gian chuẩn bị trước khi sử dụng.
- **Manual fallback:** quy trình thủ công hoặc phương án thay thế tạm thời.
- **Graceful degradation:** giảm một phần chức năng nhưng vẫn duy trì chức năng cốt lõi.

Mỗi phương án có yêu cầu về dữ liệu, đồng bộ, công suất, quyền, nhân sự và kiểm thử. Active-active có thể tăng độ sẵn sàng nhưng cũng tạo rủi ro đồng bộ dữ liệu và lỗi lan truyền. Cold standby có chi phí thấp hơn nhưng có thể không đáp ứng RTO ngắn.

Cần xác định chức năng tối thiểu có thể duy trì và điều kiện chấp nhận suy giảm. Không phải mọi chức năng phụ đều cần phục hồi cùng lúc với dịch vụ cốt lõi.

## 28. Kiểm chứng tính độc lập của dự phòng

Phương án dự phòng cần được kiểm tra theo nhiều lớp:

- Vị trí vật lý và vùng địa lý.
- Nguồn điện, làm mát và mạng.
- Nhà cung cấp và nhà thầu phụ.
- Identity provider và quyền quản trị.
- Control plane và hệ thống quản lý.
- KMS, secret store và certificate authority.
- Backup repository và quyền xóa.
- Pipeline, artifact và nguồn cấu hình.
- Nhân sự và quy trình phê duyệt.
- Hợp đồng, giấy phép và khả năng hỗ trợ.

Cần đặt câu hỏi: nếu phụ thuộc chính bị mất hoàn toàn, đội vận hành có thể truy cập và kích hoạt dự phòng không? Nếu IdP chính không hoạt động, có thể xác thực quản trị khẩn cấp không? Nếu control plane bị lỗi, data plane có tiếp tục chạy và có thể phục hồi không?

Kết quả kiểm tra cần ghi giả định, giới hạn và bằng chứng. Không nên đánh dấu “independent” chỉ vì có tên vùng hoặc nhà cung cấp khác.

## 29. Stress testing và scenario testing

Stress test giúp đánh giá khả năng chịu đựng trước sự kiện bất lợi vượt điều kiện vận hành thông thường.

Các kịch bản có thể gồm:

- Một CSP hoặc SaaS trọng yếu ngừng hoạt động kéo dài.
- IdP chính mất sẵn sàng trong khi cần ứng phó sự cố.
- DNS hoặc kết nối mạng chính bị gián đoạn.
- Một region hoặc site bị cô lập.
- KMS không thể cấp quyền giải mã.
- Backup repository bị xâm phạm hoặc không thể truy cập.
- Package registry hoặc pipeline bị gián đoạn.
- Nhà cung cấp phụ chung ngừng hoạt động.
- Nhóm chuyên gia vận hành không sẵn sàng.
- Nhiều phụ thuộc gặp sự cố theo một nguyên nhân chung.

Mỗi bài thử cần xác định mục tiêu, phạm vi, giả định, người tham gia, tiêu chí thành công, điều kiện dừng và cách bảo vệ môi trường sản xuất. Không nên tạo sự cố thực tế trên hệ thống đang hoạt động nếu chưa có phê duyệt và phương án an toàn.

## 30. Đo lường và theo dõi concentration risk

Dashboard cần thể hiện mức tập trung, criticality, tính độc lập và khả năng phục hồi.

Các chỉ số gợi ý:

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Critical service dependency share | Tỷ trọng dịch vụ trọng yếu cùng phụ thuộc một thành phần | Xác định rõ mẫu số |
| Weighted dependency exposure | Phơi lộ theo trọng số BIA | Công bố phương pháp gán trọng số |
| Common failure domain count | Số dịch vụ cùng nằm trong một failure domain | Cần kiểm chứng quan hệ |
| Single point of failure count | Số SPOF chưa có biện pháp phù hợp | Phân loại theo criticality |
| Dependency mapping coverage | Tỷ lệ dịch vụ trọng yếu có bản đồ phụ thuộc | Đánh giá độ sâu, không chỉ có sơ đồ |
| Independent recovery coverage | Tỷ lệ dịch vụ có phương án phục hồi độc lập đã kiểm thử | Tách kế hoạch và kết quả thử |
| Tested failover success | Tỷ lệ thử nghiệm chuyển đổi đạt yêu cầu | Ghi phạm vi và điều kiện |
| Tested recovery time | Thời gian phục hồi thực tế trong thử nghiệm | So sánh với RTO |
| Exit/portability readiness | Mức sẵn sàng chuyển khỏi phụ thuộc | Kiểm tra dữ liệu và cấu hình |
| Critical dependency overdue review | Phụ thuộc trọng yếu quá hạn rà soát | Gắn owner và trigger |
| Open common-cause actions | Hành động xử lý nguyên nhân chung chưa hoàn tất | Theo dõi mức ưu tiên |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động khi vượt ngưỡng. Không nên dùng số lượng phụ thuộc đơn lẻ làm thước đo; giảm số lượng có thể làm tăng tập trung nếu các dịch vụ còn lại cùng dựa vào một điểm.

## 31. Quản trị thay đổi và cập nhật bản đồ phụ thuộc

Phụ thuộc thay đổi khi kiến trúc, nhà cung cấp, dữ liệu hoặc quy trình vận hành thay đổi. Cần tích hợp dependency review vào change management.

Các trigger cần rà soát:

- Thêm hoặc thay nhà cung cấp.
- Chuyển region, site hoặc network path.
- Thêm dịch vụ định danh hoặc tích hợp mới.
- Thay đổi KMS, backup hoặc storage.
- Nâng cấp nền tảng, runtime hoặc thư viện dùng chung.
- Thay đổi quyền quản trị và mô hình hỗ trợ.
- Sáp nhập hệ thống hoặc hợp nhất nền tảng.
- Thay đổi nhà thầu phụ.
- Thay đổi quy trình nghiệp vụ hoặc mức criticality.
- Incident hoặc near miss làm lộ phụ thuộc chung.

Thay đổi trọng yếu cần cập nhật dependency register, risk register, BIA và continuity plan. Nếu chưa thể cập nhật sơ đồ đầy đủ trước triển khai, cần ghi rõ phạm vi tạm thời, người chịu trách nhiệm và thời hạn hoàn tất.

## 32. Tích hợp với business continuity và disaster recovery

Dependency concentration cần được đưa vào BCP và DRP để bảo đảm phương án phục hồi không phụ thuộc vào chính thành phần đã thất bại.

Cần kiểm tra:

- Các phụ thuộc cần thiết để kích hoạt BCP/DRP.
- Quyền truy cập khi hệ thống chính không sẵn sàng.
- Kênh liên lạc và hệ thống chỉ huy thay thế.
- Khả năng truy cập runbook và bản sao cấu hình.
- Khả năng khôi phục danh tính, DNS, mạng và khóa.
- Thứ tự khôi phục giữa các dịch vụ phụ thuộc.
- Năng lực của nhà cung cấp trong kịch bản diện rộng.
- Mức dịch vụ tối thiểu có thể duy trì.
- Phương án vận hành thủ công và điều kiện quay lại bình thường.

Một kế hoạch DR có thể không thực hiện được nếu người vận hành không truy cập được tài khoản quản trị, tài liệu hoặc khóa. Cần kiểm thử cả các phụ thuộc hỗ trợ quá trình phục hồi.

## 33. Risk register cho tập trung phụ thuộc

Risk record nên mô tả rõ phụ thuộc chung và hậu quả tổng hợp.

Các trường gợi ý:

~~~yaml
risk_id: RISK-RES-026
title: Nhiều dịch vụ trọng yếu phụ thuộc một identity provider
dependency_ids:
  - DEP-IDP-001
failure_domain: central_identity_control_plane
dependent_services:
  - customer_portal
  - finance_platform
  - operations_console
scenario:
  cause: IdP mất sẵn sàng hoặc quyền quản trị bị xâm phạm
  event: Nhiều dịch vụ không thể xác thực hoặc bị truy cập trái phép
  consequence: Gián đoạn đồng thời và nguy cơ lộ dữ liệu
inherent_risk:
  likelihood: Medium
  impact: High
existing_controls:
  - replicated_directory
  - privileged_access_monitoring
treatment:
  strategy: Mitigate
  actions:
    - test_emergency_access
    - isolate_break_glass_controls
    - validate_recovery_runbook
risk_owner: identity_service_owner
residual_risk: Pending validation
review_trigger:
  - identity_architecture_change
  - major_authentication_incident
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Tổ chức cần chuẩn hóa trường, giá trị cho phép, phương pháp tính điểm và liên kết với dependency register, BIA và continuity plan.

## 34. Vai trò và trách nhiệm

Quản trị tập trung phụ thuộc cần sự phối hợp giữa nghiệp vụ, kiến trúc, vận hành, an toàn thông tin và quản trị bên thứ ba.

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác định dịch vụ trọng yếu và mức gián đoạn chấp nhận |
| Service owner | Quản lý phụ thuộc của dịch vụ và kế hoạch phục hồi |
| Enterprise architect | Duy trì kiến trúc và bản đồ phụ thuộc |
| Infrastructure/platform owner | Xác định failure domain và phương án kỹ thuật |
| Network/identity/data owner | Quản lý các phụ thuộc nền tảng chuyên biệt |
| Vendor owner/procurement | Theo dõi nhà cung cấp và nhà thầu phụ |
| Information security | Đánh giá nguy cơ xâm phạm, quyền quản trị và kiểm soát |
| Business continuity | Liên kết BIA, BCP, DRP và kiểm thử |
| Risk management | Tổng hợp concentration risk, appetite và residual risk |
| Legal/privacy/compliance | Đánh giá nghĩa vụ và điều kiện hợp đồng |
| Leadership/approver | Phê duyệt khẩu vị, ngoại lệ và đầu tư giảm tập trung |
| Internal audit | Đánh giá độc lập theo kế hoạch |

Mỗi phụ thuộc trọng yếu cần có owner. Risk owner cấp tổ chức chịu trách nhiệm tổng hợp rủi ro tập trung; service owner chịu trách nhiệm về phụ thuộc và khả năng phục hồi của dịch vụ mình.

## 35. Ví dụ thực hành: Nhiều ứng dụng cùng phụ thuộc một IdP

Một doanh nghiệp vận hành cổng khách hàng, hệ thống tài chính và console quản trị. Ba ứng dụng được phát triển bởi các nhóm khác nhau nhưng đều dùng chung một IdP để xác thực.

**Nhận diện:** dependency mapping cho thấy IdP là thành phần bắt buộc trên đường truy cập của cả ba dịch vụ. Hệ thống dự phòng của IdP cũng dùng cùng control plane và tài khoản quản trị.

**Kịch bản:** IdP mất sẵn sàng hoặc tài khoản quản trị bị xâm phạm có thể làm nhiều ứng dụng không thể đăng nhập hoặc bị tác động cùng lúc.

**Đánh giá:** xác định dịch vụ trọng yếu, RTO, quyền quản trị, phương án xác thực khẩn cấp và mức độc lập của bản sao directory.

**Xử lý:** kiểm thử break-glass có kiểm soát, phân tách quyền quản trị, lưu runbook ngoài IdP, xác định cách truy cập khi federation gián đoạn và kiểm thử khôi phục.

**Xác minh:** diễn tập tình huống IdP chính không sẵn sàng; đo thời gian khôi phục, xác minh log và kiểm tra quyền truy cập khẩn cấp.

Kết quả cần cập nhật risk register, BCP/DRP và danh mục phụ thuộc. Việc có một IdP dự phòng chỉ được coi là phương án nếu có thể vận hành độc lập khi IdP chính gặp sự cố.

## 36. Ví dụ thực hành: Nhiều nhà cung cấp SaaS cùng phụ thuộc một CSP

Một tổ chức dùng ba SaaS khác nhau cho CRM, nhân sự và quản lý ticket. Qua đánh giá chuỗi cung ứng, cả ba đều sử dụng cùng một CSP và cùng một dịch vụ định danh phía sau.

**Bản đồ:** ghi nhận ba SaaS, CSP chung, region, IdP, storage và các nhà thầu phụ có liên quan.

**Kịch bản:** sự cố diện rộng tại CSP hoặc IdP có thể làm cả ba dịch vụ cùng mất sẵn sàng; tổ chức không thể dựa vào SaaS còn lại để tiếp tục quy trình.

**Đánh giá:** xem xét mức độ trọng yếu của từng quy trình, dữ liệu, khả năng xuất dữ liệu và phương án vận hành tạm thời.

**Xử lý:** chuẩn bị bản sao dữ liệu cần thiết, quy trình thủ công cho chức năng tối thiểu, yêu cầu thông tin về failure domain từ nhà cung cấp và kiểm thử khôi phục.

**Theo dõi:** rà soát thay đổi nhà thầu phụ, kiểm thử portability, cập nhật dependency register và đánh giá lại concentration khi thêm dịch vụ mới.

Không nhất thiết phải thay cả ba SaaS. Có thể giảm tác động bằng cách bảo đảm dữ liệu, danh tính và phương án vận hành thiết yếu không cùng phụ thuộc một miền lỗi.

## 37. Những sai lầm thường gặp

- Chỉ đếm nhà cung cấp trực tiếp mà bỏ qua phụ thuộc phía sau.
- Coi nhiều máy chủ hoặc nhiều region là độc lập mà không kiểm tra failure domain.
- Không lập bản đồ danh tính, DNS, KMS, mạng và control plane.
- Bỏ qua phụ thuộc con người và tri thức vận hành.
- Không liên kết dependency register với BIA và risk register.
- Đo tập trung bằng một chỉ số duy nhất.
- Cộng cơ học impact của các dịch vụ và đếm trùng hậu quả.
- Coi backup là độc lập dù dùng chung quyền, khóa hoặc miền quản trị.
- Có exit plan nhưng chưa thử xuất dữ liệu và chuyển đổi.
- Đa dạng hóa quá mức mà không đủ năng lực vận hành.
- Không kiểm thử phương án break-glass và quyền quản trị khẩn cấp.
- Không cập nhật bản đồ khi kiến trúc hoặc nhà thầu phụ thay đổi.
- Đóng hành động sau khi viết tài liệu mà chưa kiểm thử.
- Không xác định owner cho phụ thuộc trọng yếu.

## 38. Danh sách tự rà soát tập trung phụ thuộc

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Dịch vụ và quy trình trọng yếu đã được xác định chưa? | BIA, service inventory và owner |
| Phụ thuộc trực tiếp và gián tiếp đã được lập bản đồ chưa? | Dependency register và architecture map |
| Failure domain và nguyên nhân chung có được nhận diện không? | Failure-domain analysis |
| SPOF có được ghi nhận và xử lý không? | Risk register và treatment plan |
| Các chiều tập trung đã được xem xét chưa? | Provider, infrastructure, geography, technology, identity, data, people |
| Mức phơi lộ có được đo với mẫu số rõ ràng không? | Weighted exposure và phương pháp đo |
| Phương án dự phòng có thực sự độc lập không? | Bằng chứng về site, network, identity, KMS và control plane |
| RTO/RPO có khả thi với các phụ thuộc không? | BIA và kết quả phục hồi |
| Có phương án thay thế hoặc fallback không? | Exit plan và manual workaround |
| Data portability và backup đã được kiểm thử chưa? | Export, restore và integrity test |
| Nhân sự và tri thức có người thay thế không? | Skill matrix, runbook và cross-training |
| Nhà cung cấp phụ và fourth party đã được xem xét chưa? | Subcontractor map và assurance evidence |
| Stress test có bao phủ nguyên nhân chung không? | Scenario, exercise result và corrective action |
| Bản đồ có cập nhật theo thay đổi không? | Change record và review history |
| Residual risk có owner và phê duyệt không? | Risk acceptance và review date |

## 39. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích dependency concentration và phân biệt với dependency, SPOF, common-cause failure và vendor concentration.
2. Nhận diện các chiều tập trung trong công nghệ, hạ tầng, dữ liệu, danh tính, con người và chuỗi cung ứng.
3. Xây dựng dependency register và bản đồ phụ thuộc trực tiếp/gián tiếp.
4. Xác định failure domain và nguyên nhân có thể làm nhiều dịch vụ cùng thất bại.
5. Đánh giá criticality, weighted exposure và giới hạn của các chỉ số tập trung.
6. Phân tích tác động dây chuyền và kịch bản common-cause.
7. Đánh giá tính độc lập của redundancy, backup và phương án phục hồi.
8. Liên kết phụ thuộc với BIA, MTPD, RTO, RPO và MBCO.
9. Chọn phương án đa dạng hóa, fallback và exit phù hợp.
10. Thiết kế stress test, diễn tập và chỉ số theo dõi.
11. Giao trách nhiệm, cập nhật risk register và quản lý residual risk.

Tập trung phụ thuộc cho thấy nhiều dịch vụ có thể cùng mong manh dù mỗi thành phần riêng lẻ có vẻ ổn định. Khi tổ chức lập bản đồ các lớp phụ thuộc, nhận diện failure domain, kiểm tra nguyên nhân chung và thử nghiệm phương án thay thế, khả năng phục hồi sẽ dựa trên bằng chứng thực tế. Mục tiêu là duy trì các chức năng thiết yếu khi một điểm phụ thuộc bị mất, đồng thời quản lý rõ những mức tập trung còn lại theo khẩu vị rủi ro và năng lực của tổ chức.
