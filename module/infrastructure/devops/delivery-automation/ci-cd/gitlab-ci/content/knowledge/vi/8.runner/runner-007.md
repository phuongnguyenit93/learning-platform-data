# Trạng thái online, paused, pending và nguyên nhân job chưa có máy nhận

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một job đã được tạo nhưng nằm lâu ở trạng thái `pending`, nguyên nhân thường liên quan đến việc GitLab chưa tìm được GitLab Runner phù hợp hoặc runner chưa thể nhận thêm việc. Để xử lý chính xác, cần phân biệt trạng thái kết nối của runner với trạng thái của job: `online` và `offline` mô tả việc runner có liên lạc với GitLab gần đây hay không; `paused` cho biết runner có bị tạm dừng nhận job hay không; còn `pending` là trạng thái của job đang chờ được thực thi.

Sau bài học, người học có thể đọc trạng thái runner và job, kiểm tra điều kiện ghép job với runner, giải thích vì sao runner online vẫn có thể không nhận job, và thực hiện quy trình chẩn đoán từ tags, phạm vi, protected, khả năng chạy job không tag đến concurrency và kết nối.

## 1. Phân biệt trạng thái của runner và trạng thái của job

GitLab hiển thị thông tin runner và trạng thái job ở những nơi khác nhau. Không nên xem các nhãn này như những trạng thái cùng một loại.

| Trạng thái/thuộc tính | Áp dụng cho | Ý nghĩa | Tác động thường gặp |
| --- | --- | --- | --- |
| `online` | Runner | Runner đã liên lạc với GitLab gần đây | Có thể nhận job nếu các điều kiện khác phù hợp và còn năng lực |
| `offline` | Runner | GitLab không nhận được liên lạc gần đây từ runner | Runner thường không thể nhận job mới cho đến khi kết nối hoạt động trở lại |
| `paused` | Runner | Runner bị quản trị viên tạm dừng nhận job | Dù tiến trình vẫn online, runner không được phân công job mới |
| `pending` | Job | Job đã sẵn sàng để thực thi và đang chờ runner nhận | Cần kiểm tra runner phù hợp, trạng thái và năng lực xử lý |
| `running` | Job | Runner đã nhận job và đang thực thi | Kiểm tra log, executor và script nếu job không tiến triển |
| `failed` | Job | Job đã kết thúc với lỗi | Đọc log để xác định lỗi trong chuẩn bị môi trường hoặc lệnh thực thi |

`paused` là thuộc tính quản trị độc lập với tình trạng kết nối. Một runner có thể vẫn liên lạc với GitLab nhưng bị paused. Ngược lại, một runner không paused vẫn có thể offline vì máy chủ tắt, dịch vụ Runner dừng hoặc mạng gặp sự cố.

`pending` thuộc về job, không phải trạng thái của máy runner. Job đã sẵn sàng để thực thi nhưng chưa được runner nhận. Nếu job còn chờ stage hoặc `needs` chưa hoàn tất, đó là điều kiện phụ thuộc của pipeline; kiểm tra đồ thị và trạng thái job liên quan trước khi kết luận runner đang thiếu. Khi job không xuất hiện trong pipeline, hãy kiểm tra điều kiện tạo job như `workflow:rules` và `rules`; đó cũng là vấn đề khác với job đã tồn tại nhưng đang pending.

## 2. GitLab tìm runner cho job như thế nào?

GitLab Runner thường chủ động liên lạc với GitLab để hỏi công việc. GitLab chọn một job đang sẵn sàng và chỉ giao cho runner đáp ứng điều kiện của job. Runner nhận job, yêu cầu executor chuẩn bị môi trường, chạy script rồi gửi trạng thái và kết quả về GitLab.

```mermaid
flowchart TD
    A[Pipeline tạo job] --> B{Job đã đủ điều kiện chạy?}
    B -- Chưa --> C[Chờ stage hoặc needs]
    C --> B
    B -- Rồi --> D[Job pending, chờ runner]
    D --> E[Runner liên lạc và yêu cầu job]
    E --> F{Runner hoạt động và được phép?}
    F -- Không --> G[Job tiếp tục pending]
    G --> E
    F -- Có --> H{Tags, ref và phạm vi phù hợp?}
    H -- Không --> G
    H -- Có --> I{Còn slot và tài nguyên?}
    I -- Không --> G
    I -- Có --> J[GitLab giao job cho runner]
    J --> K[Executor chuẩn bị môi trường]
    K --> L[Job running]
    L --> M[Runner gửi kết quả về GitLab]
```

