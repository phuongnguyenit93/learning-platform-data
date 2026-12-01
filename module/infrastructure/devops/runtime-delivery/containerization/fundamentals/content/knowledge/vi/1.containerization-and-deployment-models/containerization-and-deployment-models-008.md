# Nền tảng container hóa và lựa chọn mô hình triển khai

## Lợi ích và chi phí của container hóa trong phát triển và vận hành

Container hóa đóng gói ứng dụng cùng các thành phần cần thiết để chạy ứng dụng thành một image có thể phân phối và khởi chạy nhất quán trên những môi trường tương thích. Cách làm này giúp nhóm phát triển kiểm soát môi trường thực thi, còn nhóm vận hành có một đơn vị triển khai rõ ràng. Tuy nhiên, container cũng đưa thêm công việc về xây dựng image, quản lý runtime, mạng, lưu trữ, tài nguyên, bảo mật và giám sát.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image và các layer đóng gói ứng dụng, cách runtime khởi chạy container, cách namespaces và cgroups hỗ trợ cô lập tiến trình và giới hạn tài nguyên, cũng như sự khác nhau giữa container và máy ảo. Các kiến thức đó giúp đánh giá lợi ích và chi phí trong toàn bộ vòng đời phát triển, phân phối và vận hành, thay vì xem container là lựa chọn mặc định cho mọi ứng dụng.

### 1. Container hóa thay đổi cách đóng gói và triển khai như thế nào?

Một image thường chứa filesystem của ứng dụng, runtime hoặc thư viện cần thiết và metadata để khởi chạy. Image được tạo từ các layer; những layer không thay đổi có thể được tái sử dụng trong quá trình build và phân phối. Khi chạy, container runtime tạo tiến trình từ image, thiết lập filesystem, mạng và các giới hạn cần thiết.

Container thường chia sẻ kernel của hệ điều hành máy chủ. Namespaces tạo các góc nhìn cô lập cho những tài nguyên như process, network và mount; cgroups theo dõi hoặc giới hạn mức sử dụng CPU, bộ nhớ và một số tài nguyên khác. Vì không phải khởi động một kernel khách riêng cho từng container, container thường khởi chạy nhanh và dùng ít tài nguyên nền hơn một máy ảo có hệ điều hành riêng. Mức cô lập của container vẫn phụ thuộc vào kernel, cấu hình runtime, quyền tiến trình và cấu hình máy chủ.

Image là mẫu bất biến dùng để tạo container; container là một phiên bản tiến trình đang chạy. Cấu hình theo môi trường, thông tin xác thực và dữ liệu cần lưu lâu dài nên được đưa vào qua cơ chế cấu hình, secret và volume phù hợp, thay vì đóng cứng vào image.

| Khía cạnh | Container | Máy ảo (VM) |
|---|---|---|
| Đơn vị đóng gói | Ứng dụng và user space cần thiết | Hệ điều hành khách cùng ứng dụng |
| Kernel | Thường chia sẻ kernel của host | Có kernel của hệ điều hành khách |
| Khởi động | Thường nhanh vì khởi chạy tiến trình | Thường lâu hơn vì khởi động cả hệ điều hành |
| Mật độ triển khai | Có thể chạy nhiều workload trên cùng host với chi phí nền thấp hơn | Mỗi VM cần tài nguyên cho hệ điều hành khách |
| Cô lập | Dựa trên cơ chế kernel và cấu hình runtime | Có ranh giới ảo hóa phần cứng và kernel riêng |
| Phù hợp | Đóng gói, phân phối và mở rộng ứng dụng | Cần hệ điều hành riêng, kernel khác hoặc ranh giới cô lập mạnh hơn |

Đây là những đặc điểm điển hình, không phải bảo đảm tuyệt đối về hiệu năng hay an toàn. VM vẫn có thể chạy container bên trong; hai cách triển khai thường được kết hợp để tận dụng ưu điểm của từng lớp.

### 2. Lợi ích trong phát triển phần mềm

