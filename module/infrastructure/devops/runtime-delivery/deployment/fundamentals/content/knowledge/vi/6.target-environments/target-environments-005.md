# Định danh rõ môi trường trước khi thực thi thay đổi

Một lệnh triển khai có thể chạy thành công về mặt kỹ thuật nhưng vẫn gây sự cố nghiêm trọng nếu nó tác động nhầm môi trường. Ví dụ, một pipeline được thiết kế để cập nhật staging nhưng lại trỏ đến tài khoản cloud production; một lệnh migration chạy đúng cú pháp nhưng kết nối nhầm cơ sở dữ liệu đang phục vụ người dùng. Vì vậy, trước khi thực thi bất kỳ thay đổi nào, hệ thống phải xác định rõ môi trường đích và chứng minh rằng danh tính môi trường đó khớp với ý định phát hành.

Trong vòng đời triển khai của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, môi trường đích là tập hợp tài nguyên và dịch vụ nơi artifact được chạy. Môi trường có thể bao gồm tài khoản hoặc project cloud, vùng địa lý, cụm máy chủ, namespace, mạng, cơ sở dữ liệu, dịch vụ phụ trợ và chính sách truy cập. Tên gọi như development, staging hay production chỉ là nhãn dễ đọc; để tránh nhầm lẫn, pipeline còn cần xác minh định danh kỹ thuật của tài nguyên thực tế.

## 1. Môi trường đích gồm những gì?

Một môi trường không chỉ là một máy chủ hay một cụm container. Nó là một phạm vi vận hành có tài nguyên, dữ liệu, danh tính và chính sách riêng. Tùy kiến trúc, môi trường có thể được xác định qua nhiều lớp:

| Lớp định danh | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| Stage hoặc tier | development, test, staging, production | Đây là giai đoạn nào trong vòng đời phát hành? |
| Cloud tenant | AWS account, Azure subscription, Google Cloud project | Tài nguyên thuộc tài khoản hoặc project nào? |
| Region và zone | ap-southeast-1, southeastasia, asia-southeast1 | Tài nguyên nằm ở khu vực nào? |
| Cluster hoặc platform | Kubernetes cluster, VM fleet, App Service | Pipeline đang điều khiển nền tảng nào? |
| Namespace hoặc workload scope | Kubernetes namespace, resource group, service | Thành phần nào sẽ nhận thay đổi? |
| Data scope | database, schema, bucket, queue | Thay đổi có tác động đến dữ liệu nào? |

Không phải hệ thống nào cũng dùng tất cả các lớp trên. Một ứng dụng nhỏ có thể chạy trên một máy chủ; một hệ thống lớn có thể có nhiều tài khoản, region, cluster và nhóm dữ liệu. Điều quan trọng là xác định đủ các lớp có thể làm thay đổi phạm vi ảnh hưởng.

Ví dụ, tên môi trường **production** chưa đủ để nhận diện đích. Một tổ chức có thể có production ở nhiều khu vực hoặc nhiều tài khoản phục vụ các nhóm khách hàng khác nhau. Một deployment cần biết chính xác tài khoản, region, cluster và workload sẽ được cập nhật.

## 2. Phân biệt các môi trường theo mục đích sử dụng

Các môi trường thường được chia theo mục đích và mức độ kiểm soát:

- **Development:** nơi lập trình viên thử nghiệm thay đổi, kiểm tra nhanh và tích hợp các thành phần đang phát triển. Dữ liệu thường là dữ liệu giả lập hoặc dữ liệu thử nghiệm.
- **Test/QA:** nơi thực hiện kiểm thử chức năng, tích hợp, hồi quy và các kiểm tra chất lượng theo kịch bản đã định.
- **Staging/Pre-production:** môi trường mô phỏng production để kiểm tra artifact, cấu hình, migration, hiệu năng hoặc quy trình rollout trước khi phát hành thật.
- **Production:** môi trường phục vụ người dùng hoặc xử lý nghiệp vụ thực tế. Thay đổi ở đây có thể ảnh hưởng trực tiếp đến tính sẵn sàng, dữ liệu và doanh thu.