Một runner online chỉ chứng minh runner đã liên lạc với GitLab gần đây. GitLab vẫn phải kiểm tra phạm vi sử dụng, tags, điều kiện protected, cấu hình chạy job không tag và năng lực nhận việc. Vì vậy, “online” không đồng nghĩa với “có thể chạy mọi job”.

## 3. Trạng thái online và offline

### Online

Runner được xem là online khi GitLab nhận được liên lạc gần đây từ runner. Runner thường xuyên hỏi GitLab để nhận job và gửi trạng thái hoạt động. Nếu runner online và được cấu hình đúng, nó có thể nhận các job phù hợp.

Tuy nhiên, online không đảm bảo runner đang rảnh. Runner có thể đã dùng hết số job đồng thời, thiếu tài nguyên executor hoặc không có tag/phạm vi phù hợp với job đang chờ. Trạng thái online cũng không chứng minh mọi thành phần bên trong executor đều khỏe mạnh; lỗi Docker daemon, Kubernetes API hoặc môi trường thực thi có thể chỉ bộc lộ khi runner nhận job.

### Offline

Runner hiển thị offline khi GitLab không nhận được liên lạc từ runner trong khoảng thời gian xác định theo cơ chế trạng thái của GitLab. Một số nguyên nhân thường gặp:

- Máy ảo, máy chủ hoặc pod chạy Runner đã dừng.
- Dịch vụ hoặc tiến trình GitLab Runner bị dừng, treo hoặc khởi động lỗi.
- Runner không truy cập được GitLab do DNS, firewall, proxy, TLS hoặc định tuyến mạng.
- URL GitLab hoặc cấu hình kết nối của Runner không còn đúng.
- Thông tin xác thực runner không hợp lệ hoặc runner không còn được phép liên lạc.
- Máy chủ quá tải khiến Runner không gửi được yêu cầu hoặc heartbeat đúng hạn.

Khi offline, runner không thể nhận job mới qua kết nối đó. Hãy kiểm tra máy chạy runner, dịch vụ, log và khả năng truy cập GitLab trước khi thay đổi tags hoặc pipeline.

### Đọc trạng thái một cách thận trọng

Trạng thái online/offline được suy ra từ lần liên lạc gần nhất; giao diện có thể cập nhật chậm hơn trạng thái thực tế của máy. Ngưỡng thời gian và nhãn hiển thị có thể thay đổi theo phiên bản GitLab. Khi cần xác minh, hãy đối chiếu thời điểm liên lạc gần nhất với log của tiến trình Runner và trạng thái dịch vụ trên máy chủ.

## 4. Paused: runner bị tạm dừng nhận job

Quản trị viên có thể pause runner từ giao diện quản lý runner. Mục đích thường là bảo trì máy, thay đổi cấu hình, điều tra sự cố hoặc ngăn runner nhận job mới trong một khoảng thời gian.

Khi runner paused:

- GitLab không phân công job mới cho runner đó.
- Runner có thể vẫn liên lạc với GitLab và được hiển thị online.
- Những job đã được runner nhận trước khi pause có thể tiếp tục tùy thời điểm và trạng thái thực thi; pause chủ yếu ngăn nhận công việc mới.
- Các job pending cần một runner khác phù hợp hoặc phải chờ runner được resume.

Để runner nhận job trở lại, người có quyền quản trị mở trang runner và chọn resume/unpause theo giao diện phiên bản đang dùng. Trước khi resume, xác nhận máy và executor đã sẵn sàng, tags và quyền truy cập đúng, đặc biệt nếu runner được dùng cho deploy hoặc truy cập secrets.

Không nên pause một runner để xử lý job pending nếu chưa hiểu tác động đến các pipeline khác đang dùng chung runner. Nếu runner dùng chung cho nhiều project, việc pause có thể làm tăng hàng đợi ở tất cả project đó.

## 5. Vì sao job vẫn pending dù có runner online?

GitLab cần tìm được runner vừa hoạt động, vừa được phép phục vụ project, vừa thỏa mãn yêu cầu của job. Các điều kiện dưới đây là những nguyên nhân phổ biến khiến job chưa có runner nhận.

### Phạm vi runner không bao gồm project

Runner có thể được quản lý ở cấp project, group hoặc instance:

- **Project runner** được gán cho project cụ thể.
- **Group runner** có thể phục vụ các project trong group theo cấu hình và quyền sử dụng.
- **Instance runner** được quản trị ở cấp GitLab instance; project phải được phép sử dụng loại runner này theo cài đặt instance/project.

Một runner online ở project khác không tự động phục vụ project hiện tại. Kiểm tra runner có được bật hoặc gán cho project, group có bao gồm project hay instance runner có được phép sử dụng hay không. Với runner bị giới hạn cho project cụ thể, xác nhận job đang chạy trong đúng project đó.

### Tags của job không khớp runner

Nếu job khai báo `tags`, runner phải có tất cả các tag được yêu cầu. Đây là phép khớp theo tập hợp: job yêu cầu `linux` và `docker` thì runner cần có cả hai tag. Runner chỉ có `linux` sẽ không nhận job đó.

```yaml
build-linux:
  stage: build
  tags:
    - linux
    - docker
  script:
    - ./build.sh
```

Runner có tags `linux`, `docker`, `amd64` có thể nhận job trên; runner chỉ có `linux`, `amd64` thì không. Runner có thêm tag không gây vấn đề, miễn là chứa đủ tất cả tags của job.

Tags mô tả năng lực hoặc loại môi trường mà job cần, ví dụ `linux`, `windows`, `docker`, `gpu` hoặc `deploy`. Tags không tự cài đặt công cụ. Quản trị viên phải bảo đảm máy và executor thật sự có năng lực tương ứng.

### Job không có tag nhưng runner không nhận job untagged

Nếu job không khai báo `tags`, runner cần được cấu hình cho phép nhận job không tag (`Run untagged jobs`). Nếu tùy chọn này bị tắt, runner có thể online nhưng bỏ qua job không tag.

Ví dụ job không có tags:

```yaml
quick-check:
  stage: test
  script:
    - ./scripts/quick-check.sh
```

Hãy kiểm tra tùy chọn run untagged của runner. Nếu job cần một môi trường cụ thể, cách rõ ràng hơn là khai báo tags phù hợp và gán cùng tags cho runner có đúng năng lực.

### Protected runner không phù hợp với ref

Runner được đánh dấu protected chỉ nhận job từ branch hoặc tag được bảo vệ theo chính sách GitLab. Nếu pipeline chạy từ branch không được bảo vệ, runner protected sẽ không nhận job đó, dù runner online và tags khớp.

Kiểm tra:

- Runner có được đánh dấu protected hay không.
- Branch hoặc tag của pipeline có được bảo vệ trong project hay không.
- Job có thực sự cần chạy trên runner có quyền truy cập tài nguyên nhạy cảm không.

Không bỏ cờ protected chỉ để làm job chạy được. Nếu job cần chạy trên branch không được bảo vệ, hãy đánh giá lại yêu cầu truy cập và dùng runner có phạm vi quyền phù hợp.

### Runner đã đạt giới hạn concurrency

Runner có thể online nhưng tất cả slot thực thi đã được sử dụng. GitLab phải chờ một job đang chạy hoàn tất trước khi giao job mới.

GitLab Runner có một số tham số cấu hình liên quan:

| Tham số | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `concurrent` | Toàn bộ tiến trình Runner | Giới hạn tổng số job được chạy đồng thời bởi tiến trình |
| `limit` | Một cấu hình runner trong `config.toml` | Giới hạn số job đồng thời của cấu hình runner đó; `0` thường biểu thị không đặt giới hạn riêng ở mức này |
| `request_concurrency` | Yêu cầu lấy job | Giới hạn số yêu cầu đồng thời dùng để hỏi GitLab; ảnh hưởng tốc độ lấy việc, không phải số slot thực thi job |

Ví dụ một tiến trình có `concurrent = 4` thì tổng số job chạy đồng thời qua tiến trình không vượt quá bốn, ngay cả khi có nhiều cấu hình runner bên dưới. Nếu mỗi runner entry còn đặt `limit`, giới hạn đó cũng phải được đáp ứng.

Tăng concurrency có thể giảm thời gian chờ nhưng cũng tăng tải CPU, RAM, đĩa, mạng và executor. Hãy dựa trên tài nguyên thực tế, thời lượng job và khả năng mở rộng của Docker/Kubernetes/autoscaler. Không tăng giới hạn một cách tùy tiện khi máy chủ đang thiếu tài nguyên.

`request_concurrency` thấp có thể làm Runner phát hiện job mới chậm hơn trong một số cấu hình polling/long polling. Tham số này điều khiển số yêu cầu hỏi việc, không thay thế `concurrent` hoặc `limit`.