**Môi trường nhất quán hơn.** Image có thể xác định phiên bản runtime, thư viện hệ thống và công cụ mà ứng dụng cần. Thành viên nhóm, máy CI và môi trường kiểm thử có thể dùng cùng một cách đóng gói. Điều này giảm sai khác do máy cá nhân cài phiên bản thư viện khác nhau. Tính nhất quán chỉ đạt được khi nhóm cũng quản lý phiên bản image nền, dependency, kiến trúc CPU và cấu hình bên ngoài một cách có chủ đích.

**Thiết lập môi trường nhanh và dễ lặp lại.** Thay vì yêu cầu từng người cài đặt nhiều dịch vụ phụ trợ, nhóm có thể mô tả các thành phần như cơ sở dữ liệu, cache hoặc message broker bằng cấu hình container. Một môi trường thử nghiệm có thể được tạo lại khi cần và loại bỏ sau khi hoàn thành. Điều này hữu ích khi onboarding thành viên mới, chạy integration test hoặc tái hiện lỗi.

**Giảm xung đột dependency.** Các ứng dụng cần phiên bản runtime hoặc thư viện hệ thống khác nhau có thể chạy trong những container riêng. Việc nâng cấp dependency của một dịch vụ ít tác động trực tiếp đến môi trường của dịch vụ khác. Sự cô lập này không thay thế quản lý tương thích API, schema dữ liệu hay giao thức giữa các dịch vụ.

**Chuẩn hóa quy trình build và kiểm thử.** Image có thể trở thành đầu ra của pipeline CI. Pipeline build image, chạy kiểm thử, quét lỗ hổng và gắn mã định danh phiên bản trước khi đưa image vào registry. Nhờ vậy, nhóm có thể kiểm thử đúng artifact sẽ được triển khai, thay vì build lại từ source theo cách khác nhau ở từng môi trường.

**Hỗ trợ cộng tác và tự động hóa.** Dockerfile hoặc cấu hình build được lưu cùng mã nguồn, giúp quy trình tạo môi trường có thể review và quản lý phiên bản. Các công cụ CI có thể chạy job trong môi trường được kiểm soát, còn nhóm phát triển có thể tái sử dụng cache layer để giảm thời gian build khi dependency ít thay đổi.

Những lợi ích này không tự xuất hiện chỉ vì ứng dụng đã được đưa vào container. Dockerfile cần có tính tái lập, tag image phải được quản lý rõ ràng, cấu hình nhạy cảm phải được tách riêng và các bước kiểm thử cần chạy trên artifact thực tế.

### 3. Lợi ích trong vận hành và triển khai

**Phân phối cùng một artifact.** Khi pipeline tạo ra một image đã được kiểm thử, các môi trường có thể nhận cùng image đó và cung cấp cấu hình riêng tại thời điểm chạy. Cách làm này giảm nguy cơ khác biệt do build lại ở staging và production. Để xác định chính xác artifact, nên quản lý tag bất biến hoặc digest thay vì phụ thuộc vào tag có thể bị ghi đè như `latest`.

**Triển khai và khôi phục có thể tự động hóa.** Container phù hợp với quy trình triển khai có phiên bản: kéo image, khởi chạy instance mới, kiểm tra tình trạng, chuyển lưu lượng và thu hồi instance cũ. Nếu phiên bản mới gặp lỗi, hệ thống có thể quay lại image trước đó, miễn là thay đổi dữ liệu và schema vẫn tương thích với phiên bản cũ.

**Mở rộng workload linh hoạt.** Với ứng dụng được thiết kế phù hợp, nền tảng có thể tăng hoặc giảm số container theo tải. Một host có thể chạy nhiều workload hơn so với cách cấp một VM đầy đủ cho từng ứng dụng, nhờ chi phí nền thấp hơn. Mức tiết kiệm thực tế phụ thuộc vào giới hạn CPU và bộ nhớ, mức sử dụng tài nguyên, mật độ tiến trình và chi phí của lớp điều phối.