Tên và số lượng môi trường phụ thuộc vào tổ chức. Có thể có môi trường sandbox, performance, disaster recovery hoặc preview riêng cho từng nhánh. Không nên giả định rằng mọi hệ thống đều có đúng bốn môi trường hoặc dùng cùng một cách đặt tên.

Mỗi môi trường cần có mục đích, chủ sở hữu, loại dữ liệu được phép sử dụng và chính sách thay đổi. Ví dụ, staging có thể dùng dữ liệu đã ẩn danh để kiểm thử luồng nghiệp vụ; production phải tuân theo kiểm soát truy cập và quy trình phát hành nghiêm ngặt hơn. Nếu staging dùng dữ liệu thật mà không có kiểm soát phù hợp, việc tách môi trường về mặt tên gọi không bảo vệ được dữ liệu.

## 3. Tên môi trường không phải là bằng chứng định danh

Một biến có tên **ENVIRONMENT=production** chỉ là một chuỗi do pipeline hoặc người gọi cung cấp. Nếu biến này bị đặt sai, bị ghi đè hoặc đi cùng credential trỏ đến tài khoản khác, hệ thống vẫn có thể tác động nhầm đích.

Để xác định môi trường đáng tin cậy, cần kết hợp nhãn logic với thông tin do nền tảng cấp hoặc truy vấn trực tiếp:

1. Nhãn môi trường theo cấu hình phát hành, ví dụ staging hoặc production.
2. Tài khoản, subscription hoặc project ID được nền tảng xác thực.
3. Region, cluster, namespace hoặc resource group đã được cấu hình.
4. Danh tính workload hoặc deploy identity đang thực thi.
5. Tài nguyên cụ thể được chọn, như deployment, database hoặc service.

Pipeline nên kiểm tra các giá trị này trước khi thay đổi. Nếu nhãn ghi production nhưng account ID không nằm trong danh sách production đã được phê duyệt, bước triển khai phải dừng. Tương tự, nếu deployment dự kiến chạy ở cluster A nhưng context hiện tại đang trỏ đến cluster B, không được tiếp tục chỉ vì tên namespace giống nhau.

Định danh nên dựa vào ID ổn định của nền tảng khi có thể. Tên hiển thị có thể trùng hoặc được đổi; ID tài khoản, project, cluster hoặc resource giúp phân biệt chính xác hơn. Danh sách ID hợp lệ cần được quản lý tập trung và cập nhật qua quy trình có review.

## 4. Tạo hợp đồng định danh môi trường cho pipeline

Một pipeline nên nhận một đối tượng target rõ ràng thay vì tập hợp tham số rời rạc không có kiểm tra chéo. Hợp đồng định danh có thể gồm:

~~~yaml
target:
  environment: staging
  cloud_account_id: "123456789012"
  region: ap-southeast-1
  cluster: app-staging
  namespace: checkout
  service: order-api
~~~

Các giá trị trên chỉ minh họa cấu trúc. Trong hệ thống thật, ID tài khoản, tên cluster và các định danh khác phải lấy từ cấu hình môi trường đã được phê duyệt. Pipeline cần so sánh đối tượng target với danh mục đích hợp lệ trước khi cấp quyền hoặc thực hiện thay đổi.

Hợp đồng định danh nên có các thuộc tính:

- **Rõ ràng:** nêu môi trường, tài khoản hoặc project, khu vực và tài nguyên đích có liên quan.
- **Có nguồn tin cậy:** được lấy từ cấu hình được quản lý hoặc hệ thống điều phối phát hành, không tự suy ra từ tên branch.
- **Có kiểm tra chéo:** nhãn logic phải khớp với ID nền tảng và danh tính đang thực thi.
- **Có phiên bản và lịch sử:** thay đổi ánh xạ môi trường phải được review và truy vết.
- **Có phạm vi tối thiểu:** chỉ chứa tài nguyên cần triển khai, tránh wildcard quá rộng.