### Runner không thể tạo môi trường thực thi

Nếu runner đã nhận job, job thường chuyển sang `running` rồi mới gặp lỗi khi khởi tạo executor, tải image, tạo pod hoặc chuẩn bị workspace. Đây là tình huống khác với job pending do không có runner nhận.

Khi thấy job đã running nhưng thất bại rất sớm, đọc log để tìm lỗi như Docker daemon không hoạt động, Kubernetes API không truy cập được, thiếu quyền, hết tài nguyên hoặc không tải được image. Kiểm tra log Runner và log của hạ tầng executor để tìm nguyên nhân gốc.

## 6. Quy trình chẩn đoán job pending

Thực hiện kiểm tra theo thứ tự để khoanh vùng từ điều kiện cơ bản đến hạ tầng:

1. **Xác nhận job đã sẵn sàng để chạy.** Nếu job không xuất hiện, kiểm tra `workflow:rules` và `rules`. Nếu job còn chờ stage hoặc `needs`, kiểm tra trạng thái dependency; job chưa đủ điều kiện không phải là trường hợp runner không nhận job.
2. **Đọc thông báo của job.** Trang job/pipeline thường hiển thị thông báo về việc job đang chờ runner hoặc không có runner phù hợp. Ghi nhận tên job, tags, ref và project.
3. **Kiểm tra runner được phép phục vụ project.** Xác nhận runner thuộc project/group/instance phù hợp và project được phép sử dụng runner đó.
4. **Kiểm tra trạng thái runner.** Nếu offline, kiểm tra dịch vụ và kết nối. Nếu paused, resume khi đã sẵn sàng. Nếu online, tiếp tục kiểm tra các điều kiện khác.
5. **So sánh tags.** Tất cả tags của job phải có trong runner. Với job không tag, kiểm tra tùy chọn run untagged.
6. **Kiểm tra protected.** Đối chiếu trạng thái protected của runner với branch/tag của pipeline.
7. **Kiểm tra năng lực và concurrency.** Xem job đang chạy, giới hạn `concurrent`/`limit`, tài nguyên máy và tốc độ polling.
8. **Kiểm tra log và kết nối.** Nếu runner không liên lạc, kiểm tra URL, DNS, proxy, firewall, TLS, xác thực và log tiến trình.

```mermaid
flowchart TD
    A[Job pending] --> B{Job có được tạo và dependency đã sẵn sàng?}
    B -- Không --> C[Kiểm tra rules, stages và needs]
    B -- Có --> D{Có runner đúng phạm vi?}
    D -- Không --> E[Bật/gán runner phù hợp]
    D -- Có --> F{Runner online và không paused?}
    F -- Không --> G[Kiểm tra service, mạng hoặc resume runner]
    F -- Có --> H{Tags, untagged và protected khớp?}
    H -- Không --> I[Điều chỉnh cấu hình có kiểm soát]
    H -- Có --> J{Còn slot và tài nguyên?}
    J -- Không --> K[Chờ slot hoặc điều chỉnh capacity]
    J -- Có --> L[Kiểm tra polling, log và executor]
```

## 7. Kiểm tra runner trên máy chủ

Khi có quyền quản trị máy runner, kiểm tra trạng thái dịch vụ và log ngay trên host. Tùy cách cài đặt, Runner có thể chạy như dịch vụ hệ điều hành, container hoặc pod.

Với cài đặt GitLab Runner dạng dịch vụ, các lệnh CLI thường hữu ích gồm:

```bash
gitlab-runner status
gitlab-runner list
gitlab-runner verify
```

- `status` kiểm tra trạng thái dịch vụ Runner theo cách cài đặt hỗ trợ.
- `list` hiển thị các runner đã được đăng ký trong cấu hình cục bộ; không chia sẻ token hoặc thông tin bí mật khi gửi kết quả kiểm tra.
- `verify` kiểm tra runner đã đăng ký có thể liên lạc với GitLab hay không. Kết quả verify tốt không thay thế việc kiểm tra tiến trình dịch vụ có đang chạy và nhận job hay không.

Đối với cài đặt container hoặc Kubernetes, kiểm tra trạng thái container/pod, log của Runner, khả năng kết nối đến GitLab và dịch vụ executor. Không in toàn bộ `config.toml` hoặc biến môi trường nếu chúng có thể chứa runner authentication token, mật khẩu hay secrets.