**Quản lý tài nguyên có cấu trúc.** Cgroups cho phép đặt giới hạn hoặc theo dõi tài nguyên của container. Điều này giúp tránh để một tiến trình tiêu thụ toàn bộ tài nguyên máy chủ. Giới hạn quá thấp lại có thể làm ứng dụng bị throttling hoặc bị hệ thống dừng khi vượt ngưỡng bộ nhớ; vì vậy cần kết hợp cấu hình với đo đạc và cảnh báo.

**Tạo nền tảng triển khai tiêu chuẩn.** Cùng một định dạng image và giao diện runtime có thể được sử dụng trên máy phát triển, máy chủ đơn lẻ hoặc nền tảng điều phối. Nhóm vận hành có thể chuẩn hóa logging, health check, cấu hình, chính sách mạng và quy trình cập nhật cho nhiều dịch vụ. Khả năng di chuyển vẫn bị giới hạn bởi kiến trúc CPU, kernel, driver, dịch vụ bên ngoài và tính năng riêng của nền tảng đích.

### 4. Chi phí và đánh đổi cần tính đến

Container hóa chuyển một phần công việc từ cài đặt môi trường thủ công sang thiết kế, duy trì và vận hành nền tảng container. Tổng chi phí vì thế gồm cả chi phí nhìn thấy trực tiếp và chi phí phát sinh từ độ phức tạp mới.

| Nhóm chi phí | Vì sao phát sinh | Cách kiểm soát |
|---|---|---|
| Chuyển đổi ứng dụng | Cần viết Dockerfile, tách cấu hình, xử lý filesystem, tín hiệu dừng và tiến trình nền | Thử nghiệm với một dịch vụ, chuẩn hóa mẫu build và tài liệu vận hành |
| Build và phân phối image | Cần CI, registry, lưu trữ layer, băng thông, quản lý tag và dọn image cũ | Tối ưu thứ tự layer, dùng cache hợp lý, đặt chính sách lưu giữ và kiểm soát dung lượng |
| Hạ tầng và điều phối | Cần host, runtime, mạng, storage và có thể cả nền tảng điều phối | Chọn mức nền tảng vừa đủ; chỉ bổ sung orchestration khi nhu cầu vận hành biện minh cho nó |
| Bảo mật | Image nền và dependency có thể chứa lỗ hổng; cấu hình sai có thể cấp quyền quá rộng | Quét image, cập nhật bản vá, chạy non-root, giới hạn capability và quản lý secret riêng |
| Lưu trữ dữ liệu | Filesystem của container có vòng đời gắn với container; dữ liệu cần tồn tại phải dùng storage phù hợp | Dùng volume hoặc dịch vụ dữ liệu, kiểm thử backup và khôi phục |
| Mạng và giao tiếp | Nhiều container tạo thêm địa chỉ, DNS, cổng, chính sách và điểm lỗi mạng | Thiết kế luồng mạng rõ ràng, giới hạn kết nối và kiểm thử khi dịch vụ mất liên lạc |
| Quan sát và xử lý sự cố | Log, metric và trace phân tán qua nhiều instance; container có thể bị thay thế thường xuyên | Chuẩn hóa log có cấu trúc, metric, trace, health check và định danh phiên bản |
| Kỹ năng và quy trình | Nhóm cần hiểu image, runtime, Linux, bảo mật và công cụ triển khai | Đào tạo theo vai trò, tự động hóa thao tác lặp lại và duy trì runbook |

**Độ phức tạp vận hành có thể tăng.** Một ứng dụng chạy ổn định trên một máy chủ có thể trở nên khó theo dõi hơn nếu được chia thành nhiều container và dịch vụ. Khi bổ sung orchestration, nhóm phải quản lý scheduling, service discovery, rollout, policy, cấu hình cluster và nâng cấp nền tảng. Orchestrator giải quyết nhiều vấn đề ở quy mô lớn, nhưng cũng tạo thêm một hệ thống quan trọng cần vận hành.

