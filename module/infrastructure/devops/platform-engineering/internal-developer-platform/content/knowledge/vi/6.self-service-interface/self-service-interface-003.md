# Xây dựng biểu mẫu theo khả năng cần yêu cầu thay vì chi tiết hạ tầng

Một Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Giao diện tự phục vụ là nơi lập trình viên diễn đạt nhu cầu và theo dõi yêu cầu đó được thực hiện. Nếu biểu mẫu buộc họ chọn cluster, subnet, storage class, node pool hoặc tham số của từng cloud provider, người dùng phải hiểu cách nền tảng được xây dựng mới có thể hoàn thành một công việc vốn thuộc về sản phẩm platform.

Biểu mẫu nên bắt đầu từ **khả năng mà người dùng muốn có** và bối cảnh sử dụng khả năng đó. Platform chuyển yêu cầu có ý nghĩa này thành cấu hình kỹ thuật phù hợp thông qua profile, chính sách và workflow. Cách thiết kế đó giúp lập trình viên tập trung vào công việc của ứng dụng, đồng thời giúp platform team thay đổi hạ tầng mà không buộc mọi người dùng phải học lại giao diện.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, biểu mẫu là một phần của sản phẩm nội bộ. Nó cần giúp lập trình viên tự phục vụ, hiểu lựa chọn của mình, biết điều gì sẽ xảy ra sau khi gửi yêu cầu và nhận được kết quả có thể sử dụng.

## 1. Bắt đầu từ công việc của lập trình viên

Một biểu mẫu tự phục vụ thường được mở ra để hoàn thành một mục tiêu cụ thể:

- Tạo một service mới theo chuẩn của tổ chức.
- Cấp một database để ứng dụng lưu dữ liệu.
- Tạo queue để xử lý công việc nền.
- Đăng ký một API hoặc event.
- Tạo môi trường kiểm thử.
- Cấp quyền để service gọi một dependency.
- Thiết lập dashboard và cảnh báo cho một workload.

Người dùng thường biết mình muốn giải quyết việc gì, môi trường nào cần hỗ trợ và yêu cầu nghiệp vụ quan trọng ra sao. Họ có thể không biết nên chọn loại ổ đĩa, subnet, node pool hay cấu hình cụ thể của nhà cung cấp cloud nào.

Ví dụ, một lập trình viên muốn có database cho service checkout. Các câu hỏi phù hợp với họ có thể là:

- Database này phục vụ service nào?
- Dùng cho development, staging hay production?
- Dữ liệu có nhạy cảm hoặc thuộc nhóm cần kiểm soát đặc biệt không?
- Khối lượng sử dụng dự kiến ở mức nhỏ, vừa hay lớn?
- Dịch vụ có cần khả năng phục hồi cao hoặc mục tiêu khôi phục cụ thể không?
- Ai sở hữu và chịu trách nhiệm vận hành dữ liệu?

Các câu hỏi như cluster nào, subnet ID nào, storage class nào hay số replica cụ thể thuộc về quyết định triển khai của platform, trừ khi có lý do rõ ràng để người dùng cần kiểm soát chúng.

## 2. Phân biệt capability với implementation detail

**Capability** là khả năng mà platform cung cấp cho người dùng, diễn đạt theo kết quả họ cần đạt được. **Implementation detail** là cách platform thực hiện capability đó bằng hạ tầng, công nghệ và cấu hình cụ thể.

| Nhu cầu của người dùng (capability) | Chi tiết triển khai platform có thể tự quyết định |
|---|---|
| Cần database được quản lý cho service | Engine, cluster, subnet, storage class, encryption key và topology |
| Cần xử lý công việc nền | Message broker, queue implementation, partition và node pool |
| Cần một endpoint API nội bộ | Gateway, ingress controller, DNS, certificate và routing rule |
| Cần chạy một service container | Runtime, cluster, namespace, scheduler và node type |
| Cần lưu file của ứng dụng | Object storage, bucket policy, replication và lifecycle rule |
| Cần workload gọi một API | Identity provider, token audience, network policy và credential binding |
| Cần quan sát service | Telemetry collector, backend lưu trữ, dashboard provisioning và alert routing |

Sự phân biệt này tạo ra một hợp đồng rõ: người dùng khai báo mục đích và yêu cầu; platform lựa chọn cách triển khai nằm trong phạm vi được hỗ trợ.

Ví dụ, biểu mẫu có thể cung cấp lựa chọn “Database cho ứng dụng production, profile tiêu chuẩn”. Platform ánh xạ lựa chọn đó sang một engine được hỗ trợ, cấu hình backup, mã hóa, mạng riêng, giám sát và quota phù hợp. Khi platform chuyển sang một dịch vụ database được quản lý khác, biểu mẫu vẫn có thể giữ nguyên ý nghĩa đối với người dùng.

### 2.1. Capability phải có ý nghĩa ổn định