Nếu pipeline phục vụ nhiều service, target cần chỉ rõ service hoặc nhóm tài nguyên được phép cập nhật. Điều này giúp ngăn một tác vụ triển khai nhỏ vô tình áp dụng lên toàn bộ namespace hoặc toàn bộ cluster.

## 5. Tách quyền truy cập theo môi trường

Mỗi môi trường nên có danh tính triển khai riêng hoặc một cơ chế liên kết danh tính có thể giới hạn quyền theo target. Pipeline staging không nên có quyền sửa tài nguyên production chỉ vì cùng một hệ thống CI/CD thực hiện cả hai quy trình.

Ví dụ về phân tách quyền:

| Danh tính | Phạm vi quyền điển hình |
|---|---|
| CI build identity | Lấy mã nguồn, đọc dependency và tạo artifact |
| Staging deploy identity | Triển khai vào tài khoản hoặc cluster staging |
| Production deploy identity | Triển khai vào tài nguyên production theo policy |
| Runtime identity | Truy cập dịch vụ phụ trợ mà ứng dụng cần khi chạy |
| Read-only observer | Đọc trạng thái, log và metrics theo phạm vi được cấp |

Không nên dùng một tài khoản quản trị chung cho build, staging, production và runtime. Nếu pipeline bị xâm nhập, quyền chung có thể cho phép kẻ tấn công thay đổi mọi môi trường. Phân quyền theo môi trường giúp giới hạn phạm vi tác động.

Credential của pipeline nên ngắn hạn khi nền tảng hỗ trợ. CI runner có thể dùng federation hoặc workload identity để nhận token tạm thời với scope cụ thể. Trust policy cần giới hạn repository, branch, workflow và môi trường được phép nhận credential. Một token có thời hạn ngắn nhưng quyền quản trị toàn bộ cloud vẫn tạo rủi ro lớn.

Quyền production có thể yêu cầu phê duyệt hoặc điều kiện bổ sung. Tuy nhiên, approval chỉ là một phần của kiểm soát. Pipeline vẫn cần xác minh account, region và resource đích ngay trước khi thực thi, vì target có thể thay đổi giữa thời điểm phê duyệt và thời điểm chạy.

## 6. Giữ môi trường nhất quán nhưng vẫn tôn trọng khác biệt

Staging nên mô phỏng các đặc điểm quan trọng của production để kết quả kiểm thử có ý nghĩa. Những khác biệt về phiên bản runtime, cấu trúc mạng, cấu hình timeout, giới hạn tài nguyên hoặc cách truy cập database có thể khiến lỗi chỉ xuất hiện sau khi phát hành.

Không phải staging phải có quy mô hoặc dữ liệu giống hệt production. Việc sao chép toàn bộ production có thể tốn kém và tạo rủi ro dữ liệu. Thay vào đó, nhóm nên xác định các đặc tính ảnh hưởng đến hành vi ứng dụng và mô phỏng chúng có chủ đích:

- Cùng phiên bản runtime, hệ điều hành hoặc nền tảng container nếu chúng ảnh hưởng đến ứng dụng.
- Cùng kiểu định tuyến, TLS, DNS và chính sách mạng quan trọng.
- Cùng schema database và phiên bản dịch vụ phụ trợ.
- Cấu hình giới hạn tài nguyên, timeout và connection pool có tính đại diện.
- Quy trình xác thực và phân quyền tương tự, nhưng dùng danh tính và secret riêng của staging.
- Dữ liệu kiểm thử đủ bao phủ các trường hợp biên, đã được tạo hoặc ẩn danh phù hợp.