**Container không loại bỏ chi phí tài nguyên.** Mỗi container vẫn dùng CPU, bộ nhớ, dung lượng filesystem, network và tài nguyên kernel. Image lớn làm tăng thời gian tải và dung lượng registry; quá nhiều layer hoặc tiến trình có thể làm tăng áp lực lên host. Các giới hạn cgroups cần được đo và điều chỉnh theo tải thực tế. Nếu workload cần kernel riêng hoặc phụ thuộc phần cứng đặc thù, VM có thể là lớp phù hợp hơn.

**Dữ liệu có trạng thái cần thiết kế riêng.** Container có thể bị xóa và tạo lại trong quá trình cập nhật hoặc tự phục hồi. Dữ liệu ghi vào lớp writable của container có thể mất khi container bị thay thế. Cơ sở dữ liệu, file tải lên và dữ liệu cần tồn tại lâu dài phải đặt trên volume hoặc dịch vụ lưu trữ phù hợp, kèm theo backup, kiểm tra khôi phục, quyền truy cập và kế hoạch nâng cấp schema.

**Bảo mật cần được quản lý xuyên suốt chuỗi cung ứng.** Image có thể kế thừa lỗ hổng từ image nền hoặc dependency. Registry, pipeline build, quyền truy cập socket runtime và cấu hình container đều có thể trở thành điểm tấn công. Container chia sẻ kernel host nên một lỗ hổng kernel hoặc cấu hình cô lập yếu có thể ảnh hưởng rộng hơn phạm vi một container. Các biện pháp cơ bản gồm dùng image nền đáng tin cậy và có phiên bản rõ ràng, quét và cập nhật image, chạy tiến trình với quyền tối thiểu, hạn chế capability, tránh chạy privileged khi không cần, quản lý secret ngoài image và cập nhật host.

**Khả năng quan sát và gỡ lỗi thay đổi.** Container có thể được tạo lại với ID mới, di chuyển giữa các host hoặc kết thúc trước khi người vận hành truy cập trực tiếp. Vì vậy, log không nên chỉ tồn tại bên trong filesystem của container; metric cần phản ánh mức sử dụng và giới hạn tài nguyên; trace cần liên kết các lời gọi giữa dịch vụ. Runbook cũng cần mô tả cách lấy log, kiểm tra health, xem sự kiện runtime và xác định image đang chạy.

### 5. Khi nào lợi ích vượt chi phí?

Container hóa thường có giá trị rõ khi nhóm cần tái tạo môi trường thường xuyên, có nhiều dịch vụ hoặc dependency khác nhau, triển khai qua nhiều giai đoạn, tự động hóa CI/CD hay mở rộng workload theo nhu cầu. Nó cũng hữu ích khi một tổ chức muốn chuẩn hóa cách đóng gói và kiểm soát artifact giữa nhiều nhóm.

Chi phí có thể lớn hơn lợi ích nếu ứng dụng nhỏ, ít thay đổi, chỉ chạy trên một máy chủ ổn định và không gặp vấn đề về môi trường. Một ứng dụng phụ thuộc sâu vào kernel, driver hoặc thiết bị chuyên dụng cũng có thể cần cách triển khai khác. Trong các trường hợp đó, vẫn có thể dùng container cho build hoặc kiểm thử mà chưa cần đưa toàn bộ workload vào nền tảng điều phối.

Trước khi quyết định, nên xem xét các câu hỏi sau:

- **Mức độ khác biệt giữa các môi trường:** Có thường gặp lỗi do phiên bản runtime, thư viện hoặc công cụ cài đặt không đồng nhất không?
- **Tần suất và cách phát hành:** Nhóm có cần build một lần, triển khai nhiều môi trường, rollback theo phiên bản hoặc phát hành thường xuyên không?
- **Kiến trúc ứng dụng:** Ứng dụng có thể chạy như tiến trình foreground, nhận cấu hình từ bên ngoài và lưu dữ liệu ra storage riêng không?
- **Tải và tài nguyên:** Workload có cần mở rộng linh hoạt, chia sẻ host hoặc đặt giới hạn tài nguyên theo dịch vụ không?
- **Yêu cầu cô lập và tuân thủ:** Ranh giới bảo mật của container có đáp ứng yêu cầu không, hay cần VM hoặc một lớp cô lập bổ sung?
- **Năng lực vận hành:** Nhóm có thể duy trì registry, runtime, cập nhật bảo mật, giám sát, backup và xử lý sự cố không?
- **Chi phí nền tảng:** Phần tiết kiệm từ môi trường nhất quán, tự động hóa và sử dụng tài nguyên có lớn hơn chi phí hạ tầng và nhân lực mới không?