Một capability không nên chỉ là tên thân thiện đặt trước một tham số hạ tầng. “Database lớn” sẽ mơ hồ nếu không giải thích lớn theo dung lượng, tải, IOPS hay mức sẵn sàng. Cần mô tả capability bằng kết quả và đặc tính có thể kiểm chứng.

Ví dụ, profile database có thể phân biệt:

- **Development:** dùng cho phát triển và thử nghiệm, giới hạn tài nguyên, dữ liệu không nhạy cảm và có thể tạo lại.
- **Production standard:** có backup, mã hóa, giám sát và mục tiêu phục hồi theo chuẩn tổ chức.
- **Production high availability:** có cơ chế dự phòng và mục tiêu sẵn sàng cao hơn, đi kèm chi phí và yêu cầu vận hành tương ứng.

Tên profile phải liên kết với một hợp đồng kỹ thuật được quản lý. Không nên để cùng một tên nhưng mỗi môi trường hoặc nhóm lại có hành vi khác nhau mà không được công bố.

### 2.2. Đưa lựa chọn theo nhu cầu, không theo tên công nghệ

Nếu người dùng cần một queue, họ có thể chọn kiểu công việc như xử lý nền, cần thứ tự theo khóa hay cần phân phối đến nhiều consumer. Platform có thể quyết định dùng queue hay stream phù hợp. Nếu cần một endpoint, họ có thể chọn mức truy cập nội bộ hay công khai và yêu cầu bảo vệ; platform quyết định gateway và cơ chế mạng tương ứng.

Khi lựa chọn công nghệ là một phần quan trọng của quyết định người dùng, cần giải thích tác động của lựa chọn đó và cung cấp hỗ trợ. Không nên phơi bày danh sách công nghệ chỉ vì platform có nhiều loại tài nguyên.

## 3. Khám phá nhu cầu trước khi thiết kế trường biểu mẫu

Thiết kế biểu mẫu nên bắt đầu bằng việc quan sát người dùng thực hiện tác vụ. Đừng bắt đầu từ schema của Terraform, Kubernetes hoặc API cloud rồi biến mọi thuộc tính thành một trường nhập liệu.

Có thể tiến hành theo các bước:

1. Xác định người dùng và tình huống họ cần hoàn thành.
2. Quan sát quy trình hiện tại, các ticket và câu hỏi hỗ trợ thường gặp.
3. Ghi lại thông tin người dùng biết chắc, thông tin họ có thể chọn và thông tin platform có thể tự suy ra.
4. Xác định các quyết định ảnh hưởng đến bảo mật, chi phí, reliability hoặc quyền sở hữu.
5. Phân biệt trường bắt buộc, trường tùy chọn và trường chỉ xuất hiện trong tình huống đặc biệt.
6. Kiểm thử biểu mẫu với lập trình viên chưa tham gia thiết kế để tìm thuật ngữ khó hiểu và lựa chọn gây nhầm lẫn.

Một câu hỏi hữu ích là: “Nếu bỏ trường này, platform có còn cấp đúng khả năng mà người dùng cần không?” Nếu câu trả lời là có và giá trị đó có thể được suy ra an toàn, trường có thể không cần xuất hiện. Nếu trường quyết định rủi ro, chi phí hoặc hành vi nghiệp vụ, hãy giải thích tại sao cần hỏi.

### 3.1. Phân loại thông tin cần thu thập

| Loại thông tin | Ví dụ | Cách xử lý |
|---|---|---|
| Ý định | Tạo database cho service | Hỏi trực tiếp bằng ngôn ngữ của người dùng |
| Ngữ cảnh | Service, domain, môi trường | Có thể lấy từ catalog hoặc yêu cầu chọn |
| Yêu cầu chất lượng | Mức sẵn sàng, backup, thời gian phục hồi | Diễn đạt bằng profile hoặc mục tiêu dễ hiểu |
| Phân loại dữ liệu | Nội bộ, mật, dữ liệu cá nhân | Hỏi khi ảnh hưởng đến policy và nơi lưu trữ |
| Quy mô | Số lượng giao dịch, dung lượng dự kiến | Dùng khoảng hoặc profile nếu người dùng không biết số chính xác |
| Quyền sở hữu | Nhóm owner, kênh hỗ trợ | Lấy từ catalog hoặc identity khi có thể |
| Chi tiết triển khai | Subnet, node pool, storage class | Để platform ánh xạ tự động theo policy |
| Ngoại lệ | Cần engine hoặc cấu hình chưa có profile chuẩn | Mở quy trình review có lý do và owner |

### 3.2. Không hỏi lại thông tin platform đã biết

Nếu người dùng mở biểu mẫu từ trang service catalog, platform có thể đã biết service name, owner, domain và repository. Nếu người dùng tạo yêu cầu từ một môi trường cụ thể, môi trường đó có thể được điền sẵn. Nếu nhóm đã có quota hoặc profile mặc định, không nên buộc người dùng nhập lại.

