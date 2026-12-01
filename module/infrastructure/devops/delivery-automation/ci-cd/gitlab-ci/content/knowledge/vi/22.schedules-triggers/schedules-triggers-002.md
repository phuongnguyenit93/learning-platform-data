# Lịch cron, múi giờ và người sở hữu scheduled pipeline

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Không phải công việc tự động hóa nào cũng bắt đầu từ một commit hoặc merge request. Các tác vụ như kiểm tra dependency định kỳ, đồng bộ dữ liệu, dọn môi trường thử nghiệm và tạo báo cáo có thể cần chạy theo lịch.

GitLab pipeline schedules cho phép tạo pipeline theo biểu thức cron. Để lịch chạy đúng, người thiết kế cần hiểu năm trường cron, múi giờ được gắn với schedule, giới hạn thời điểm thực thi và quyền của người sở hữu schedule. Bài học này tập trung vào việc tạo lịch dễ dự đoán, bàn giao quyền sở hữu và kiểm tra pipeline định kỳ.

Sau bài học, người học có thể:

- Phân biệt scheduled pipeline với pipeline được kích hoạt bởi push, merge request hoặc API.
- Đọc và viết biểu thức cron năm trường.
- Chọn múi giờ phù hợp, hiểu mặc định UTC và tránh nhầm giờ địa phương.
- Giải thích vì sao pipeline có thể bắt đầu muộn hơn thời điểm cron.
- Xác định quyền và trách nhiệm của schedule owner.
- Bàn giao quyền sở hữu khi người tạo lịch rời project hoặc không còn hoạt động.
- Dùng `CI_PIPELINE_SOURCE == "schedule"` để chọn job phù hợp.
- Quản lý inputs, variables, target ref và lịch sử thực thi.

## 1. Scheduled pipeline là gì?

Scheduled pipeline là pipeline được GitLab tạo theo lịch thời gian, độc lập với hoạt động thay đổi mã nguồn. Nó phù hợp với các công việc cần lặp lại ngay cả khi repository không có commit mới, ví dụ:

- Quét dependency hoặc license mỗi đêm.
- Chạy integration test theo giờ thấp điểm.
- Đồng bộ dữ liệu hoặc làm mới chỉ mục tìm kiếm.
- Dọn tài nguyên tạm và kiểm tra môi trường định kỳ.
- Tạo báo cáo chất lượng, hiệu năng hoặc tình trạng hệ thống.
- Kiểm tra certificate, endpoint hoặc cấu hình sắp hết hạn.

Scheduled pipeline không được định nghĩa bằng một cron block trong `.gitlab-ci.yml`. Lịch được tạo trong project tại **Build > Pipeline schedules** hoặc thông qua API. File `.gitlab-ci.yml` quyết định các job nào được chạy khi pipeline có nguồn `schedule`.

Phân biệt nguồn pipeline:

| Nguồn | Giá trị `CI_PIPELINE_SOURCE` | Ví dụ |
| --- | --- | --- |
| Push | `push` | Developer push commit hoặc tag. |
| Merge request | `merge_request_event` | MR được tạo hoặc cập nhật. |
| Scheduled pipeline | `schedule` | Đến thời điểm cron của schedule. |
| Web/manual pipeline | `web` | Người dùng chọn Run pipeline trong giao diện. |
| Pipeline trigger token | `trigger` | Hệ thống bên ngoài gọi trigger endpoint. |
| Downstream multi-project | `pipeline` | Project khác kích hoạt pipeline. |

Sự phân biệt này giúp tránh để job bảo trì định kỳ chạy trong mọi pipeline push hoặc MR.

## 2. Tạo pipeline schedule trong giao diện GitLab

Để tạo lịch, người dùng cần có vai trò Developer, Maintainer hoặc Owner trong project và email chính đã được xác minh. Nếu schedule chạy trên protected branch, người tạo cần có quyền merge vào branch đó.

Các bước tạo:

1. Mở project GitLab.
2. Chọn **Build > Pipeline schedules**.
3. Chọn **New schedule**.
4. Nhập mô tả dễ nhận biết, ví dụ `Nightly dependency audit`.
5. Chọn cron pattern hoặc một khoảng thời gian có sẵn.
6. Chọn múi giờ cho schedule.
7. Chọn target branch hoặc tag.
8. Cấu hình inputs hoặc variables nếu pipeline cần tham số.
9. Lưu schedule và kiểm tra thời điểm chạy tiếp theo.

Một schedule nên có mô tả thể hiện mục đích, chu kỳ và owner/team phụ trách. Tên như `Nightly dependency audit - main` dễ vận hành hơn tên chung chung như `Schedule 1`.

## 3. Cấu trúc biểu thức cron

GitLab sử dụng cron gồm năm trường, cách nhau bằng dấu cách:

```text
┌──────────── phút (0-59)
│ ┌────────── giờ (0-23)
│ │ ┌──────── ngày trong tháng (1-31)
│ │ │ ┌────── tháng (1-12)
│ │ │ │ ┌──── ngày trong tuần (0-6, Chủ nhật đến Thứ bảy)
│ │ │ │ │
* * * * *
```

| Trường | Giá trị | Ví dụ |
| --- | --- | --- |
| Phút | `0-59` | `15` là phút thứ 15. |
| Giờ | `0-23` | `2` là 02:00. |
| Ngày trong tháng | `1-31` | `1` là ngày đầu tháng. |
| Tháng | `1-12` | `6` là tháng Sáu. |
| Ngày trong tuần | `0-6` | `1` là thứ Hai, `5` là thứ Sáu. |

Các ký hiệu thường dùng:

- `*`: mọi giá trị trong trường đó.
- `,`: liệt kê nhiều giá trị, ví dụ `1,15`.
- `-`: chỉ một khoảng, ví dụ `1-5`.
- `/`: bước lặp, ví dụ `*/15` nghĩa là mỗi 15 đơn vị trong trường.

Ví dụ đọc cron:

| Biểu thức | Lịch chạy |
| --- | --- |
| `0 * * * *` | Đầu mỗi giờ. |
| `15 3 * * *` | Hằng ngày lúc 03:15. |
| `0 2 * * 1-5` | 02:00 từ thứ Hai đến thứ Sáu. |
| `30 6 * * 5` | 06:30 mỗi thứ Sáu. |
| `0 0 1 * *` | 00:00 ngày đầu mỗi tháng. |
| `0 3 1,15 * *` | 03:00 ngày 1 và 15 mỗi tháng. |
| `*/15 * * * *` | Mỗi 15 phút, nếu instance cho phép tần suất đó. |

GitLab dùng thư viện `fugit` để phân tích cron và hỗ trợ một số cú pháp mở rộng như `1#2` (thứ Hai thứ hai trong tháng). Các cron tester bên ngoài có thể không hỗ trợ toàn bộ cú pháp mở rộng của GitLab; hãy kiểm tra bằng giao diện schedule và thời điểm chạy tiếp theo.

## 4. Chọn cron theo nhu cầu vận hành

Không nên chọn chu kỳ chỉ vì cron dễ viết. Hãy xác định dữ liệu cần mới đến đâu, chi phí chạy pipeline và hậu quả nếu một lần chạy bị trễ.

Ví dụ:

```text
# Kiểm tra dependency mỗi ngày lúc 02:15
15 2 * * *

# Chạy integration test từ thứ Hai đến thứ Sáu lúc 01:30
30 1 * * 1-5

# Tạo báo cáo tuần vào thứ Hai lúc 07:00
0 7 * * 1

# Dọn môi trường thử nghiệm vào ngày đầu tháng lúc 04:00
0 4 1 * *
```

Với tác vụ nặng, hãy cân nhắc chạy vào giờ thấp điểm và phân tán nhiều schedule để tránh dồn tải. Nếu nhiều project cùng chạy `0 * * * *`, hàng loạt pipeline có thể được xếp hàng cùng lúc. Có thể lệch phút bắt đầu, ví dụ `5 * * * *`, `15 * * * *` và `25 * * * *`, để giảm đợt tải đồng thời.