Không nên đồng nhất việc dùng container với việc phải dùng Kubernetes hoặc một nền tảng orchestration tương đương. Với một số hệ thống, runtime trên một hoặc vài máy chủ cùng quy trình triển khai đơn giản đã đáp ứng nhu cầu. Orchestration phù hợp hơn khi số lượng workload, yêu cầu sẵn sàng, khả năng mở rộng và nhu cầu tự động hóa đủ lớn để bù chi phí quản lý cluster.

### 6. Ví dụ: đánh giá một dịch vụ API

Giả sử một nhóm phát triển dịch vụ API Java. Trước đây, mỗi môi trường tự cài JRE và cấu hình thư viện. Máy của lập trình viên có thể dùng phiên bản JRE khác máy CI hoặc máy production, khiến lỗi khó tái hiện. Nhóm chuyển sang build một image từ artifact đã kiểm thử:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 build/libs/service.jar /app/service.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Ví dụ này đóng gói JRE và file JAR, đồng thời chạy tiến trình bằng một người dùng không phải root. Trong pipeline thực tế, nhóm còn cần chọn image nền có nguồn tin cậy và phiên bản được quản lý, quét lỗ hổng, cấu hình health check phù hợp, đưa secret vào khi chạy và đặt giới hạn tài nguyên theo tải. Có thể bổ sung build nhiều giai đoạn nếu cần biên dịch trong pipeline hoặc muốn tách công cụ build khỏi image runtime.

Sau khi build và kiểm thử, pipeline đẩy image lên registry với phiên bản xác định. Môi trường kiểm thử và production triển khai cùng digest image, nhưng nhận endpoint, thông tin kết nối và secret riêng. Nếu phiên bản mới lỗi, nhóm có thể triển khai lại image trước đó khi schema và dữ liệu vẫn tương thích.

Lợi ích đo được trong tình huống này có thể là thời gian thiết lập môi trường ngắn hơn, ít lỗi do sai phiên bản JRE và quy trình phát hành dễ tái hiện hơn. Chi phí mới gồm thời gian duy trì Dockerfile, pipeline, registry, quét image, giám sát container và quản lý cấu hình. Nhóm nên so sánh các chỉ số trước và sau khi chuyển đổi để xác định hiệu quả thay vì giả định rằng image tự động làm hệ thống rẻ hơn.

### 7. Đánh giá tổng chi phí sở hữu

Một phép đánh giá thực tế cần nhìn vào toàn bộ vòng đời. Có thể mô hình hóa chi phí container hóa trong một giai đoạn như sau:

\[
\begin{aligned}
TCO_{container} ={}& C_{migration} + C_{build/registry} \\
&+ C_{compute/network/storage} + C_{platform/operations} \\
&+ C_{security/observability} + C_{training}
\end{aligned}
\]

Trong đó, các thành phần lần lượt bao gồm chuyển đổi ứng dụng; build và lưu trữ image; hạ tầng chạy cùng mạng và dữ liệu; vận hành runtime hoặc cluster; bảo mật và quan sát; đào tạo và thay đổi quy trình. Khi so sánh với mô hình hiện tại, cần tính cả lợi ích như giảm thời gian thiết lập, giảm lỗi do môi trường lệch nhau, tăng tốc phát hành, cải thiện khả năng khôi phục và sử dụng tài nguyên hiệu quả hơn.

Không nên chỉ so sánh số lượng VM hoặc dung lượng CPU. Một nền tảng container có thể giảm chi phí compute nhưng làm tăng chi phí nhân lực, lưu trữ image, giám sát và hỗ trợ sự cố. Ngược lại, nếu một nhóm đang tốn nhiều thời gian duy trì môi trường thủ công, giá trị từ tự động hóa và khả năng tái lập có thể lớn hơn chi phí nền tảng.