Dữ liệu được điền sẵn phải hiển thị để người dùng kiểm tra và cần có nguồn rõ ràng. Nếu dữ liệu owner hoặc environment thay đổi, biểu mẫu cần xác minh lại trước khi gửi. Không dùng giá trị suy đoán làm cơ sở cấp quyền hoặc tài nguyên nhạy cảm.

## 4. Cấu trúc một biểu mẫu theo capability

Một biểu mẫu tốt có thể được tổ chức thành các nhóm thông tin theo trình tự người dùng suy nghĩ:

1. **Bạn muốn làm gì?** Chọn capability hoặc loại yêu cầu.
2. **Yêu cầu này dành cho đâu?** Chọn service, domain và môi trường.
3. **Nhu cầu sử dụng là gì?** Chọn profile, quy mô hoặc mục tiêu chất lượng.
4. **Có yêu cầu bảo vệ nào không?** Phân loại dữ liệu, quyền và phạm vi truy cập.
5. **Ai chịu trách nhiệm?** Xác nhận owner và thông tin liên hệ nếu cần.
6. **Xem lại và gửi.** Hiển thị tài nguyên sẽ được tạo, chi phí ước tính, policy áp dụng và bước tiếp theo.

Không phải biểu mẫu nào cũng cần đủ các nhóm. Tạo một service mới có thể cần thông tin repository và template; yêu cầu quyền truy cập có thể cần resource, role và lý do. Cần giữ biểu mẫu ngắn nhất có thể trong khi vẫn thu thập đủ thông tin để thực hiện yêu cầu an toàn.

### 4.1. Ví dụ: biểu mẫu yêu cầu database

Một biểu mẫu theo capability có thể trông như sau:

~~~text
Tạo database cho service

1. Service sử dụng database
   [checkout-api]

2. Môi trường
   ( ) Development
   ( ) Staging
   ( ) Production

3. Mục đích sử dụng
   ( ) Phát triển và kiểm thử
   ( ) Lưu dữ liệu giao dịch
   ( ) Phân tích hoặc báo cáo

4. Phân loại dữ liệu
   ( ) Dữ liệu nội bộ
   ( ) Dữ liệu mật
   ( ) Dữ liệu cá nhân hoặc dữ liệu cần kiểm soát đặc biệt

5. Profile vận hành
   ( ) Development
   ( ) Production standard
   ( ) Production high availability

6. Dung lượng dự kiến
   ( ) Nhỏ
   ( ) Trung bình
   ( ) Lớn
   ( ) Chưa rõ, cần tư vấn

7. Ghi chú hoặc yêu cầu đặc biệt
   [................................]

[ Xem lại yêu cầu ] [ Gửi yêu cầu ]
~~~

Biểu mẫu không yêu cầu người dùng biết engine, vùng cloud, subnet hay storage class. Platform ánh xạ profile và dữ liệu đầu vào sang cấu hình đã được phê duyệt.

### 4.2. Giải thích lựa chọn và hệ quả

Tên lựa chọn đơn thuần không đủ để người dùng quyết định. Mỗi profile nên giải thích:

- Dùng cho tình huống nào.
- Đặc tính nào được cung cấp, như backup, mã hóa hoặc dự phòng.
- Giới hạn và điều kiện sử dụng.
- Chi phí tương đối hoặc ước tính nếu có dữ liệu.
- Người dùng cần làm gì sau khi tài nguyên được cấp.
- Cách thay đổi hoặc nâng cấp profile về sau.

Ví dụ, “Production high availability” có thể đi kèm mô tả “Có dự phòng nhiều instance, backup theo lịch và mục tiêu phục hồi cao hơn; chi phí thường cao hơn profile tiêu chuẩn”. Chỉ công bố mục tiêu RPO/RTO, retention hoặc SLA khi platform đã định nghĩa và có khả năng thực hiện chúng.

## 5. Dùng profile và policy để ánh xạ sang hạ tầng

Biểu mẫu thu thập ý định. Một lớp cấu hình và policy chuyển ý định thành lựa chọn kỹ thuật. Có thể hình dung luồng xử lý gồm bốn phần:

- **Form schema:** định nghĩa câu hỏi, kiểu dữ liệu, lựa chọn, điều kiện hiển thị và validation.
- **Capability profile:** mô tả các mức dịch vụ được platform hỗ trợ.
- **Policy engine:** kiểm tra quyền, môi trường, dữ liệu, quota, vùng triển khai và điều kiện bắt buộc.
- **Provisioning workflow:** tạo tài nguyên, cập nhật catalog, trả trạng thái và liên kết vận hành.

Ví dụ, yêu cầu database production với dữ liệu mật có thể được ánh xạ sang profile được phê duyệt, yêu cầu mã hóa, backup, private connectivity, audit và quota phù hợp. Nếu profile đó không được phép ở môi trường đã chọn, policy phải giải thích lý do và gợi ý bước tiếp theo.

### 5.1. Ví dụ cấu hình capability profile