Không đặt lịch chạy mỗi phút nếu tác vụ không cần độ mới cao. Pipeline có thể tốn runner, tạo nhiều artifact và gây tải lên GitLab hoặc hệ thống đích.

## 5. Múi giờ của schedule

Múi giờ là một thuộc tính của pipeline schedule. Nếu không chỉ định, múi giờ mặc định là UTC. Người tạo lịch nên chọn rõ múi giờ để biểu thức cron phản ánh đúng giờ nghiệp vụ.

Ví dụ một tác vụ cần chạy lúc 02:00 theo giờ Việt Nam có thể cấu hình:

```text
Cron: 0 2 * * *
Timezone: Asia/Ho_Chi_Minh
Target ref: main
```

`Asia/Ho_Chi_Minh` là múi giờ IANA cho Việt Nam (UTC+07:00, không áp dụng daylight saving time hiện hành). Vì vậy, schedule này được hiểu là 02:00 theo giờ Việt Nam. Nếu chọn UTC thay vì `Asia/Ho_Chi_Minh`, cron `0 2 * * *` sẽ chạy theo 02:00 UTC, tương đương 09:00 tại Việt Nam.

Một số điểm cần nhớ:

- Múi giờ profile của người dùng không tự động thay thế múi giờ được lưu trong schedule.
- Múi giờ mặc định của schedule là UTC nếu không chọn múi giờ khác.
- GitLab API lưu múi giờ trong thuộc tính `cron_timezone`.
- Có thể dùng tên múi giờ được GitLab hỗ trợ, chẳng hạn `Asia/Ho_Chi_Minh`, `Asia/Tokyo` hoặc `America/New_York`.
- Khi lịch phục vụ người dùng ở một khu vực có daylight saving time (DST), thời điểm UTC tương ứng có thể thay đổi theo mùa.

Với múi giờ có DST, cần kiểm tra thời điểm chạy quanh ngày chuyển giờ. Một số giờ địa phương có thể không tồn tại hoặc lặp lại khi đồng hồ chuyển đổi. Nếu yêu cầu thời gian tuyệt đối chính xác, hãy cân nhắc lịch UTC và chuyển đổi thời gian trong tác vụ, hoặc tránh đặt lịch vào khoảng giờ chuyển DST.

## 6. Cron không bảo đảm pipeline bắt đầu chính xác từng phút

Cron xác định thời điểm schedule đủ điều kiện được xử lý. Nó không bảo đảm job bắt đầu đúng giây hoặc pipeline hoàn tất đúng giờ.

GitLab dùng một tiến trình nội bộ gọi là pipeline schedule worker để tìm và xếp hàng các schedule đến hạn. Worker không chạy liên tục; tần suất phụ thuộc cấu hình instance. Trên GitLab Self-Managed, quản trị viên có thể cấu hình `pipeline_schedule_worker_cron`. GitLab.com cũng có giới hạn tần suất riêng.

Khi có nhiều schedule cùng đến hạn hoặc hệ thống bận, pipeline có thể bắt đầu muộn vài phút, thậm chí lâu hơn tùy tải và cách xử lý theo batch. Vì vậy:

- Không dùng scheduled pipeline làm cơ chế real-time hoặc hard real-time.
- Nếu tác vụ cần hoàn tất trước một deadline, hãy đặt lịch đủ sớm và có bước kiểm tra hoàn tất.
- Không giả định `*/1 * * * *` sẽ chạy đúng mỗi phút trên mọi GitLab instance.
- Kiểm tra giới hạn tần suất tối đa do instance áp dụng.
- Theo dõi queue time và thời điểm pipeline thực sự bắt đầu.

Trên GitLab Self-Managed, quản trị viên có thể thay đổi tần suất schedule worker trong cấu hình GitLab. Người dùng project thông thường không thể tự vượt qua giới hạn của instance bằng cách nhập cron dày hơn.

## 7. Người sở hữu scheduled pipeline

Người tạo pipeline schedule trở thành schedule owner. Pipeline chạy với quyền của owner, không phải mặc nhiên với quyền của người tạo commit hoặc người cuối cùng sửa file `.gitlab-ci.yml`.

Quyền của owner ảnh hưởng đến khả năng:

- Chạy pipeline trên protected branch hoặc protected tag.
- Truy cập protected environments theo quyền được cấp.
- Sử dụng CI/CD job token với phạm vi quyền tương ứng.
- Thực hiện thao tác deploy hoặc truy cập tài nguyên mà job được phép dùng.

Điều kiện tạo schedule:

- Có vai trò Developer, Maintainer hoặc Owner trong project.
- Email chính đã được xác minh.
- Nếu target là protected branch, owner cần quyền merge vào branch đó.

Do pipeline chạy với quyền owner, schedule không nên được tạo bởi tài khoản cá nhân có quyền cao hơn mức tác vụ cần. Hãy dùng người sở hữu phù hợp với trách nhiệm vận hành, giới hạn quyền và bảo đảm có quy trình bàn giao khi nhân sự thay đổi.

## 8. Khi owner không còn hoạt động hoặc rời project

Nếu owner bị block hoặc bị xóa khỏi project, schedule có thể chuyển sang trạng thái `Inactive` và không tiếp tục chạy. Đây là nguyên nhân thường gặp khi một lịch đang hoạt động bỗng dừng sau khi nhân sự rời nhóm.

Quy trình bàn giao nên gồm:

1. Kiểm kê các schedule đang hoạt động và xác định owner hiện tại.
2. Xác định team hoặc cá nhân sẽ chịu trách nhiệm tiếp theo.
3. Kiểm tra quyền của người nhận, nhất là protected branch và protected environment.
4. Người có vai trò Maintainer hoặc Owner chọn **Take ownership** trên schedule.
5. Xác minh owner mới, trạng thái active và lần chạy kế tiếp.
6. Chạy thử schedule hoặc theo dõi lần chạy định kỳ kế tiếp.
7. Kiểm tra CI/CD variables, permissions và audit trail có liên quan.

Người có vai trò Maintainer hoặc Owner trong project có thể nhận ownership của schedule. Sau khi nhận quyền, schedule chạy với quyền của owner mới. Việc bàn giao do đó có thể thay đổi khả năng truy cập protected resources; hãy kiểm tra quyền trước khi tiếp tục bật schedule.

Trong giao diện, thao tác ở **Build > Pipeline schedules > Take ownership**. API cũng hỗ trợ endpoint `POST /projects/:id/pipeline_schedules/:pipeline_schedule_id/take_ownership`.

## 9. Chọn target branch hoặc tag

Mỗi schedule chạy pipeline trên một target ref cụ thể. Ref có thể là branch hoặc tag. Với schedule bảo trì hoặc kiểm tra định kỳ, thường nên chọn branch ổn định như `main`.

Ví dụ:

```text
Description: Nightly dependency audit
Cron: 15 2 * * 1-5
Timezone: Asia/Ho_Chi_Minh
Target ref: main
```

Hãy lưu ý:

- Schedule trên branch chạy cấu hình và mã nguồn của ref được chọn tại thời điểm pipeline được tạo.
- Nếu branch thay đổi, lần chạy tiếp theo có thể dùng commit mới nhất của branch đó.
- Schedule trên tag cố định vào ref tag; phù hợp với tác vụ cần kiểm tra một phiên bản đã phát hành.
- Protected branch/tag yêu cầu owner có quyền tương ứng.
- Nếu branch bị xóa hoặc đổi tên, schedule có thể không tạo được pipeline như mong đợi.

Với tác vụ production, không nên chọn một branch thử nghiệm hoặc tag thay đổi không có quy trình quản lý rõ ràng.

## 10. Chọn job chạy trong scheduled pipeline

Trong `.gitlab-ci.yml`, dùng `CI_PIPELINE_SOURCE` để giới hạn job cho schedule:

```yaml
stages:
  - audit
  - report

nightly_dependency_audit:
  stage: audit
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/dependency-audit.sh

publish_audit_report:
  stage: report
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  needs:
    - nightly_dependency_audit
  script:
    - ./ci/publish-audit-report.sh
```