Nếu Runner offline do mạng, kiểm tra lần lượt phân giải DNS, truy cập URL GitLab, proxy, firewall và chứng chỉ TLS. Nếu Runner online nhưng job vẫn pending, ưu tiên xem tags, phạm vi, protected, run untagged và concurrency trước khi điều tra sâu kết nối.

## 8. Bảng đối chiếu dấu hiệu và nguyên nhân

| Dấu hiệu quan sát | Khả năng cao | Việc cần làm trước tiên |
| --- | --- | --- |
| Runner offline | Dịch vụ dừng hoặc không liên lạc được với GitLab | Kiểm tra host, service, mạng và log Runner |
| Runner online nhưng paused | Runner bị tạm dừng theo thao tác quản trị | Xác nhận lý do pause, sau đó resume nếu an toàn |
| Runner online, job có tags nhưng pending | Tags không khớp, phạm vi hoặc protected không phù hợp | So sánh tags, project scope và ref bảo vệ |
| Runner online, job không có tags nhưng pending | Runner không nhận untagged jobs | Kiểm tra tùy chọn run untagged hoặc khai báo tags cho job |
| Runner online, nhiều job cùng pending | Hết slot hoặc tài nguyên thực thi | Kiểm tra `concurrent`, `limit`, CPU/RAM và executor |
| Runner online, job pending chập chờn | Polling/long polling, request concurrency hoặc nhiều runner cạnh tranh | Xem log Runner và cấu hình polling |
| Job chuyển running rồi failed ngay | Executor không khởi tạo được hoặc thiếu tài nguyên/quyền | Đọc log job, log Runner và log executor |
| Job không xuất hiện trong pipeline | `rules` hoặc `workflow:rules` không tạo job | Kiểm tra điều kiện tạo pipeline/job |

## 9. Ví dụ cấu hình và tình huống thực tế

Giả sử project có một runner chuyên chạy Linux bằng Docker, được gắn tags `linux` và `docker`. Runner không được đánh dấu protected và được phép nhận job untagged. Cấu hình job sau sẽ yêu cầu rõ hai tags:

```yaml
stages:
  - build

build-container:
  stage: build
  tags:
    - linux
    - docker
  image: alpine:3.21
  script:
    - echo "Build on runner $CI_RUNNER_DESCRIPTION"
```

Nếu job pending, có thể kiểm tra theo ví dụ:

- Runner online, không paused, project được phép dùng runner và tags đủ: GitLab có thể giao job nếu còn slot.
- Runner online nhưng chỉ có tag `linux`: không phù hợp vì job yêu cầu cả `linux` và `docker`.
- Runner online, tags đủ nhưng bị pause: không nhận job mới cho đến khi resume.
- Runner online, tags đủ, không pause nhưng `concurrent` đã đầy: job phải chờ slot.
- Runner offline: kiểm tra dịch vụ và mạng trước khi điều chỉnh cấu hình job.

Các tình huống này cho thấy trạng thái kết nối chỉ là một phần của quyết định lập lịch. Việc job được nhận phụ thuộc đồng thời vào quyền sử dụng runner, điều kiện matching và năng lực thực thi tại thời điểm GitLab phân công.

## 10. Ghi nhớ khi vận hành

- `online`/`offline` mô tả liên lạc giữa runner và GitLab; `paused` ngăn runner nhận job mới; `pending` là trạng thái của job đang chờ.
- Runner online vẫn có thể không nhận job do sai phạm vi, thiếu tags, không nhận untagged, protected không khớp hoặc hết slot.
- Job cần tất cả tags mà nó khai báo; runner có thể có thêm tags ngoài những tags đó.
- `concurrent` và `limit` giới hạn số job đang chạy; `request_concurrency` điều khiển số yêu cầu hỏi job.
- Job không xuất hiện thường liên quan `rules`/`workflow`; job pending liên quan điều kiện phụ thuộc hoặc runner; job running rồi failed thường cần xem executor và script.
- Khi sửa lỗi, chỉ thay đổi cấu hình có nguyên nhân rõ ràng và giữ nguyên các ranh giới bảo mật của runner protected, secrets và môi trường triển khai.

Khi đọc được đúng trạng thái và lần theo các điều kiện ghép job với runner, người vận hành có thể xác định job đang chờ vì chưa đến lượt, chưa có runner phù hợp hay hạ tầng thực thi đang thiếu năng lực. Điều đó giúp khôi phục pipeline có kiểm soát và tránh thay đổi quyền runner chỉ để làm job chạy tạm thời.