~~~yaml
capability:
  id: managed-database
  version: 1
  title: Database được quản lý
  profiles:
    - id: development
      description: Dùng cho phát triển, staging và thử nghiệm
      allowed_environments:
        - development
        - staging
      controls:
        encryption: required
        backup: limited
        private_network: required
    - id: production-standard
      description: Dùng cho service production thông thường
      allowed_environments:
        - production
      controls:
        encryption: required
        backup: scheduled
        monitoring: required
        private_network: required
    - id: production-ha
      description: Dùng cho workload cần mức sẵn sàng cao
      allowed_environments:
        - production
      controls:
        encryption: required
        backup: scheduled
        monitoring: required
        redundancy: multi-instance
        private_network: required
~~~

Đây là cấu hình minh họa cho cách tách capability profile khỏi giao diện. Một hệ thống thực tế cần schema đầy đủ hơn, gồm quota, owner, version, policy reference, mục tiêu phục hồi và cách ánh xạ profile sang tài nguyên cụ thể.

### 5.2. Mapping không nên bị nhúng cứng trong giao diện

Nếu biểu mẫu gửi trực tiếp tên cluster hoặc loại storage đến backend, giao diện đã phụ thuộc vào chi tiết triển khai. Khi kiến trúc thay đổi, mọi client có thể phải sửa theo. Thay vào đó, API nhận capability ID, profile ID, context và các yêu cầu có ý nghĩa.

Backend có thể ánh xạ cùng một profile sang cấu hình khác nhau theo region, environment, compliance boundary hoặc loại workload. Mapping phải có version và được kiểm thử để một thay đổi platform không âm thầm thay đổi hành vi của yêu cầu đã gửi.

## 6. Validation: giúp người dùng sửa yêu cầu trước khi gửi

Validation cần diễn ra ở nhiều lớp. Mục tiêu là phát hiện lỗi sớm, giải thích được và ngăn yêu cầu không hợp lệ đi vào provisioning.

### 6.1. Validation tại biểu mẫu

Kiểm tra định dạng và trường bắt buộc ngay khi người dùng nhập:

- Tên resource tuân thủ quy ước.
- Môi trường nằm trong danh sách hỗ trợ.
- Dung lượng nằm trong giới hạn được công bố.
- Lý do được cung cấp khi chọn ngoại lệ.
- Trường phụ thuộc được điền khi điều kiện tương ứng xuất hiện.

Thông báo nên nói rõ vấn đề và cách sửa. “Giá trị không hợp lệ” ít hữu ích hơn “Tên database chỉ được dùng chữ thường, số và dấu gạch ngang; không bắt đầu bằng dấu gạch ngang”.

### 6.2. Validation phía server

Client-side validation có thể bị bỏ qua hoặc gửi request trực tiếp. Backend cần kiểm tra lại:

- Danh tính người yêu cầu và quyền trên service.
- Capability/profile còn được hỗ trợ.
- Environment và owner có hợp lệ không.
- Quota và giới hạn tài nguyên.
- Data classification và policy liên quan.
- Dependency hoặc tên resource đã tồn tại.
- Các điều kiện bắt buộc trước khi provisioning.

Không được xem một lựa chọn hiển thị trong giao diện là bằng chứng rằng người dùng có quyền sử dụng nó.

### 6.3. Validation theo ngữ cảnh

Một trường hợp có thể hợp lệ ở development nhưng không hợp lệ ở production. Profile production có thể yêu cầu owner rõ ràng, backup, monitoring và phê duyệt bổ sung theo mức criticality. Validation nên dựa trên context đã xác thực, không chỉ dựa trên giá trị người dùng tự nhập.

### 6.4. Đưa lỗi policy về ngôn ngữ người dùng

Thông báo nên chỉ ra:

- Điều kiện nào chưa đáp ứng.
- Giá trị hoặc lựa chọn nào gây ra vấn đề.
- Người dùng có thể tự sửa hay cần owner/platform hỗ trợ.
- Có lựa chọn profile khác phù hợp không.
- Yêu cầu có được lưu thành draft hay cần tạo lại.

Không hiển thị thông tin nội bộ nhạy cảm của policy hoặc cấu hình bảo mật trong thông báo lỗi. Có thể cung cấp mã lỗi tham chiếu để nhóm hỗ trợ tra cứu.

## 7. Progressive disclosure và xử lý ngoại lệ

Biểu mẫu nên đưa các lựa chọn phổ biến lên trước và chỉ mở thêm chi tiết khi người dùng chọn một tình huống cần chúng. Cách này thường được gọi là progressive disclosure.

Ví dụ, khi chọn “Development”, người dùng có thể chỉ cần tên service, mục đích và profile mặc định. Khi chọn “Production”, biểu mẫu có thể hỏi thêm criticality, phân loại dữ liệu, backup hoặc mục tiêu phục hồi. Khi chọn “Dữ liệu cá nhân”, biểu mẫu có thể yêu cầu chỉ rõ mục đích xử lý và luồng truy cập.

