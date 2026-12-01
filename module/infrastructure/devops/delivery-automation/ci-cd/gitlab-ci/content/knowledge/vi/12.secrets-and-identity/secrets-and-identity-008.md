# Luân chuyển, thu hồi và phản ứng khi bí mật bị lộ

## Mục tiêu

Sau bài này, bạn có thể lập kế hoạch luân chuyển credential theo lịch, thu hồi credential khi không còn cần thiết và xử lý khi phát hiện bí mật bị lộ trong quy trình CI/CD. Bạn sẽ biết cách xác định phạm vi ảnh hưởng, vô hiệu hóa thông tin cũ, cấp và kiểm tra thông tin mới, xử lý dấu vết trong GitLab và giảm khả năng sự cố lặp lại.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Pipeline có thể sử dụng token registry, khóa SSH, mật khẩu database, cloud access key và thông tin xác thực của dịch vụ triển khai. Quản lý các bí mật này là một phần của vận hành pipeline an toàn: cần biết ai sở hữu credential, job nào được dùng và cách xử lý khi credential thay đổi hoặc bị xâm phạm.

## Vòng đời của một bí mật

Mỗi secret cần có chủ sở hữu, mục đích sử dụng, phạm vi quyền, nơi lưu trữ và cách thu hồi. Không nên để credential tồn tại vô thời hạn chỉ vì pipeline vẫn đang chạy.

Vòng đời cơ bản gồm:

1. **Cấp phát:** tạo credential trong hệ thống đích với quyền tối thiểu và thời hạn phù hợp.
2. **Lưu trữ:** đưa secret vào GitLab CI/CD variables hoặc secret manager được tổ chức phê duyệt; không ghi trực tiếp vào repository.
3. **Sử dụng:** chỉ cung cấp secret cho job và môi trường cần nó.
4. **Theo dõi:** ghi nhận owner, ngày cấp, mục đích, lần dùng gần nhất và thời điểm cần luân chuyển.
5. **Luân chuyển:** cấp credential mới, chuyển consumer sang dùng credential mới, kiểm tra hoạt động rồi thu hồi credential cũ.
6. **Thu hồi:** vô hiệu hóa credential khi hết hạn, không còn cần hoặc có dấu hiệu bị lộ.

Credential có thể là personal access token, project/group access token, deploy token, cloud access key, database password, SSH key hoặc token do hệ thống bên ngoài cấp. Mỗi loại có giao diện và quy trình thu hồi riêng; cần thực hiện tại hệ thống phát hành credential, sau đó đồng bộ thay đổi vào nơi CI/CD sử dụng.

## Luân chuyển credential theo kế hoạch

Luân chuyển định kỳ làm giảm thời gian một credential có thể bị lạm dụng nếu bị đánh cắp. Lịch luân chuyển cần dựa trên mức độ nhạy cảm, thời hạn do nhà cung cấp quy định, chính sách tổ chức và khả năng chuyển đổi của các hệ thống sử dụng credential.

Quy trình thông thường có thể thực hiện theo các bước:

1. **Kiểm kê consumer:** xác định project, group, pipeline, môi trường, service và người vận hành đang dùng credential.
2. **Cấp credential mới:** tạo thông tin mới với quyền tương đương hoặc hẹp hơn, giới hạn resource và thời hạn.
3. **Cập nhật nơi lưu trữ:** thay giá trị CI/CD variable hoặc secret manager reference; giữ nguyên tên biến mà pipeline đang sử dụng nếu phù hợp.
4. **Kiểm tra consumer:** chạy job thử trên ref/môi trường được phép, xác nhận kết nối hoặc thao tác cần thiết thành công.
5. **Chuyển hoàn toàn:** xác nhận không còn consumer nào dùng credential cũ.
6. **Thu hồi credential cũ:** vô hiệu hóa tại hệ thống phát hành, rồi xác nhận credential cũ không còn được chấp nhận.
7. **Ghi nhận:** cập nhật owner, thời điểm luân chuyển, phạm vi và kết quả kiểm tra.

Trong một đợt luân chuyển có kế hoạch, hệ thống đích đôi khi cho phép hai credential cùng hoạt động trong một khoảng ngắn. Cách này giúp chuyển consumer mà không gây gián đoạn. Tuy nhiên, chỉ giữ credential cũ hoạt động trong khoảng thời gian cần thiết, giới hạn quyền của nó và thu hồi ngay khi chuyển đổi hoàn tất.

