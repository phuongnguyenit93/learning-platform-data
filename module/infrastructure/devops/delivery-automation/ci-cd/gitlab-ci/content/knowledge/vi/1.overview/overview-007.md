# Phiên bản, gói tính năng và quyền truy cập cần kiểm tra trước khi áp dụng

Một pipeline GitLab CI/CD được thực thi trong một môi trường cụ thể: phiên bản GitLab, gói dịch vụ, cấu hình của instance, quyền thành viên và GitLab Runner. Vì vậy, cùng một tệp `.gitlab-ci.yml` có thể chạy ở dự án này nhưng thiếu tính năng hoặc không được phép thực hiện ở dự án khác.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trước khi áp dụng các cấu hình đó, cần xác định môi trường đang dùng, đối chiếu tính năng với gói GitLab, kiểm tra phiên bản Runner và xác nhận ai có quyền cấu hình hoặc phát hành.

## 1. Xác định môi trường và phiên bản GitLab

Trước hết, xác định dự án đang chạy trên dịch vụ nào. Ba mô hình thường gặp có cách quản trị khác nhau:

| Mô hình | Đặc điểm cần kiểm tra |
| --- | --- |
| GitLab.com | GitLab quản lý máy chủ và lịch cập nhật. Gói dịch vụ, giới hạn sử dụng và runner được cung cấp phụ thuộc namespace và cấu hình của tổ chức. Dự án cũng có thể sử dụng self-managed runner. |
| GitLab Self-Managed | Tổ chức tự vận hành instance, chọn thời điểm nâng cấp và quản lý hạ tầng. Cần kiểm tra phiên bản máy chủ, giấy phép đang kích hoạt, cấu hình của quản trị viên và năng lực runner nội bộ. |
| GitLab Dedicated | GitLab quản lý hạ tầng dành riêng cho khách hàng. Lịch triển khai phiên bản có thể khác lịch phát hành công khai, vì vậy cần xác nhận phiên bản thực tế của instance. |

Ghi lại URL instance, mô hình triển khai, namespace chứa dự án và gói dịch vụ đang áp dụng. Không suy ra gói dịch vụ từ tên dự án hoặc từ việc một nút chức năng xuất hiện trong giao diện.

GitLab dùng cách đánh số phiên bản theo dạng `major.minor.patch`. Ví dụ, trong phiên bản `18.3.2`, số `18` là major, `3` là minor và `2` là patch. Minor thường bổ sung tính năng tương thích ngược; patch thường sửa lỗi; major có thể chứa thay đổi không tương thích. Theo chính sách phát hành hiện hành, GitLab phát hành minor hàng tháng, patch hai lần mỗi tháng và major theo chu kỳ hàng năm. Lịch này có thể được điều chỉnh, nên hãy kiểm tra chính sách và release notes tại thời điểm lập kế hoạch.

Để xác định phiên bản đang chạy:

- Với GitLab Self-Managed, mở mục Help > Help hoặc truy cập đường dẫn `/help` trên chính host của instance nếu trang này được bật.
- Với GitLab.com, kiểm tra thông tin dịch vụ và release notes của GitLab vì nền tảng được cập nhật do GitLab quản lý.
- Khi cần dùng một cú pháp hoặc tính năng mới, tra release notes của phiên bản đã cài đặt và trang tài liệu của chính tính năng đó. Không lấy ví dụ từ tài liệu của phiên bản mới nhất rồi mặc định instance cũ cũng hỗ trợ.

Nếu dự án dùng Self-Managed, việc nâng cấp phải theo upgrade path được GitLab hỗ trợ. Một số lần nâng cấp yêu cầu đi qua phiên bản trung gian, sao lưu dữ liệu hoặc thực hiện các bước chuẩn bị riêng. Hãy lên lịch bảo trì và kiểm tra tương thích trước khi thay đổi máy chủ đang phục vụ pipeline.