`rules` được đánh giá khi pipeline được tạo. Nếu schedule cần chạy job nhưng `workflow:rules` loại `CI_PIPELINE_SOURCE == "schedule"`, pipeline có thể không được tạo. Vì vậy, hãy kiểm tra cả `workflow:rules` ở cấp pipeline và `rules` của từng job.

Nếu một job cần chạy cho cả schedule và branch mặc định, có thể khai báo nhiều rule:

```yaml
smoke_test:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/smoke-test.sh
```

Đặt điều kiện cụ thể và kiểm tra thứ tự rule để tránh vô tình chạy job định kỳ trong mọi loại pipeline.

## 11. Schedule variables và pipeline inputs

Schedule có thể truyền dữ liệu cấu hình vào pipeline theo hai cách chính: CI/CD variables và pipeline inputs.

### Schedule variables

Variables được cấu hình trên schedule chỉ có trong các pipeline được kích hoạt bởi schedule đó. Chúng có mức ưu tiên cao trong cơ chế phân giải biến và có thể ghi đè biến cùng tên được khai báo trong `.gitlab-ci.yml`, project hoặc group.

Ví dụ:

```yaml
scheduled_report:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/report.sh "$REPORT_SCOPE"
```

Schedule có thể khai báo `REPORT_SCOPE=all` để chọn phạm vi báo cáo. Tránh dùng tên biến trùng với predefined variables như `CI_COMMIT_SHA`, vì ghi đè các biến hệ thống có thể làm pipeline hoạt động khó dự đoán.

### Pipeline inputs

Từ GitLab 17.11, schedule hỗ trợ cấu hình inputs được khai báo bằng `spec:inputs`; tính năng này generally available từ GitLab 18.1. Inputs phù hợp hơn cho tham số cấu hình pipeline vì có thể khai báo kiểu, giá trị mặc định và lựa chọn hợp lệ.

Ví dụ trong `.gitlab-ci.yml`:

```yaml
spec:
  inputs:
    report_scope:
      type: string
      options:
        - changed
        - all
      default: changed
---

scheduled_report:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/report.sh "$[[ inputs.report_scope ]]"
```

Khi tạo schedule, người dùng có thể đặt input `report_scope` thành `all` hoặc `changed`. Mỗi schedule có thể cấu hình tối đa 20 inputs. Giá trị input được dùng mỗi lần schedule kích hoạt pipeline.

Ưu tiên inputs cho tham số điều khiển pipeline khi GitLab instance hỗ trợ. Dùng CI/CD variables cho những trường hợp cần cơ chế biến môi trường hoặc tích hợp cũ; không lưu password, token hoặc private key trong schedule variables.

## 12. Chạy schedule thủ công và phân biệt quyền

Người có quyền phù hợp có thể chọn **Run** cạnh schedule để kích hoạt pipeline ngay, không cần chờ lần cron tiếp theo. Việc chạy thủ công này không làm thay đổi thời điểm chạy kế tiếp.

Điểm quan trọng: khi một người dùng bấm Run để chạy schedule ngay, pipeline được thực thi với quyền của chính người dùng đó thay vì quyền của schedule owner. Do đó, cùng một schedule có thể hoạt động khác nhau giữa lần chạy định kỳ và lần chạy thủ công nếu hai người có quyền khác nhau.

Khi điều tra khác biệt, hãy kiểm tra:

- Pipeline được tạo tự động theo cron hay được kích hoạt bằng nút Run.
- Ai là schedule owner tại thời điểm chạy.
- Ai đã bấm Run nếu pipeline được kích hoạt thủ công.
- Quyền protected branch, protected environment và job token của người thực thi.

Không dùng một lần Run thủ công thành công để kết luận rằng schedule owner cũng có đủ quyền cho lần chạy định kỳ tiếp theo.

## 13. Quản lý schedule bằng API

GitLab cung cấp Pipeline Schedules API để kiểm kê, tạo, cập nhật, kích hoạt, vô hiệu hóa và bàn giao ownership.

Các endpoint chính:

| Thao tác | Method và endpoint |
| --- | --- |
| Liệt kê schedule của project | `GET /projects/:id/pipeline_schedules` |
| Xem một schedule | `GET /projects/:id/pipeline_schedules/:schedule_id` |
| Tạo schedule | `POST /projects/:id/pipeline_schedules` |
| Cập nhật schedule | `PUT /projects/:id/pipeline_schedules/:schedule_id` |
| Nhận ownership | `POST /projects/:id/pipeline_schedules/:schedule_id/take_ownership` |
| Xóa schedule | `DELETE /projects/:id/pipeline_schedules/:schedule_id` |
| Liệt kê pipeline do schedule tạo | `GET /projects/:id/pipeline_schedules/:schedule_id/pipelines` |

Ví dụ tạo schedule bằng API:

```bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules" \
  --form "description=Nightly dependency audit" \
  --form "ref=main" \
  --form "cron=15 2 * * 1-5" \
  --form "cron_timezone=Asia/Ho_Chi_Minh" \
  --form "active=true"
```

Token cần được lưu an toàn trong secret store hoặc biến môi trường bảo vệ; không commit token vào repository hoặc in nó ra log. API nhận `cron_timezone` theo múi giờ được GitLab hỗ trợ; mặc định là UTC nếu bỏ qua.

Có thể dùng `glab schedule create` hoặc `glab schedule update` để quản lý schedule từ terminal. Hãy kiểm tra phiên bản GitLab CLI và project đích trước khi tự động hóa thao tác này.

## 14. Theo dõi lịch sử và xác minh schedule

Sau khi tạo schedule, không nên chỉ nhìn trạng thái Active. Cần xác minh pipeline thực tế đã được tạo và job mong đợi đã chạy.

Các bước kiểm tra:

1. Mở **Build > Pipeline schedules** và kiểm tra description, cron, timezone, target ref, owner và trạng thái Active.
2. Xem thời điểm chạy kế tiếp (`Next run`).
3. Kiểm tra danh sách pipeline được schedule tạo.
4. Mở pipeline gần nhất, xác nhận `CI_PIPELINE_SOURCE` là `schedule`.
5. Kiểm tra commit SHA và ref của pipeline.
6. Xem job nào được thêm vào hoặc bị bỏ qua bởi `rules`.
7. Kiểm tra runner queue, job log, artifacts và thông báo lỗi.
8. Đặt cảnh báo nếu schedule không tạo pipeline trong khoảng thời gian dự kiến.

API có thể trả về `active`, `cron`, `cron_timezone`, `next_run_at`, `last_pipeline` và `owner`. Endpoint liệt kê pipeline do schedule tạo có thể lọc theo trạng thái như `pending`, `running`, `success`, `failed` hoặc `canceled`.

## 15. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Pipeline chạy sai giờ | Schedule dùng UTC hoặc timezone không đúng giờ nghiệp vụ. | Kiểm tra `cron_timezone`, `Next run` và quy đổi UTC/local. |
| Pipeline bắt đầu muộn | Schedule worker, hàng đợi hoặc runner đang bận. | Kiểm tra queue time, tần suất instance và phân tán các schedule. |
| Schedule chuyển sang Inactive | Owner bị block hoặc bị xóa khỏi project. | Người có vai trò Maintainer/Owner nhận ownership và xác minh quyền. |
| Schedule không tạo pipeline | Target ref không tồn tại, `.gitlab-ci.yml` sai hoặc workflow loại nguồn schedule. | Kiểm tra ref, CI Lint và `workflow:rules`. |
| Job định kỳ không xuất hiện | `rules` không khớp `CI_PIPELINE_SOURCE == "schedule"`. | Kiểm tra rule của job và pipeline source. |
| Deploy định kỳ bị từ chối | Schedule owner không có quyền protected branch/environment. | Xác minh owner và quyền merge/deploy tương ứng. |
| Run thủ công thành công nhưng cron thất bại | Người bấm Run có quyền khác schedule owner. | Kiểm tra identity và quyền của owner. |
| Pipeline nhận giá trị biến không mong muốn | Schedule variable trùng tên và ghi đè biến khác. | Đổi tên biến hoặc dùng inputs có ràng buộc. |
| Lịch chạy dồn gây quá tải | Nhiều schedule dùng cùng phút bắt đầu. | Lệch phút và theo dõi năng lực runner. |
| Lịch dừng sau khi nhân sự nghỉ | Schedule phụ thuộc quyền của owner cũ. | Bàn giao ownership trước khi tài khoản bị vô hiệu hóa. |