Không phải hệ thống nào cũng hỗ trợ hai credential cùng lúc. Với database chỉ có một mật khẩu cho một tài khoản, có thể cần tạo tài khoản mới, chuyển ứng dụng sang tài khoản đó rồi vô hiệu hóa tài khoản cũ. Hãy thiết kế quy trình theo khả năng của hệ thống đích thay vì giả định mọi secret đều có thể xoay vòng giống nhau.

## Thu hồi khi credential không còn cần thiết

Thu hồi là hành động vô hiệu hóa credential tại hệ thống đã cấp nó. Xóa giá trị khỏi GitLab variable hoặc đổi tên biến không tự thu hồi token ở registry, cloud provider, database hay máy chủ SSH.

Ví dụ theo loại credential:

| Loại credential | Nơi cần thu hồi hoặc thay đổi | Kiểm tra sau thu hồi |
| --- | --- | --- |
| Personal/project access token | Trang quản lý token hoặc API của GitLab, theo loại token. | Gọi API bằng token cũ phải bị từ chối. |
| Deploy token hoặc registry credential | Project/group hoặc registry đã cấp token. | Thử pull/push bằng credential cũ phải thất bại theo quyền đã thu hồi. |
| Cloud access key | IAM hoặc hệ thống quản lý danh tính của cloud provider. | Xác nhận key cũ inactive/deleted và audit không còn hoạt động thành công. |
| Database password | Quản trị database hoặc hệ thống quản lý user. | Kết nối bằng mật khẩu cũ bị từ chối; consumer mới vẫn kết nối được. |
| SSH key | Xóa public key khỏi `authorized_keys` hoặc hệ thống quản lý SSH access tương ứng; thu hồi certificate nếu dùng SSH CA. | Xác nhận key/certificate cũ không còn xác thực được. |
| Signing key hoặc certificate | Hệ thống CA, KMS hoặc dịch vụ ký đã cấp/quản lý. | Kiểm tra trạng thái thu hồi và quy trình thay trust/key ở consumer. |

Thu hồi cần đi cùng kiểm tra phụ thuộc. Một token hết hạn có thể làm pipeline deploy hoặc publish package thất bại; đó là tín hiệu cần xác nhận consumer đã được chuyển sang credential mới, không phải lý do để giữ credential cũ hoạt động vô thời hạn.

## Khi phát hiện bí mật bị lộ: ưu tiên containment

Hãy xem một secret đã xuất hiện ở nơi người không được phép có thể truy cập là credential có nguy cơ bị xâm phạm. Không cần đợi xác nhận có hành vi lạm dụng mới bắt đầu xử lý.

Thứ tự ưu tiên khi ứng phó:

1. **Báo sự cố:** thông báo qua kênh incident/security nội bộ đã được chỉ định. Không gửi lại secret nguyên văn trong ticket, chat hoặc email.
2. **Xác định loại và owner:** ghi nhận loại credential, hệ thống phát hành, project/job/môi trường liên quan, thời điểm phát hiện và người chịu trách nhiệm thu hồi.
3. **Ngăn sử dụng tiếp:** tạm dừng job hoặc pipeline có thể tiếp tục phát tán hoặc sử dụng secret nếu cần; khóa hoặc giới hạn quyền truy cập liên quan trong khi xử lý.
4. **Thu hồi hoặc vô hiệu hóa credential bị lộ:** thực hiện tại hệ thống đích. Nếu có thể, vô hiệu hóa ngay và cấp credential thay thế qua quy trình khẩn cấp.
5. **Kiểm tra dấu hiệu lạm dụng:** rà soát audit log, hoạt động API, lần đăng nhập, thay đổi quyền, truy cập registry/cloud/database và các thao tác triển khai trong khoảng thời gian có nguy cơ.
6. **Thay thế trong CI/CD:** cập nhật variable hoặc secret manager reference bằng credential mới, giới hạn scope và xác minh job cần thiết.
7. **Làm sạch nơi lộ:** xử lý commit, log, artifact, cache, trace, issue hoặc bản sao có chứa secret sau khi credential cũ đã bị vô hiệu hóa.
8. **Theo dõi và đóng sự cố:** chạy lại kiểm tra, xác nhận credential cũ không dùng được, theo dõi hoạt động bất thường và ghi lại nguyên nhân cùng hành động khắc phục.

Với credential có quyền rộng hoặc truy cập production, hãy phối hợp ngay với owner của hệ thống đích và nhóm bảo mật. Nếu không rõ phạm vi quyền, giả định credential có thể truy cập toàn bộ tài nguyên mà quyền hiện tại cho phép cho đến khi kiểm tra được audit và policy.

## Những nơi secret có thể còn tồn tại

Xóa một dòng khỏi `.gitlab-ci.yml` hoặc thay variable trong project không xóa mọi bản sao đã được tạo. Khi điều tra, hãy lập danh sách các vị trí có thể đã lưu secret:

| Vị trí | Việc cần kiểm tra |
| --- | --- |
| Repository và Git history | Commit hiện tại, commit cũ, branch, tag, merge request diff và fork có thể chứa giá trị. |
| Job trace và log | Output từ `echo`, lệnh debug, stack trace, tool verbose hoặc biến môi trường bị in ra. |
| Artifacts và reports | File dotenv, cấu hình build, báo cáo kiểm thử, package hoặc archive được upload. |
| Cache | Thư mục hoặc file cache có thể chứa cấu hình, credential hoặc dữ liệu sinh ra từ job. |
| Container image và layer | Secret có thể bị ghi vào Docker build context, layer, image config hoặc image đã push. |
| Runner và workspace | File tạm, shell history, process environment, thư mục dùng chung hoặc log trên host. |
| Hệ thống ngoài GitLab | Registry, cloud logs, deployment logs, ticket, chat hoặc bản sao được tải xuống. |

Việc dọn dấu vết giúp giảm khả năng người khác tiếp tục tìm thấy secret, nhưng không thay thế thu hồi credential. Nếu secret đã được commit, xóa file ở commit mới không làm nó biến mất khỏi Git history cũ. Nếu cần viết lại history, hãy phối hợp với owner repository, thông báo người dùng clone/fork và xử lý các bản sao theo chính sách tổ chức. Việc rewrite history có thể ảnh hưởng commit SHA, merge request và clone đang tồn tại.

Không đưa secret vào lệnh tìm kiếm, lệnh shell, output hoặc tài liệu sự cố theo cách làm nó xuất hiện thêm trong log. Dùng secret scanning và công cụ xử lý sự cố được phê duyệt để tìm dấu vết, đồng thời hạn chế quyền truy cập kết quả quét.

## Ví dụ: xử lý token bị commit vào repository

Giả sử một developer vô tình commit token deploy vào file cấu hình. Token có quyền publish package của project.

**Bước 1 — Thu hồi token cũ tại nơi phát hành.** Mở trang quản lý deploy token của project hoặc nhờ Maintainer thực hiện. Vô hiệu hóa token đã lộ; không chỉ xóa dòng khỏi file.

**Bước 2 — Cấp token mới với quyền tối thiểu.** Nếu job chỉ cần publish package, chỉ cấp đúng quyền cần thiết và thời hạn phù hợp. Tránh cấp quyền quản trị project.

**Bước 3 — Cập nhật CI/CD variable.** Lưu token mới trong project/group CI/CD variable hoặc secret manager theo chính sách. Dùng tên biến đã được job tham chiếu, ví dụ `PACKAGE_PUBLISH_TOKEN`, và giới hạn protected ref/environment nếu phù hợp.

```yaml
publish_package:
  stage: publish
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - package-tool login --token "$PACKAGE_PUBLISH_TOKEN"
    - package-tool publish
```

Ví dụ chỉ minh họa cách dùng biến trong job. Công cụ thực tế có thể hỗ trợ cách nhận token qua stdin hoặc file an toàn hơn; ưu tiên phương thức tránh đưa secret vào đối số process nếu có. Không bật debug trace cho job chứa secret và không in biến ra log.

**Bước 4 — Kiểm tra hoạt động bằng token mới.** Chạy pipeline trên ref được phép và xác nhận publish thành công. Sau đó thử xác minh token cũ bị từ chối theo cách không làm lộ lại giá trị.

**Bước 5 — Làm sạch lịch sử và bản sao.** Sửa file cấu hình để không chứa token, xử lý commit/history theo quy trình của tổ chức và xem xét job trace, artifacts, cache, fork hoặc bản sao đã tải. Thông báo người có clone nếu việc rewrite history yêu cầu họ đồng bộ lại repository.

**Bước 6 — Rà soát quyền và nguyên nhân.** Kiểm tra ai có thể tạo token, ai có quyền chạy job publish, vì sao secret được commit và cách thêm secret scanning hoặc review rule để ngăn lặp lại.

## Cấu hình GitLab CI/CD để giảm nguy cơ lộ secret

### Lưu trữ và giới hạn phạm vi

Đặt secret trong CI/CD variables hoặc secret manager, không trong `.gitlab-ci.yml`. Với variable nhạy cảm, cấu hình `masked` và `hidden` khi GitLab hỗ trợ, `protected` nếu chỉ ref được bảo vệ mới được dùng, và environment scope nếu secret chỉ phục vụ một môi trường. Các thuộc tính này giảm khả năng lộ nhưng không bảo vệ secret khỏi script độc hại có quyền sử dụng nó.