Các khác biệt không thể tránh được cần được ghi lại. Ví dụ staging chỉ có một instance trong khi production có nhiều vùng; kiểm thử ở staging có thể không phát hiện vấn đề đồng bộ giữa vùng. Nhóm cần bổ sung kiểm thử hoặc diễn tập phù hợp để bù cho giới hạn đó.

## 7. Kiểm soát cấu hình riêng cho từng môi trường

Cùng một artifact có thể được triển khai qua nhiều môi trường nếu cấu hình được cung cấp riêng khi chạy. Cách làm này giữ cho nội dung artifact nhất quán, đồng thời cho phép endpoint, giới hạn tài nguyên, feature flag và chính sách quan sát thay đổi theo môi trường.

Ví dụ một cấu hình chung có thể tham chiếu đến bộ giá trị theo môi trường:

~~~yaml
application:
  name: order-api
  port: 8080

environment:
  name: staging
  database_config_ref: staging/order-api/database
  telemetry_config_ref: staging/order-api/telemetry
~~~

Khi chuyển sang production, pipeline cung cấp bộ tham chiếu production đã được phê duyệt. Không nên chỉ đổi nhãn môi trường mà vẫn giữ endpoint hoặc secret của staging. Cần kiểm tra các tham chiếu có cùng scope với target.

Một bước preflight có thể xác minh:

1. Các trường cấu hình bắt buộc đều có giá trị.
2. Host, endpoint và resource ID thuộc đúng môi trường.
3. Secret reference nằm trong namespace hoặc project được phép.
4. Cấu hình không chứa giá trị thử nghiệm hoặc endpoint giả lập ở production.
5. Các giới hạn tài nguyên và chính sách mạng phù hợp với môi trường đích.

Preflight không nên in giá trị bí mật ra log. Có thể ghi tên tham chiếu, trạng thái tìm thấy và kết quả xác thực quyền mà không tiết lộ nội dung secret.

## 8. Infrastructure as Code và trạng thái môi trường

Infrastructure as Code (IaC) mô tả hạ tầng bằng tệp có thể quản lý phiên bản và áp dụng qua công cụ tự động. Thay vì tạo tài nguyên thủ công trên giao diện, nhóm mô tả mạng, cluster, database, quyền và dịch vụ trong cấu hình khai báo.

IaC mang lại một số lợi ích:

- Thay đổi hạ tầng có thể review và truy vết như mã nguồn.
- Có thể tạo môi trường mới theo cùng quy ước.
- Pipeline có thể kiểm tra thay đổi dự kiến trước khi áp dụng.
- Cấu hình chuẩn giúp giảm sai lệch giữa các môi trường.
- Có thể tái tạo tài nguyên sau sự cố theo quy trình đã kiểm thử.

Một chu trình IaC thường có các bước:

1. Review thay đổi mã hạ tầng.
2. Khởi tạo hoặc chọn đúng backend state và workspace.
3. Tạo plan để xem tài nguyên sẽ được thêm, sửa hoặc xóa.
4. Kiểm tra policy, phạm vi tác động và target environment.
5. Phê duyệt khi cần.
6. Apply đúng plan đã được review.
7. Đọc lại trạng thái và kiểm tra tài nguyên thực tế.

State của công cụ IaC có thể chứa định danh tài nguyên và đôi khi cả dữ liệu nhạy cảm. Backend state cần được bảo vệ bằng phân quyền, mã hóa, locking và backup phù hợp. Không nên dùng chung state hoặc workspace thiếu kiểm soát giữa các môi trường nếu điều đó có thể làm thay đổi nhầm tài nguyên.

Một lệnh plan chỉ cho biết thay đổi dự kiến theo state và cấu hình mà công cụ nhìn thấy. Nếu state lỗi thời, quyền truy cập thiếu hoặc tài nguyên ngoài IaC đã bị sửa, kết quả có thể không phản ánh đầy đủ thực tế. Cần kiểm tra drift và làm mới trạng thái theo quy trình trước khi apply.

## 9. Phát hiện và xử lý configuration drift