Tham khảo: [GitLab release and maintenance policy](https://docs.gitlab.com/policy/maintenance/), [GitLab release notes](https://docs.gitlab.com/releases/), [Plan your upgrade path](https://docs.gitlab.com/update/upgrade_paths/).

## 2. Kiểm tra GitLab Runner và khả năng thực thi job

GitLab lưu cấu hình pipeline và điều phối job; GitLab Runner nhận job rồi thực thi trên máy hoặc môi trường được cấu hình. Một pipeline hợp lệ vẫn có thể nằm ở trạng thái pending nếu không có runner phù hợp.

Có hai nhóm runner chính:

- **GitLab-hosted runner** do GitLab vận hành, thường dùng với GitLab.com. Người dùng ít phải quản lý máy chạy, nhưng cần xem loại máy, hệ điều hành, quota và giới hạn được cung cấp.
- **Self-managed runner** do tổ chức cài đặt và quản lý. Nhóm vận hành chịu trách nhiệm về máy chủ, executor, tài nguyên, mạng, chứng chỉ, cập nhật và bảo mật.

Với self-managed runner, đối chiếu phiên bản runner với phiên bản GitLab. Khuyến nghị của GitLab là giữ cùng cặp `major.minor` với instance và cài các bản patch mới nhất. Runner cũ đôi khi vẫn kết nối được, nhưng tính năng mới có thể không hoạt động; runner chậm cập nhật cũng có thể thiếu bản vá bảo mật. Nếu dùng runner tự quản lý để chạy dự án trên GitLab.com, cần cập nhật runner thường xuyên vì GitLab.com được cập nhật liên tục.

Có thể kiểm tra phiên bản trên máy cài runner bằng lệnh:

`gitlab-runner --version`

Trước khi chạy pipeline, kiểm tra các thuộc tính sau trong trang quản lý runner hoặc cấu hình của runner:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Trạng thái | Runner đang online, paused hay đã bị vô hiệu hóa? |
| Phạm vi | Runner được gán cho instance, group hay project nào? Dự án hiện tại có được sử dụng không? |
| Tags | Job có khai báo tags không? Runner có đủ tất cả tag mà job yêu cầu không? |
| Loại executor | Shell, Docker, Kubernetes hay executor khác? Executor có hỗ trợ hệ điều hành và cách đóng gói mà job cần không? |
| Protected | Runner có được đánh dấu protected không? Nếu có, ref chạy pipeline có đáp ứng điều kiện bảo vệ không? |
| Khả năng nhận job | Runner có bật nhận job không gắn tag không, còn concurrency và tài nguyên để chạy job không? |

Tags trong job phải khớp với tags của runner. Nếu job yêu cầu tag `linux-docker` nhưng runner chỉ có tag `windows-shell`, GitLab không thể giao job cho runner đó. Tương tự, runner đã paused, không thuộc phạm vi dự án hoặc không được phép chạy pipeline từ ref hiện tại cũng không thể thực thi job.

Đừng chỉ kiểm tra trạng thái online. Hãy xác nhận runner có đúng executor, image, công cụ build, quyền truy cập registry, mạng đến dịch vụ phụ thuộc và dung lượng lưu trữ cần thiết. Với job triển khai, cần xem runner có nằm trong vùng hạ tầng được phép truy cập môi trường đích hay không.

Tham khảo: [GitLab Runner](https://docs.gitlab.com/runner/), [GitLab Runner versions](https://docs.gitlab.com/runner/#gitlab-runner-versions), [Registering runners](https://docs.gitlab.com/runner/register/).

## 3. Đối chiếu tính năng với gói GitLab

GitLab có các gói Free, Premium và Ultimate. Khả năng sử dụng một tính năng được xác định theo từng tính năng, mô hình triển khai và đôi khi theo add-on hoặc trạng thái thử nghiệm. Không nên kết luận rằng mọi chức năng CI/CD đều có trong mọi gói, hoặc một tính năng có trong tài liệu thì chắc chắn đã được bật trên instance của dự án.

Trên trang tài liệu của GitLab, tìm phần thông tin khả dụng của tính năng. Phần này thường cho biết:

- **Tier:** gói nào được sử dụng tính năng.
- **Offering:** tính năng có trên GitLab.com, Self-Managed hay GitLab Dedicated.
- **Add-on:** có cần mua hoặc cấp thêm add-on hay không.
- **Status:** tính năng đang ổn định, thử nghiệm hay ở trạng thái khác.
- **History:** phiên bản giới thiệu hoặc thay đổi cách cung cấp tính năng.

Một số ví dụ liên quan trực tiếp đến pipeline:

| Nhu cầu | Gói được tài liệu hiện hành ghi nhận | Điều cần kiểm tra |
| --- | --- | --- |
| Pipeline thông thường và merge request pipeline | Free, Premium, Ultimate | Cấu hình `rules` hoặc `workflow: rules`, quyền chạy pipeline và runner phù hợp. |
| Merged results pipelines | Premium, Ultimate | Người có vai trò Maintainer hoặc Owner phải bật chức năng trong cài đặt merge request; YAML cũng cần được cấu hình cho merge request pipeline. |
| Protected environments | Premium, Ultimate | Kiểm tra quyền cấu hình môi trường và danh sách người hoặc vai trò được phép deploy. |
| Environment scope cho biến CI/CD cấp group | Premium, Ultimate | Kiểm tra gói của group và quyền quản lý biến ở cấp group. |

Bảng trên là ví dụ để minh họa cách đọc thông tin khả dụng, không phải danh sách đầy đủ mọi tính năng. GitLab có thể thay đổi tier hoặc điều kiện của từng chức năng. Trước khi đưa tính năng vào thiết kế, hãy mở trang tài liệu chính thức tương ứng và kiểm tra lại Tier, Offering, Add-on, Status cùng lịch sử phiên bản.

Cũng cần phân biệt **có quyền sử dụng tính năng** với **tính năng đã được cấu hình để hoạt động**. Một tính năng có trong gói vẫn có thể không dùng được nếu quản trị viên tắt CI/CD ở instance hoặc project, runner chưa được cấp, giới hạn sử dụng đã chạm ngưỡng, hoặc cài đặt group/project chưa đáp ứng yêu cầu.

Tham khảo: [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/), [Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/), [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/), [CI/CD variables](https://docs.gitlab.com/ci/variables/).

## 4. Xác nhận quyền của thành viên

GitLab phân quyền theo vai trò thành viên ở group và project. Vai trò quyết định người dùng có thể đọc mã nguồn, đẩy commit, chạy pipeline, thay đổi cấu hình, quản lý runner hay phát hành lên môi trường được bảo vệ.

Các vai trò thường gặp:

| Vai trò | Khả năng liên quan đến CI/CD |
| --- | --- |
| Guest | Chủ yếu xem và trao đổi về nội dung được phép truy cập. Không có quyền push mã nguồn. Khả năng xem pipeline còn phụ thuộc phạm vi hiển thị của project. |
| Reporter | Có thể đọc mã nguồn và xem báo cáo theo quyền được cấp, nhưng không push mã nguồn hoặc quản lý protected branch. |
| Developer | Có thể push lên nhánh không được bảo vệ, tạo merge request và chạy pipeline. Thông thường không có quyền thay đổi các thiết lập quản trị của project. |
| Maintainer | Quản lý nhiều thiết lập vận hành project, nhánh và merge request; có thể thực hiện một số thao tác CI/CD cần vai trò Maintainer, chẳng hạn bật merged results pipelines hoặc cấu hình protected environment. |
| Owner | Có quyền quản trị cao nhất ở phạm vi project hoặc group. Một số quyền CI/CD nhạy cảm như quản lý project variables, project runners và CI/CD settings được bảng quyền hiện hành dành cho Owner. |

Ngoài các vai trò trên, GitLab có thể cung cấp Minimal Access, Planner, Security Manager và custom role. Planner và Security Manager là vai trò chuyên biệt, không kế thừa toàn bộ quyền theo thứ tự Guest, Reporter, Developer, Maintainer. Vì vậy, không nên suy ra quyền của một vai trò chỉ từ tên hoặc vị trí của nó trong danh sách.

Quyền hiệu lực cũng có thể được kế thừa từ group cha. Ví dụ, thành viên có Maintainer ở group cha và Developer ở project con sẽ giữ quyền cao hơn được kế thừa từ group. Khi cần biết một người có thể thực hiện một hành động cụ thể hay không, hãy kiểm tra trang Members ở cả group và project, sau đó đối chiếu bảng quyền của chính hành động đó.

Một số khác biệt cần đặc biệt lưu ý:

- **Chạy pipeline và quản trị pipeline là hai quyền khác nhau.** Developer có thể chạy pipeline nhưng không mặc nhiên có quyền thay đổi mọi cài đặt CI/CD.
- **Sửa `.gitlab-ci.yml` không đồng nghĩa có quyền sửa biến bí mật hoặc runner.** Một người có thể tạo job trong repository nhưng không được quản lý variables, runner hoặc protected environments.
- **Quyền quản lý phụ thuộc đúng phạm vi.** Quyền ở project không tự động cho phép quản lý runner hoặc biến ở group; quyền group có thể được kế thừa xuống project.
- **Một số thao tác có yêu cầu riêng.** Ví dụ, bật merged results pipelines yêu cầu Maintainer hoặc Owner; bảo vệ hoặc bỏ bảo vệ environment yêu cầu ít nhất Maintainer; bảng quyền CI/CD hiện hành liệt kê quyền quản lý project runners, project CI/CD variables và CI/CD settings ở Owner.

Khi thiết kế quy trình, xác định riêng người viết cấu hình, người quản lý runner và secrets, người duyệt merge request, người được phép deploy và người quản trị instance. Không cấp Owner cho tất cả thành viên chỉ để một pipeline có thể chạy; hãy cấp đúng vai trò hoặc nhờ người có quyền thực hiện phần cấu hình cần thiết.

Tham khảo: [GitLab roles and permissions](https://docs.gitlab.com/user/permissions/).

## 5. Kiểm tra secrets, nhánh và môi trường triển khai

Pipeline thường cần token, mật khẩu, khóa truy cập registry hoặc thông tin kết nối đến môi trường. Những dữ liệu này phải được quản lý bằng CI/CD variables hoặc cơ chế secrets phù hợp, không ghi trực tiếp vào repository, image hay log.

Trước khi dùng biến trong job, xác nhận:

- Biến được tạo ở đúng phạm vi project, group hoặc instance.
- Người tạo và cập nhật biến có quyền tương ứng.
- Giá trị nhạy cảm được cấu hình các tùy chọn bảo vệ phù hợp, như Masked, Hidden hoặc Protected nếu phiên bản và loại biến hỗ trợ.
- Biến có environment scope phù hợp với môi trường của job.
- Job chỉ nhận biến khi pipeline chạy từ ref và nguồn pipeline được phép. Đặc biệt, kiểm tra điều kiện của protected variables đối với nhánh, tag và merge request.
- Log của script không in biến hoặc nội dung bí mật ra đầu ra.

Với môi trường production, cân nhắc dùng protected environment để giới hạn ai được deploy. Danh sách Allowed to deploy xác định người hoặc vai trò có thể triển khai; việc có quyền chạy pipeline không tự động đồng nghĩa có quyền phát hành lên production. Cần kiểm tra cả protected branch, protected tag, quyền deploy và runner được phép chạy job triển khai.

Runner cũng là một ranh giới bảo mật. Job có thể chạy mã do merge request hoặc nhánh không đáng tin cậy cung cấp. Không dùng runner có quyền truy cập production, Docker socket, secret hoặc hạ tầng nhạy cảm để chạy mã chưa được tin cậy. Tách runner theo mức độ tin cậy và chỉ cung cấp biến cần thiết cho từng job.

Tham khảo: [CI/CD variables](https://docs.gitlab.com/ci/variables/), [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/), [GitLab Runner security](https://docs.gitlab.com/runner/security/).

## 6. Quy trình preflight trước khi áp dụng

Có thể dùng checklist sau trong buổi chuẩn bị dự án hoặc trước khi thay đổi pipeline hiện có:

- [ ] Ghi nhận URL, mô hình triển khai và namespace/group chứa project.
- [ ] Xác nhận gói Free, Premium hoặc Ultimate và subscription/license đang có hiệu lực.
- [ ] Ghi nhận phiên bản GitLab dạng major.minor.patch; tra release notes nếu dùng cú pháp hoặc tính năng mới.
- [ ] Với Self-Managed, xác nhận upgrade path, cấu hình CI/CD của instance và người có quyền quản trị.
- [ ] Đối chiếu từng tính năng cần dùng với Tier, Offering, Add-on, Status và lịch sử phiên bản trong tài liệu GitLab.
- [ ] Xác nhận phiên bản Runner; ưu tiên cùng major.minor với GitLab và cài patch mới nhất.
- [ ] Kiểm tra runner online, phạm vi, tags, executor, protected status, concurrency và tài nguyên.
- [ ] Xác nhận người viết YAML có quyền push hoặc tạo merge request và chạy pipeline.
- [ ] Xác nhận người cấu hình variables, runners, protected branches và environments có đúng quyền.
- [ ] Xác nhận secrets không nằm trong mã nguồn hoặc log; biến chỉ được cấp cho pipeline và môi trường phù hợp.
- [ ] Chạy thử trên nhánh và môi trường không production, kiểm tra pipeline, artifact, cache và log trước khi bật phát hành thật.

Nếu một mục chưa được xác nhận, ghi rõ người hoặc nhóm chịu trách nhiệm xử lý và tác động của nó. Ví dụ: thiếu quyền Owner để cấu hình project variables là một phụ thuộc quản trị; thiếu runner có tag phù hợp là một phụ thuộc hạ tầng; thiếu tier cho protected environments là một giới hạn gói dịch vụ. Làm rõ các phụ thuộc này trước khi đưa chúng thành điều kiện bắt buộc trong pipeline.

## 7. Ví dụ: nhóm muốn kiểm thử merge request và bảo vệ production

Một nhóm đang dùng GitLab.com Free muốn mỗi merge request đều chạy kiểm thử, kiểm tra kết quả tích hợp với nhánh đích và chỉ cho người được phép phát hành lên production.

| Yêu cầu | Kết quả preflight |
| --- | --- |
| Chạy merge request pipeline | Tài liệu hiện hành hỗ trợ trên Free, Premium và Ultimate. Cấu hình job hoặc workflow rule để khớp nguồn `merge_request_event`; người chạy cần Developer, Maintainer hoặc Owner ở source project. |
| Chạy merged results pipeline | Cần Premium hoặc Ultimate. Maintainer hoặc Owner phải bật chức năng trong cài đặt merge request và pipeline phải được cấu hình phù hợp. |
| Bảo vệ production bằng protected environment | Cần Premium hoặc Ultimate. Maintainer trở lên có thể bảo vệ environment; danh sách Allowed to deploy giới hạn người được phép triển khai. |
| Dùng environment scope cho biến CI/CD cấp group | Cần Premium hoặc Ultimate. Cần người có quyền quản lý biến ở group để cấu hình. |

Kết quả kiểm tra cho thấy nhóm có thể bắt đầu với merge request pipeline trên gói hiện tại, nhưng hai kiểm soát nâng cao là merged results pipeline và protected environment cần được đối chiếu với gói Premium hoặc Ultimate. Nhóm cũng phải xác định người có quyền bật các chức năng và quản lý biến cấp group trước khi đưa chúng vào quy trình phát hành.

Ví dụ này cho thấy một yêu cầu CI/CD cần được phân rã thành ba câu hỏi: tính năng có thuộc gói đang dùng không, phiên bản và cấu hình hiện tại có hỗ trợ không, và người thực hiện có đủ quyền không. Chỉ khi cả ba câu trả lời đều rõ ràng, nhóm mới có thể dự đoán pipeline sẽ hoạt động đúng trong môi trường đích.

## 8. Tài liệu tham khảo

- [GitLab release and maintenance policy](https://docs.gitlab.com/policy/maintenance/) — cách đánh số phiên bản, lịch phát hành và bảo trì.
- [GitLab Runner](https://docs.gitlab.com/runner/) — vai trò, loại runner và tương thích phiên bản.
- [GitLab roles and permissions](https://docs.gitlab.com/user/permissions/) — vai trò và quyền ở group/project, bao gồm các quyền CI/CD.
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — điều kiện và quyền chạy merge request pipeline.
- [Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/) — tier và quyền bật merged results pipelines.
- [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/) — tier, quyền cấu hình và giới hạn deploy.
- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — phạm vi, environment scope và cách quản lý biến.
- [CI/CD settings for GitLab Self-Managed](https://docs.gitlab.com/administration/settings/continuous_integration/) — cấu hình CI/CD ở cấp instance.
- [Product availability details](https://docs.gitlab.com/development/documentation/styleguide/availability_details/) — cách đọc thông tin tier, offering, add-on và trạng thái tính năng trong tài liệu GitLab.