Chỉ cấp secret cho job thực sự cần. Hạn chế quyền sửa pipeline, quyền chạy pipeline trên protected ref, quyền sử dụng protected environment và quyền quản lý CI/CD variables. Không dùng một token quyền rộng cho tất cả project nếu có thể tạo credential riêng theo project hoặc workload.

### Tránh đưa secret vào log và artifact

- Không dùng `echo "$SECRET"`, `env`, `printenv` hoặc lệnh debug để in toàn bộ môi trường trong job có secret.
- Không bật `CI_DEBUG_TRACE` cho job chứa secret trừ khi có phê duyệt xử lý sự cố và biện pháp bảo vệ output.
- Không ghi secret vào dotenv report, file artifact, cache hoặc image layer.
- Tránh truyền secret như đối số dòng lệnh nếu công cụ hỗ trợ stdin, file-type variable hoặc secret integration an toàn hơn.
- Không giả định masking có thể che mọi dạng biến đổi, encode hoặc chuỗi bị cắt. Script có thể cố ý gửi secret ra ngoài dù log đã mask.

### Quét và ngăn tái diễn

Bật secret detection hoặc secret scanning phù hợp với phiên bản GitLab và chính sách license của project. Có thể bổ sung pre-commit hook và kiểm tra trong merge request, nhưng các kiểm tra phía client không thay thế kiểm tra phía server. Khi phát hiện secret, ưu tiên thu hồi credential trước rồi mới làm sạch history.

Thiết lập quy trình review để không chấp nhận token, private key, password hoặc file cấu hình chứa credential vào repository. Dùng mẫu cấu hình không có secret, ví dụ `.env.example`, và cung cấp giá trị thật qua cơ chế quản lý secret.

## Phân biệt luân chuyển định kỳ và ứng phó khẩn cấp

| Nội dung | Luân chuyển theo kế hoạch | Ứng phó khi bị lộ |
| --- | --- | --- |
| Mục tiêu | Thay credential trước khi hết hạn hoặc theo chu kỳ quản trị. | Ngăn credential bị lộ tiếp tục được sử dụng. |
| Credential cũ | Có thể duy trì trong thời gian overlap ngắn nếu hệ thống hỗ trợ và chưa có dấu hiệu xâm phạm. | Thu hồi/vô hiệu hóa sớm; không duy trì overlap chỉ để tiện chuyển đổi. |
| Kiểm tra | Chạy thử consumer với credential mới trước khi thu hồi credential cũ. | Contain, revoke, sau đó kiểm tra credential thay thế và consumer. |
| Dấu vết | Cập nhật inventory và lịch sử thay đổi. | Bảo toàn bằng chứng cần thiết, rà soát audit, sau đó làm sạch nơi lộ. |
| Truyền thông | Thông báo theo lịch cho owner và nhóm vận hành. | Báo qua quy trình incident/security, tránh phát tán lại secret. |

Không trì hoãn thu hồi một credential đang bị nghi ngờ xâm phạm chỉ để bảo đảm chuyển đổi không gián đoạn. Nếu cần duy trì dịch vụ, hãy cấp credential thay thế và chuyển consumer khẩn cấp, đồng thời phối hợp owner để giảm thời gian gián đoạn.

## Bài thực hành

1. Lập inventory cho một token thử nghiệm: owner, hệ thống phát hành, quyền, project/job sử dụng, nơi lưu và ngày cần luân chuyển.
2. Tạo credential mới với quyền tối thiểu; cập nhật CI/CD variable và chạy job thử để xác nhận consumer dùng được.
3. Thu hồi credential cũ tại hệ thống phát hành; xác minh credential cũ bị từ chối và job vẫn hoạt động bằng credential mới.
4. Mô phỏng secret giả (không dùng credential thật) bị commit vào repository thử nghiệm; thực hành quy trình báo sự cố và xác định những nơi cần kiểm tra.
5. Lập danh sách commit/history, job logs, artifacts, cache, runner workspace và image layers có thể chứa secret giả.
6. Bổ sung secret scanning hoặc quy tắc review phù hợp; xác nhận cấu hình pipeline không in secret và không đưa secret vào artifact.

Khi hoàn thành, bạn có thể vận hành vòng đời credential từ cấp phát đến thu hồi, luân chuyển mà hạn chế gián đoạn và phản ứng có thứ tự khi secret bị lộ. Hãy nhớ rằng xóa dấu vết trong repository hoặc GitLab chỉ xử lý nơi lưu trữ; thu hồi tại hệ thống đã cấp credential mới ngăn thông tin cũ tiếp tục được sử dụng.