Configuration drift là sự khác biệt giữa trạng thái môi trường được mong đợi trong cấu hình quản lý và trạng thái thực tế đang chạy. Drift có thể xuất hiện do thao tác thủ công, một pipeline khác, thay đổi ngoài IaC, hoặc một lần triển khai trước đó không hoàn tất.

Ví dụ, manifest production quy định số replica là bốn nhưng người vận hành thay thủ công thành hai để xử lý thiếu tài nguyên. Nếu thay đổi này không được ghi lại, lần apply IaC tiếp theo có thể đưa replica trở lại bốn. Ngược lại, một thay đổi thủ công về quyền truy cập có thể tồn tại lâu mà nhóm không nhận ra.

Để quản lý drift:

- So sánh trạng thái mong đợi với trạng thái thực tế theo lịch hoặc trước mỗi thay đổi quan trọng.
- Ghi lại nguồn, thời điểm và người thực hiện thay đổi.
- Xác định thay đổi nào là chủ đích và cần đưa ngược vào cấu hình chuẩn.
- Đánh giá tác động trước khi tự động sửa drift.
- Chỉ reconcile khi đã hiểu nguyên nhân và có quyền phù hợp.

Không phải mọi drift đều nên tự động ghi đè. Một thay đổi thủ công có thể là biện pháp giảm thiểu sự cố đang diễn ra. Pipeline cần phát hiện và đưa ra quyết định có kiểm soát, thay vì lập tức xóa thay đổi đó.

## 10. Preflight và các chốt an toàn trước khi thay đổi

Trước khi deploy, migration hoặc apply IaC, pipeline nên chạy preflight để xác nhận đúng đích và trạng thái đủ điều kiện. Một bộ kiểm tra có thể gồm:

1. **Identity check:** danh tính hiện tại có phải deploy identity được phép cho môi trường này không?
2. **Target check:** account/project ID, region, cluster, namespace và resource ID có khớp hợp đồng target không?
3. **Environment check:** nhãn môi trường và đặc tính tài nguyên có đúng staging hoặc production dự kiến không?
4. **Artifact check:** digest có khớp release manifest đã được phê duyệt không?
5. **Configuration check:** endpoint, secret reference và giới hạn tài nguyên có đúng môi trường không?
6. **Change scope check:** plan có chỉ tác động đến các tài nguyên được giao không?
7. **Readiness check:** môi trường có đủ năng lực, trạng thái khỏe và điều kiện phụ thuộc để nhận thay đổi không?
8. **Approval check:** các điều kiện phê duyệt hoặc cửa sổ triển khai có còn hiệu lực không?

Nếu bất kỳ kiểm tra định danh quan trọng nào thất bại, pipeline phải dừng trước khi thực hiện thay đổi. Không nên tự động đổi sang môi trường khác hoặc thử lại bằng credential khác để vượt qua lỗi. Cần ghi log an toàn về giá trị định danh và lý do từ chối, tránh in secret hoặc thông tin nhạy cảm không cần thiết.

Đối với thao tác có thể xóa dữ liệu hoặc thay đổi diện rộng, cần thêm giới hạn phạm vi, bản sao lưu hoặc phương án phục hồi đã được kiểm tra. Một approval không thay thế việc xem plan và xác nhận target cụ thể.

## 11. Triển khai nhiều môi trường theo thứ tự

Một chuỗi phát hành thường chuyển artifact qua các môi trường có mức kiểm soát tăng dần:

~~~text
Source commit
     |
     v
Build and publish artifact
     |
     v
Development / Test
     |
     v
Staging / Pre-production
     |
     v
Production
     |
     v
Post-release verification
~~~

Artifact được build và nhận digest một lần, sau đó cùng digest được đưa qua các môi trường. Cấu hình và secret được cấp riêng cho từng target. Kết quả kiểm thử ở mỗi môi trường được lưu cùng release manifest để người vận hành biết artifact đã vượt qua những cổng nào.

Một pipeline có thể áp dụng điều kiện khác nhau:

| Môi trường | Điều kiện triển khai điển hình |
|---|---|
| Development | Kiểm tra nhanh, tự động sau khi tích hợp mã |
| Test/QA | Unit, integration, regression và kiểm tra hợp đồng |
| Staging | Smoke test, migration rehearsal, kiểm tra cấu hình và quan sát |
| Production | Phê duyệt theo chính sách, rollout có kiểm soát, health gate và xác minh nghiệp vụ |

Không phải mọi thay đổi đều cần đi qua cùng một lịch trình. Bản vá khẩn cấp có thể dùng luồng rút gọn, nhưng vẫn cần giữ những kiểm tra định danh, xác thực artifact và giới hạn quyền quan trọng. Tốc độ phát hành không nên làm mất khả năng biết chính xác hệ thống nào sẽ bị thay đổi.

## 12. Ví dụ: tránh chạy migration nhầm database production

Một nhóm chuẩn bị triển khai phiên bản mới của order API. Pipeline có bước migration để thêm một cột vào schema. Trong lần chạy staging, cấu hình context được giữ lại khi job tiếp theo bắt đầu. Nếu pipeline chỉ dựa vào biến **ENVIRONMENT=staging** nhưng credential đang trỏ đến database production, migration có thể chạy nhầm.

Một quy trình an toàn cần xác minh nhiều lớp:

1. Job nhận target staging từ release configuration được review.
2. Deploy identity được cấp quyền chỉ trên database staging.
3. Pipeline kiểm tra account/project, hostname và database ID thực tế.
4. Migration tool hiển thị target đã xác minh trong bản ghi chạy nhưng không in credential.
5. Preflight so sánh target thực tế với danh sách staging được phép.
6. Chỉ khi tất cả giá trị khớp, migration mới được thực thi.
7. Sau migration, pipeline đọc lại schema version và xác nhận database đúng là staging.

Khi chuẩn bị production, pipeline chạy một job riêng với production deploy identity và target production đã được phê duyệt. Các bước kiểm tra được thực hiện lại ngay trong job đó. Không dựa vào kết quả preflight của staging để suy ra production đã đúng.

Nếu account ID hoặc database ID không khớp, job phải dừng và báo rõ định danh nào không đạt. Credential staging không có quyền trên production sẽ tạo thêm một lớp bảo vệ nếu cấu hình target bị nhầm.

## 13. Checklist xác định môi trường đích

Trước khi thực thi thay đổi, nhóm có thể rà soát:

- [ ] Mục đích và chủ sở hữu của môi trường đã được xác định.
- [ ] Nhãn môi trường khớp account, subscription hoặc project ID thực tế.
- [ ] Region, cluster, namespace và resource scope đã được chỉ rõ.
- [ ] Danh tính triển khai được cấp riêng và chỉ có quyền trên môi trường cần thao tác.
- [ ] Artifact digest khớp release manifest được phê duyệt.
- [ ] Cấu hình, endpoint và secret reference thuộc đúng môi trường.
- [ ] Hạ tầng và dữ liệu có trạng thái phù hợp; drift đã được xem xét.
- [ ] Preflight xác minh target ngay trước khi deploy, migration hoặc apply IaC.
- [ ] Plan và phạm vi thay đổi đã được review; approval còn hiệu lực nếu được yêu cầu.
- [ ] Có readback sau thay đổi để xác nhận tài nguyên thực tế ở đúng môi trường.

Định danh môi trường là một phần của tính an toàn trong triển khai. Nhãn development, staging hay production giúp con người hiểu mục đích; account ID, region, cluster, resource và workload identity xác định nơi hành động thực sự diễn ra. Khi pipeline kiểm tra chéo các thông tin này, tách quyền theo môi trường và đọc lại trạng thái sau thay đổi, nhóm có thể giảm nguy cơ triển khai nhầm đích và kiểm soát tốt hơn tác động của mỗi lần phát hành.