Không nên ẩn các điều kiện quan trọng khiến người dùng bất ngờ sau khi gửi. Nếu lựa chọn làm thay đổi chi phí, phạm vi quyền, nơi lưu trữ hoặc thời gian cung cấp, hãy hiển thị trước khi xác nhận.

### 7.1. Cung cấp đường đi cho nhu cầu đặc biệt

Một số workload có yêu cầu mà profile chuẩn chưa đáp ứng. Không nên biến form thông thường thành danh sách dài mọi tham số kỹ thuật. Hãy cung cấp một luồng ngoại lệ có kiểm soát:

1. Người dùng mô tả kết quả cần đạt và lý do profile chuẩn chưa đáp ứng.
2. Hệ thống thu thập các thông tin bổ sung tối thiểu.
3. Owner hoặc nhóm platform có thẩm quyền review.
4. Policy quyết định phê duyệt, yêu cầu điều chỉnh hoặc từ chối.
5. Quyết định và cấu hình ngoại lệ được ghi nhận, có thời hạn rà soát nếu phù hợp.

Nếu ngoại lệ trở thành nhu cầu phổ biến, platform team nên xem xét tạo profile mới hoặc mở rộng capability. Việc lặp lại cùng một ngoại lệ là dấu hiệu catalog capability hoặc profile đang thiếu lựa chọn.

### 7.2. Cho phép người dùng nâng cao mà không làm rối luồng mặc định

Một số người dùng có chuyên môn cần tùy chỉnh thêm. Có thể cung cấp phần “Tùy chọn nâng cao” với giới hạn rõ, mô tả tác động và policy tương ứng. Các trường này vẫn phải dùng ngôn ngữ capability, có validation và không mở quyền truy cập vào mọi chi tiết control plane.

## 8. Hiển thị bản xem trước trước khi gửi

Trước khi thực hiện hành động có chi phí hoặc ảnh hưởng đến môi trường, người dùng nên được xem lại yêu cầu ở dạng dễ hiểu.

Bản xem trước có thể hiển thị:

- Capability và profile được chọn.
- Service, owner và environment liên quan.
- Tài nguyên hoặc workflow dự kiến được tạo.
- Các policy và baseline controls sẽ áp dụng.
- Chi phí ước tính hoặc mức chi phí tương đối, nếu có dữ liệu.
- Quota sẽ sử dụng.
- Thời gian xử lý dự kiến, nếu có dữ liệu lịch sử đáng tin cậy.
- Phê duyệt cần thiết và bước tiếp theo.
- Các giới hạn hoặc trách nhiệm của người yêu cầu.

Không nên hiển thị số liệu thời gian hoặc chi phí như cam kết nếu chỉ là ước lượng. Cần nêu rõ đơn vị, khoảng thời gian và giả định. Với yêu cầu có thể tạo tài nguyên tính phí, người dùng cần hiểu điều gì sẽ phát sinh trước khi xác nhận.

## 9. Thiết kế API phía sau biểu mẫu

Biểu mẫu chỉ là một client. Capability API nên độc lập với giao diện web để có thể được gọi từ CLI, portal khác hoặc workflow tự động.

Một request có thể diễn đạt ý định như sau:

~~~json
{
  "capability": "managed-database",
  "profile": "production-standard",
  "context": {
    "service": "checkout-api",
    "environment": "production",
    "owner": "group:commerce"
  },
  "requirements": {
    "purpose": "transaction-storage",
    "dataClassification": "confidential",
    "capacity": "medium"
  },
  "requestMetadata": {
    "idempotencyKey": "req-2026-00421"
  }
}
~~~

Payload trên mô tả capability và bối cảnh. Nó không yêu cầu client gửi cluster, subnet hay storage class. Backend phải lấy danh tính người yêu cầu từ principal đã xác thực, không tin một trường requestedBy do client tự khai báo. Sau đó backend kiểm tra quyền, xác minh service và owner, áp dụng policy, chọn implementation và tạo workflow.

### 9.1. Phản hồi và trạng thái yêu cầu

Provisioning thường không hoàn tất ngay trong một request HTTP. API có thể trả về mã yêu cầu và trạng thái ban đầu:

~~~json
{
  "requestId": "provision-8f31",
  "status": "accepted",
  "statusUrl": "/v1/requests/provision-8f31",
  "nextAction": "Track provisioning progress"
}
~~~

Các trạng thái có thể gồm:

| Trạng thái | Ý nghĩa với người dùng |
|---|---|
| Draft | Yêu cầu đang được soạn |
| Submitted | Đã gửi và đang chờ kiểm tra |
| Needs approval | Cần owner hoặc approver xem xét |
| Provisioning | Nền tảng đang tạo hoặc cấu hình tài nguyên |
| Ready | Tài nguyên đã sẵn sàng và có thông tin sử dụng |
| Failed | Không thể hoàn tất; có nguyên nhân và hướng xử lý |
| Cancelled | Yêu cầu đã được hủy |
| Deprovisioning | Đang thu hồi tài nguyên theo yêu cầu hoặc chính sách |