Để đánh giá có căn cứ, hãy ghi nhận đường cơ sở trước khi chuyển đổi và theo dõi một số chỉ số sau:

- Thời gian từ khi nhận mã nguồn đến khi có môi trường chạy được.
- Thời gian build, kích thước image và thời gian tải image.
- Thời gian phát hành, tỷ lệ triển khai lỗi và thời gian khôi phục.
- Mức sử dụng CPU, bộ nhớ, storage và tỷ lệ tài nguyên nhàn rỗi.
- Số sự cố do sai khác môi trường, dependency hoặc cấu hình.
- Thời gian nhóm dành cho bảo trì nền tảng, cập nhật bảo mật và xử lý sự cố.

Các chỉ số cần được xem cùng nhau. Ví dụ, giảm thời gian triển khai nhưng tăng đáng kể thời gian xử lý sự cố có thể không tạo ra kết quả tốt hơn cho toàn đội.

### 8. Cách triển khai container hóa có kiểm soát

Một lộ trình nhỏ, có số liệu giúp giảm rủi ro và cho phép kiểm chứng lợi ích:

1. **Chọn workload phù hợp để thử nghiệm.** Ưu tiên một dịch vụ có quy trình build rõ, dependency xác định và cách lưu dữ liệu đã hiểu. Ghi nhận cách triển khai, lỗi môi trường và chi phí hiện tại.
2. **Xây dựng image có thể tái lập.** Khai báo phiên bản image nền và dependency, tổ chức layer hợp lý, loại bỏ công cụ không cần trong runtime và tránh đưa secret vào image.
3. **Kiểm thử hành vi khi chạy.** Kiểm tra tín hiệu dừng, health check, quyền filesystem, kết nối mạng, giới hạn CPU/bộ nhớ và việc dữ liệu có tồn tại sau khi container được thay thế.
4. **Đưa kiểm soát vào pipeline.** Build, kiểm thử, quét image, gắn phiên bản và đẩy lên registry. Triển khai cùng artifact qua các môi trường và lưu lại thông tin để truy vết.
5. **Thiết lập vận hành.** Thu thập log và metric, cấu hình cảnh báo, quản lý secret, backup dữ liệu, cập nhật host và image nền, chuẩn bị hướng dẫn rollback.
6. **Đo kết quả trước khi mở rộng.** So sánh các chỉ số với đường cơ sở. Chỉ nhân rộng mô hình hoặc bổ sung orchestration khi lợi ích về phát hành, độ tin cậy, mở rộng hay sử dụng tài nguyên đủ bù chi phí mới.

### 9. Những nguyên tắc cần ghi nhớ

- Container cung cấp cách đóng gói và chạy ứng dụng nhất quán; chất lượng kết quả phụ thuộc vào cách build image, cấu hình runtime và quy trình vận hành.
- Image có thể được phân phối giữa nhiều môi trường tương thích, nhưng kernel, kiến trúc CPU, quyền truy cập, cấu hình và dịch vụ bên ngoài vẫn ảnh hưởng đến khả năng chạy.
- Container thường nhẹ hơn VM vì chia sẻ kernel host; VM vẫn hữu ích khi cần hệ điều hành hoặc ranh giới ảo hóa riêng.
- Dữ liệu lâu dài, secret, mạng, giới hạn tài nguyên, bảo mật và khả năng quan sát phải được thiết kế cùng vòng đời container.
- Giá trị của container hóa được xác định bằng tổng chi phí sở hữu và kết quả vận hành, không chỉ bằng số lượng image hoặc container đã tạo.

Khi hiểu cả lợi ích lẫn chi phí, nhóm có thể chọn mô hình triển khai theo đặc điểm ứng dụng, yêu cầu bảo mật, năng lực vận hành và mục tiêu phát hành. Đó là nền tảng để sử dụng image, runtime, namespaces, cgroups, mạng, lưu trữ và các công cụ điều phối một cách có chủ đích trong toàn bộ vòng đời triển khai.