## 16. Ví dụ tổng hợp: nightly audit theo giờ Việt Nam

Giả sử nhóm cần chạy kiểm tra dependency từ thứ Hai đến thứ Sáu lúc 02:15 theo giờ Việt Nam. Schedule được tạo với các giá trị:

```text
Description: Nightly dependency audit
Cron: 15 2 * * 1-5
Timezone: Asia/Ho_Chi_Minh
Target ref: main
Owner: maintainer chịu trách nhiệm vận hành CI
Input: report_scope = all
```

Job trong `.gitlab-ci.yml`:

```yaml
stages:
  - audit
  - report

nightly_dependency_audit:
  stage: audit
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - ./ci/dependency-audit.sh --scope all
  artifacts:
    when: always
    paths:
      - reports/dependency-audit.json
    expire_in: 14 days

publish_nightly_report:
  stage: report
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  needs:
    - job: nightly_dependency_audit
      artifacts: true
  script:
    - ./ci/publish-report.sh reports/dependency-audit.json
```

Quy trình vận hành:

1. Schedule worker đưa pipeline vào hàng đợi khi lịch đến hạn.
2. Pipeline được tạo trên ref `main` với nguồn `schedule`.
3. `nightly_dependency_audit` chạy vì rule khớp.
4. Báo cáo được lưu thành artifact để điều tra nếu job thất bại.
5. `publish_nightly_report` nhận artifact và công bố kết quả.
6. Owner theo dõi pipeline gần nhất và xử lý nếu lịch chuyển inactive hoặc bị trễ.

Ví dụ này giả định script, report path và runner đã được cấu hình. Nếu báo cáo là dữ liệu bắt buộc để publish, hãy để job audit thất bại làm pipeline dừng theo luồng mặc định; không dùng `allow_failure: true` để che lỗi.

## 17. Nguyên tắc quản lý cron, timezone và ownership

- Dùng cron năm trường và kiểm tra lại cách đọc từng trường trước khi lưu.
- Chọn timezone rõ ràng; không mặc định giờ hiển thị trong browser là timezone của schedule.
- Dùng `Asia/Ho_Chi_Minh` cho lịch theo giờ Việt Nam; kiểm tra DST nếu dùng vùng có đổi giờ.
- Hiểu rằng schedule worker và runner queue có thể làm pipeline bắt đầu muộn.
- Chọn tần suất theo nhu cầu và giới hạn của GitLab instance.
- Chọn target branch/tag ổn định và có quyền phù hợp.
- Dùng `CI_PIPELINE_SOURCE == "schedule"` để giới hạn job định kỳ.
- Ưu tiên pipeline inputs cho tham số cấu hình; không lưu secrets trong schedule variables.
- Ghi nhận owner và team chịu trách nhiệm cho mỗi schedule.
- Bàn giao ownership trước khi owner rời project hoặc bị vô hiệu hóa.
- Phân biệt quyền của schedule owner với quyền của người bấm Run thủ công.
- Theo dõi Next run, last pipeline, queue time và lịch sử trạng thái.

Scheduled pipeline chỉ đáng tin cậy khi cả biểu thức cron, múi giờ, quyền của owner và điều kiện job đều đúng. Khi các yếu tố này được quản lý rõ ràng, nhóm có thể tự động hóa công việc định kỳ, bàn giao vận hành an toàn và phát hiện sớm lịch chạy bị lệch hoặc ngừng hoạt động.

## Tài liệu tham khảo

- [GitLab Docs: Scheduled pipelines](https://docs.gitlab.com/ci/pipelines/schedules/)
- [GitLab Docs: Cron syntax](https://docs.gitlab.com/topics/cron/)
- [GitLab Docs: Pipeline schedules API](https://docs.gitlab.com/api/pipeline_schedules/)
- [GitLab Docs: CI/CD limits — maximum scheduled pipeline frequency](https://docs.gitlab.com/administration/cicd/limits/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