Trạng thái phải có định nghĩa và chuyển tiếp hợp lệ. Không nên hiển thị “thành công” ngay khi request được tiếp nhận. Khi tài nguyên sẵn sàng, kết quả cần cung cấp endpoint, hướng dẫn kết nối, owner, dashboard và các liên kết cần thiết.

### 9.2. Idempotency và xử lý gửi lặp

Người dùng có thể bấm gửi nhiều lần do mạng chậm hoặc trình duyệt không nhận được phản hồi. API cần hỗ trợ idempotency để một yêu cầu được gửi lại không tạo nhiều tài nguyên trùng lặp.

Backend nên ghi nhận idempotency key cùng kết quả của yêu cầu. Cùng một key với cùng payload có thể trả lại request đã tồn tại; cùng key nhưng payload khác cần được xử lý theo hợp đồng rõ ràng. Cũng cần có quy trình phát hiện yêu cầu trùng theo service, capability và tài nguyên mục tiêu.

## 10. Kết nối biểu mẫu với service catalog và vòng đời tài nguyên

Biểu mẫu không kết thúc khi tài nguyên được tạo. Kết quả cần được đăng ký vào service catalog hoặc hệ thống quản lý tương ứng để có owner, quan hệ và thông tin vận hành.

Khi provisioning hoàn tất, platform có thể:

- Tạo hoặc cập nhật bản ghi resource.
- Liên kết resource với service và owner.
- Ghi profile, environment, lifecycle và criticality.
- Tạo liên kết đến dashboard, log, runbook và hướng dẫn truy cập.
- Ghi nhận quota và metadata chi phí.
- Theo dõi ngày tạo, nguồn yêu cầu và workflow đã thực hiện.
- Cung cấp hành động thay đổi profile, mở rộng hoặc thu hồi theo quyền.

Nếu người dùng tạo queue cho service, catalog nên thể hiện quan hệ service sử dụng queue đó. Khi service bị retire, platform có thể tìm các resource liên quan để đề xuất hoặc thực hiện quy trình thu hồi có kiểm soát.

Không nên biến catalog thành nơi lưu secret hoặc credential. Chỉ lưu tham chiếu đến secret manager và metadata cần thiết để quản lý dependency.

## 11. Bảo mật và quản trị trong luồng self-service

Self-service không có nghĩa mọi người dùng được phép tự cấp mọi tài nguyên. Biểu mẫu cần gắn với danh tính và policy của tổ chức.

Các nguyên tắc chính:

- **Authentication:** xác định chính xác người hoặc workload gửi yêu cầu.
- **Authorization:** kiểm tra người dùng có quyền trên service, environment và capability hay không.
- **Least privilege:** chỉ cấp quyền và tài nguyên cần thiết cho mục đích đã khai báo.
- **Separation of duties:** yêu cầu có rủi ro cao có thể cần owner hoặc approver độc lập.
- **Policy as code:** kiểm tra quy tắc nhất quán ở backend và pipeline.
- **Audit:** lưu ai yêu cầu, ai phê duyệt, policy nào áp dụng, thay đổi nào được thực hiện và kết quả.
- **Data protection:** không thu thập dữ liệu nhạy cảm không cần thiết; bảo vệ thông tin được nhập và hiển thị.
- **Lifecycle:** quản lý thay đổi, gia hạn, deprecation và thu hồi tài nguyên.

Biểu mẫu chỉ nên yêu cầu thông tin phục vụ quyết định. Nếu cần credential, hãy tạo hoặc liên kết credential qua secret manager; không yêu cầu người dùng dán token vào một trường văn bản thông thường.

### 11.1. Approval theo rủi ro

Không phải mọi yêu cầu đều cần phê duyệt thủ công. Nếu yêu cầu phù hợp profile chuẩn, người dùng có quyền và policy đều đạt, platform có thể xử lý tự động. Nếu yêu cầu vượt quota, dùng dữ liệu nhạy cảm hoặc cần ngoại lệ, hệ thống có thể chuyển sang approval workflow.

Cần hiển thị rõ lý do cần phê duyệt, ai có thể phê duyệt và điều gì sẽ xảy ra sau đó. Trạng thái chờ không nên khiến người dùng phải đoán xem yêu cầu đã bị mất hay chưa.

## 12. Trải nghiệm người dùng: ngôn ngữ, khả năng tiếp cận và phản hồi

Biểu mẫu là một giao diện sản phẩm, vì vậy cần được thiết kế và kiểm thử như một sản phẩm thực sự.

### 12.1. Dùng ngôn ngữ của người dùng

Nhãn trường nên diễn đạt mục đích. “Môi trường sử dụng” dễ hiểu hơn “target namespace”. “Mức độ sẵn sàng mong muốn” dễ hiểu hơn “replica count”. Nếu thuật ngữ kỹ thuật cần thiết, hãy giải thích bằng mô tả ngắn hoặc liên kết tài liệu.

Tránh dùng một từ như “size” mà không nói rõ nó chỉ dung lượng, hiệu năng hay mức tài nguyên. Với lựa chọn profile, mô tả cần cho biết đặc tính và hệ quả.

### 12.2. Giữ biểu mẫu dễ tiếp cận

- Có label gắn với từng trường, không chỉ dùng placeholder.
- Hỗ trợ điều hướng bằng bàn phím và thứ tự focus hợp lý.
- Hiển thị lỗi cạnh trường liên quan và có thể đọc bằng công nghệ hỗ trợ.
- Không chỉ dùng màu sắc để thể hiện trạng thái.
- Đảm bảo độ tương phản, kích thước vùng tương tác và thông báo trạng thái.
- Giữ dữ liệu người dùng đã nhập khi validation thất bại.
- Có thể lưu draft và tiếp tục sau nếu workflow dài.

### 12.3. Hỗ trợ người dùng khi yêu cầu đang chạy

Sau khi gửi, giao diện cần cung cấp request ID, trạng thái hiện tại, thời điểm cập nhật gần nhất và bước tiếp theo. Khi thất bại, lỗi cần chỉ ra nguyên nhân có thể xử lý, ví dụ quota vượt giới hạn, profile không được hỗ trợ ở môi trường này hoặc quyền chưa đủ.

Nếu cần can thiệp thủ công, hiển thị owner hoặc kênh hỗ trợ. Nếu workflow đang chờ approval, cho người yêu cầu biết ai cần hành động và có thể theo dõi tiến độ ra sao.

## 13. Ví dụ luồng tự phục vụ hoàn chỉnh

Giả sử một nhóm muốn tạo queue cho notification service. Họ mở service catalog, chọn notification service và yêu cầu capability “Xử lý công việc nền”.

1. Biểu mẫu điền sẵn service và owner từ catalog.
2. Người dùng chọn môi trường production.
3. Người dùng chọn mục đích “Gửi thông báo có thể xử lý trễ” và mức tải dự kiến.
4. Platform đề xuất profile queue chuẩn, giải thích giới hạn và cơ chế lưu message.
5. Policy kiểm tra owner, quyền, quota và yêu cầu bảo vệ dữ liệu.
6. Nếu yêu cầu đạt policy, workflow tự động tạo queue và cấp identity cho workload.
7. Platform cập nhật catalog với quan hệ notification service sử dụng queue.
8. Giao diện hiển thị endpoint hoặc tên logical resource, hướng dẫn tích hợp, dashboard và runbook.
9. Nếu bước cấp phát thất bại, người dùng nhận thông báo có request ID, nguyên nhân và hành động tiếp theo.

Sơ đồ minh họa:

~~~mermaid
flowchart TD
    A[Chọn capability cần dùng] --> B[Điền context và nhu cầu]
    B --> C[Hiển thị profile phù hợp]
    C --> D[Xem trước tác động và chi phí]
    D --> E[Gửi yêu cầu]
    E --> F[Authenticate and authorize]
    F --> G[Validate policy and quota]
    G --> H{Cần approval?}
    H -->|Có| I[Approval workflow]
    H -->|Không| J[Provisioning workflow]
    I --> J
    J --> K{Provisioning thành công?}
    K -->|Có| L[Register resource in catalog]
    K -->|Không| M[Hiển thị lỗi và hướng xử lý]
    L --> N[Trả kết quả và liên kết vận hành]
~~~

Trong luồng này, người dùng chọn khả năng cần có và mô tả nhu cầu. Platform chịu trách nhiệm xác thực, áp dụng policy, lựa chọn hạ tầng và thực hiện workflow. Kết quả được đưa trở lại catalog để quản lý trong suốt vòng đời.

## 14. Đo lường chất lượng biểu mẫu và self-service

Không nên đánh giá biểu mẫu chỉ bằng số lượt mở hoặc số yêu cầu được gửi. Mục tiêu là giúp người dùng hoàn thành công việc đúng, an toàn và ít ma sát.

| Chỉ số | Ý nghĩa |
|---|---|
| Form completion rate | Tỷ lệ người bắt đầu và hoàn tất biểu mẫu |
| Abandonment rate | Tỷ lệ rời biểu mẫu trước khi gửi |
| Time to submit | Thời gian người dùng cần để hoàn thành yêu cầu |
| First-pass success | Tỷ lệ yêu cầu vượt validation và provisioning ngay lần đầu |
| Manual intervention rate | Tỷ lệ yêu cầu cần platform team can thiệp |
| Approval lead time | Thời gian chờ phê duyệt |
| Provisioning lead time | Thời gian từ lúc gửi đến khi tài nguyên sẵn sàng |
| Validation failure rate | Tỷ lệ lỗi theo trường hoặc quy tắc policy |
| Duplicate request rate | Tỷ lệ yêu cầu trùng |
| User satisfaction | Mức hài lòng sau khi hoàn thành tác vụ |
| Cost per provisioned resource | Chi phí trung bình để cung cấp và duy trì tài nguyên |

Cần phân tích các chỉ số theo capability, profile, environment và nhóm người dùng. Tỷ lệ hoàn tất thấp có thể do biểu mẫu quá dài, thuật ngữ khó hiểu, profile thiếu hoặc quyền chưa được cấu hình. Thời gian provisioning cao có thể xuất phát từ backend hoặc approval, không phải giao diện. Không nên sửa biểu mẫu để che một điểm nghẽn ở workflow.

Phản hồi định tính cũng rất quan trọng. Phỏng vấn người dùng đã hoàn tất và người đã bỏ dở giúp phát hiện câu hỏi không cần thiết, lựa chọn khó hiểu hoặc kết quả chưa đủ hướng dẫn.

## 15. Những sai lầm thường gặp

### 15.1. Biến biểu mẫu thành màn hình cấu hình hạ tầng

Hiển thị quá nhiều tham số như subnet, node pool, disk class hoặc replica count khiến người dùng phải hiểu implementation detail. Hãy cung cấp capability profile và để platform ánh xạ các chi tiết đó.

### 15.2. Dùng nhãn thân thiện nhưng không có hợp đồng rõ ràng

Một lựa chọn tên “Production ready” không có ý nghĩa nếu không định nghĩa backup, monitoring, availability và trách nhiệm vận hành. Mỗi profile cần có tiêu chí và cách kiểm chứng.

### 15.3. Thu thập quá nhiều dữ liệu

Mỗi trường làm tăng thời gian, khả năng nhập sai và công sức duy trì schema. Chỉ hỏi thông tin cần cho quyết định; dùng dữ liệu từ catalog hoặc identity khi đáng tin cậy.

### 15.4. Ẩn chi phí và giới hạn

Người dùng có thể chọn profile đắt hoặc vượt quota mà không biết. Hãy hiển thị chi phí ước tính, giới hạn và điều kiện trước khi gửi.

### 15.5. Chỉ kiểm tra ở giao diện

Request có thể được gửi từ CLI hoặc client khác. Backend phải kiểm tra quyền, quota và policy độc lập với validation của form.

### 15.6. Không có luồng cho trường hợp đặc biệt

Nếu người dùng phải liên hệ riêng mỗi khi nhu cầu vượt profile chuẩn, self-service bị đứt đoạn. Cần một quy trình ngoại lệ có owner, lý do, review và audit.

### 15.7. Không quản lý thay đổi của capability

Nếu ý nghĩa profile thay đổi mà không có version hoặc thông báo, cùng một request có thể tạo ra kết quả khác theo thời gian. Cần version hóa schema và profile, ghi nhận cấu hình đã áp dụng và có quy trình deprecation.

### 15.8. Không hoàn tất vòng đời sau provisioning

Tạo tài nguyên mà không cập nhật catalog, owner, dashboard và quy trình thu hồi sẽ khiến tài nguyên khó quản lý. Kết quả self-service phải bao gồm thông tin sử dụng và vận hành.

## 16. Nguyên tắc thực hành

- Thiết kế biểu mẫu từ công việc và capability người dùng cần hoàn thành.
- Hỏi về mục đích, môi trường, dữ liệu, quy mô và mức chất lượng cần thiết.
- Để platform lựa chọn cluster, subnet, storage class, runtime và chi tiết triển khai theo policy.
- Dùng profile có ý nghĩa rõ ràng, có tiêu chí, giới hạn và chi phí được công bố.
- Điền sẵn dữ liệu đáng tin cậy từ service catalog hoặc identity và cho phép người dùng xác nhận.
- Áp dụng progressive disclosure cho các câu hỏi chỉ cần trong tình huống cụ thể.
- Kiểm tra cả ở client và server; không xem dữ liệu form là bằng chứng quyền truy cập.
- Cung cấp preview, approval workflow, trạng thái rõ ràng và thông báo lỗi có thể hành động.
- Hỗ trợ idempotency, audit, catalog registration và quản lý vòng đời tài nguyên.
- Đo thời gian hoàn thành, first-pass success, can thiệp thủ công và sự hài lòng để cải tiến.

Biểu mẫu tự phục vụ tốt giúp lập trình viên yêu cầu đúng khả năng cần cho ứng dụng bằng ngôn ngữ họ hiểu. Platform chuyển yêu cầu đó thành cấu hình hạ tầng qua profile, policy và workflow được quản lý. Khi giao diện tập trung vào ý định, kết quả và trách nhiệm của người dùng, platform có thể thay đổi công nghệ bên dưới mà vẫn giữ trải nghiệm nhất quán, đồng thời giảm lỗi cấu hình và công việc hỗ trợ thủ công.

