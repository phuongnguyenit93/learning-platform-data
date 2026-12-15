# Theo dõi hàng đợi, mức đồng thời và tài nguyên sử dụng của Bitbucket Pipelines Runner

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả hành trình của một Bitbucket Pipelines **step** từ lúc được tạo, chờ tài nguyên, được gán runner, chạy, cho tới khi hoàn thành hoặc thất bại.
2. Phân biệt thời gian **chờ trong hàng đợi**, thời gian **thực thi**, thời gian **chờ phê duyệt ở manual step** và thời gian **bị chặn bởi các step phụ thuộc**.
3. Hiểu mức chạy đồng thời tại ba lớp: **workspace/giới hạn dịch vụ**, **số runner instance đủ điều kiện** và **CPU/RAM/disk/network của host**.
4. Đọc trang **Pipelines**, chi tiết các step, thông tin runner và log để chẩn đoán job `Pending`, `In progress`, `Failed` hoặc chạy quá lâu.
5. Thu thập số liệu từ Bitbucket REST API và công cụ quan sát host theo chế độ **chỉ đọc**, tính các chỉ số như queue wait, execution time, throughput và tỷ lệ lỗi.
6. Xây dựng bảng giám sát và cảnh báo có phân biệt **runner offline**, **nhãn `runs-on` không khớp**, **hết slot**, **nghẽn tài nguyên** và **lỗi script/test**.
7. Thiết kế khả năng chịu tải khi dùng parallel steps, manual/scheduled/custom pipelines, self-hosted runner và các secret/permissions khác nhau.
8. Thực hành điều tra một đợt tắc hàng đợi có bằng chứng, đề xuất giải pháp và đo lại sau cải thiện mà không tự ý thay quyền hoặc thêm runner production.

Bài thuộc chương **Runner** của mô-đun **COLLABORATION_BITBUCKET**. Người học đã tổ chức workspace và repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines và webhook. Runner là nơi **thực sự thực thi bước CI/CD**. Nếu không quan sát hàng đợi và tài nguyên, cả nhóm có thể chờ CI lâu, hiểu nhầm merge checks đang lỗi hoặc vội sửa YAML trong khi nguyên nhân nằm ở runner bị offline.

> **Phạm vi:** Hướng tới **Bitbucket Cloud Pipelines**, đặc biệt các **self-hosted runners** do tổ chức quản lý. Những nhãn, menu, giới hạn, trạng thái và chỉ số có thể thay đổi theo loại runner, gói workspace, cấu hình mạng và phiên bản Bitbucket. Các repository, mốc thời gian, thống kê, tên host và SHA trong bài là **ví dụ giả định**. Không có lệnh nào trong bài tự tạo/xóa runner, dừng build hoặc thay đổi hệ thống production.

## 1. Từ commit đến runner: bước nào thật sự đang chờ?

### 1.1. Luồng thông thường

Giả sử developer mở pull request `PAY-142` ở repository `acme-lab/checkout-api`. Bitbucket Pipelines được cấu hình chạy lint và unit test để phục vụ merge checks. Hệ thống phải:

1. Xác định YAML hợp lệ tại commit/điều kiện trigger.
2. Tạo một **pipeline run** theo branch, PR, tag, custom trigger hoặc schedule.
3. Xếp những **step đủ điều kiện chạy** vào luồng cấp phát tài nguyên.
4. Chọn môi trường thực thi: **Bitbucket-hosted** hoặc **self-hosted runner** dựa trên cấu hình.
5. Với self-hosted step, tìm **runner khả dụng** có nhãn phù hợp và các điều kiện của workspace.
6. Khởi chạy script trong môi trường step; theo dõi exit status, artifacts, logs và các bước tiếp theo.
7. Cập nhật trạng thái pipeline/commit để reviewer và người vận hành có thể kiểm tra.

Không phải toàn bộ thời gian từ khi PR được mở đến khi CI xanh đều là **queue time**. Một pipeline còn có thời gian chạy script, chờ người bấm manual step, đợi các bước trước kết thúc và thời gian do service ngoài.

```mermaid
flowchart TD
    A["Push/PR/custom/schedule"] --> B["Bitbucket tạo pipeline run"]
    B --> C{"Step đã đủ điều kiện chạy?"}
    C -- "Chưa: phụ thuộc/manual" --> D["Chờ step trước hoặc người duyệt"]
    D --> C
    C -- "Có" --> E["Hàng đợi cấp phát runner"]
    E --> F{"Có runner phù hợp,<br/>online và còn slot?"}
    F -- "Không" --> E
    F -- "Có" --> G["Runner khởi chạy step"]
    G --> H["CPU/RAM/disk/network<br/>script, tests, cache"]
    H --> I["Kết quả + log + artifacts"]
    I --> J["Step tiếp theo / trạng thái run"]
```

### 1.2. Ba mốc thời gian khác nhau

| Khái niệm | Bắt đầu | Kết thúc | Câu hỏi nó trả lời |
| --- | --- | --- | --- |
| **Pipeline elapsed time** | Run được tạo | Run kết thúc | Toàn bộ quy trình kéo dài bao lâu? |
| **Eligible step queue wait** | Step sẵn sàng được cấp phát | Step thực sự bắt đầu | Có phải thiếu runner/slot phù hợp? |
| **Step execution time** | Step bắt đầu chạy | Step hoàn tất | Build/test chạy chậm hay tài nguyên nghẽn? |
| **Manual wait** | Step thủ công ở trạng thái chờ | Người có quyền tiếp tục | Có đang đợi approval chứ không phải runner? |
| **Dependency wait** | Một step chưa thể bắt đầu vì các step trước | Các điều kiện trước hoàn thành | Đây có phải thứ tự pipeline/parallel group? |

**Không lấy `pipeline.created_on` đến `pipeline.completed_on` làm queue wait.** Khoảng đó có thể chứa nhiều step, manual pause, tải dependency và thử lại. Phải có timestamp cụ thể cho thời điểm step **đủ điều kiện** và **bắt đầu chạy** mới tính queue wait chính xác; nếu API không cung cấp, ghi giá trị là **ước lượng** và nêu rõ phương pháp.

### 1.3. Điều gì khiến step chờ?

Một `Pending` có thể vì:

- Chưa có runner **đang online** mang tất cả nhãn `runs-on` yêu cầu.
- Runner đúng nhãn **đang bận** vì một step khác.
- Workspace hoặc dịch vụ đang đạt **giới hạn chạy đồng thời** hay quota hiện hành.
- Host còn runner process nhưng Docker daemon, disk, network hoặc môi trường thực thi không đáp ứng.
- Runtime chưa được cấp phát bởi dịch vụ hoặc có lỗi điều phối tạm thời.
- Pipeline/step đang chờ quan hệ phụ thuộc, hoặc là **manual step** chưa được cho tiếp tục.

Không xử lý mọi trường hợp bằng cách “tăng RAM”. Nếu runner **offline**, chỉ tăng RAM mà không đưa runner online sẽ không giải quyết hàng đợi. Nếu nhãn không khớp, tạo thêm một runner cũng vô ích nếu runner mới không có nhãn thích hợp.

## 2. Mô hình công suất: workspace, runner instance và host

### 2.1. Runner instance là gì?

**Self-hosted runner** là một instance/agent đã đăng ký trong workspace hoặc repository theo cơ chế Bitbucket Cloud hỗ trợ. Nó nhận các bước được định tuyến tới runner này và thực thi trong runtime phù hợp.

Các loại runner được Atlassian hỗ trợ tùy nền tảng gồm **Linux Docker**, **Linux Shell**, **Windows** và **macOS**. Cách cô lập, tài nguyên, cách cài đặt và labels khác nhau. Không lấy cấu hình Docker của Linux áp nguyên vẹn cho Shell, Windows hay macOS.

Về lập kế hoạch dung lượng, **một runner instance thường xử lý một pipeline step tại một thời điểm**; muốn xử lý thêm step đồng thời phải có **các runner instance phù hợp khác**, đồng thời còn đáp ứng chính sách giới hạn của workspace. Nếu nhiều runner trên cùng một host, chúng **chia sẻ tài nguyên vật lý**; số instance không tự nhân số CPU/RAM của máy.

### 2.2. Ba lớp giới hạn đồng thời

| Lớp | Ví dụ giới hạn | Dấu hiệu khi chạm giới hạn |
| --- | --- | --- |
| **Dịch vụ/Workspace** | Số step/pipeline đồng thời được phép theo loại tài khoản/gói và cơ chế Bitbucket | Nhiều step pending dù còn một số máy trống; cần xem chính sách thực tế. |
| **Eligible runner instances** | Chỉ 2 runner online có nhãn `self.hosted` + `linux` + `qa` | Tối đa khoảng 2 step yêu cầu bộ nhãn ấy đang chạy đồng thời, dù có runner nhóm khác rảnh. |
| **Host capacity** | 8 vCPU, 16 GiB RAM, disk IOPS và network hữu hạn | Runner bận, test chậm, OOM, disk full, lỗi Docker hoặc timeout. |

Số tối đa **không thể kết luận chỉ bằng việc đếm tổng runner đã đăng ký**. Ví dụ 8 runner nhưng 3 offline, 3 sai nhãn và 2 busy thì một step yêu cầu nhãn riêng có thể vẫn pending.

### 2.3. Đếm công suất phù hợp theo nhãn

Giả sử:

```text
runner-a  labels: self.hosted, linux, qa          status: ONLINE / IDLE
runner-b  labels: self.hosted, linux, qa          status: ONLINE / BUSY
runner-c  labels: self.hosted, linux, release     status: ONLINE / IDLE
runner-d  labels: self.hosted, linux, qa          status: OFFLINE
```

Step:

```yaml
pipelines:
  custom:
    qa-check:
      - step:
          name: QA on self-hosted Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - qa
          script:
            - echo "Demonstration only"
```

Step yêu cầu **tất cả nhãn** `self.hosted`, `linux`, `qa`. Trong dữ liệu ví dụ, `runner-a` có thể nhận việc ngay; `runner-b` chưa rảnh; `runner-c` không có `qa`; `runner-d` offline. Không được đếm 4 runner thành “4 slot QA”.

**Lưu ý runtime:** Nhãn mặc định phụ thuộc loại runner. Linux Docker thường dùng `self.hosted` và `linux`; Linux Shell dùng `linux.shell`. Người vận hành phải xem nhãn thực tế trong phần quản lý runners và không thay nhãn chỉ để chạy được mã không phù hợp môi trường.

### 2.4. Công thức dung lượng sơ bộ

Với một nhóm step độc lập có cùng yêu cầu nhãn:

\[
C_{\mathrm{eligible}} = \min(C_{\mathrm{workspace}},\; R_{\mathrm{idle+busy,\ online,\ matching}},\; C_{\mathrm{host\ safe}})
\]

Trong đó:

- `C_workspace`: số chạy đồng thời tối đa còn được cấp ở phạm vi tương ứng; không giả định một con số chung cho mọi gói.
- `R_online_matching`: số runner instance **online, đủ nhãn và có thể nhận loại step đó**.
- `C_host_safe`: mức đồng thời mà các host có thể chịu mà không gây OOM, disk pressure, timeout hoặc tranh chấp tài nguyên.

Đây là **mô hình lập kế hoạch**, không phải thuật toán scheduler nội bộ được Atlassian công bố. **Số runner đang bận là occupied slots**, còn số runner idle là available capacity trong nhóm matching.

### 2.5. Parallel steps làm thay đổi nhu cầu

```yaml
pipelines:
  custom:
    parallel-checks:
      - parallel:
          - step:
              name: Lint
              runs-on: [self.hosted, linux, qa]
              script:
                - echo "lint demo"
          - step:
              name: Unit tests
              runs-on: [self.hosted, linux, qa]
              script:
                - echo "test demo"
          - step:
              name: Dependency check
              runs-on: [self.hosted, linux, qa]
              script:
                - echo "scan demo"
```

Ba step **cùng có thể sẵn sàng chạy**, nhưng nếu chỉ hai runner phù hợp rảnh thì step thứ ba có thể chờ. `parallel` trong YAML **không tạo runner mới và không bảo đảm chạy đồng thời** trong điều kiện thiếu công suất.

Các lệnh `echo` ở ví dụ **không thực hiện lint, test hay scan thật**; chỉ để trình bày nhu cầu 3 slot. Khi dùng trong merge checks, thay bằng lệnh kiểm tra thật có exit status và báo cáo.

## 3. Phân biệt hàng đợi Bitbucket với hàng đợi ứng dụng của nhóm

### 3.1. “Pending” không có nghĩa runner đã chạy

Khi xem pipeline, người học dễ nhầm trạng thái:

| Trạng thái/nhãn UI thường gặp | Ý nghĩa vận hành | Điều cần xác minh |
| --- | --- | --- |
| **Pending / Queued** | Chưa bắt đầu step thực thi hoặc còn chờ cấp phát/điều kiện | Có step eligible không? Có runner matching online/idle không? |
| **In progress / Running** | Step/run đang thực thi | Run log, CPU/RAM/disk, thời lượng thực tế. |
| **Successful** | Những lệnh/steps đã thực thi báo hoàn thành thành công | Test scope có thật, revision có đúng không? |
| **Failed / Error** | Script/runtime thất bại | Log lỗi và trạng thái host/runner. |
| **Stopped / Canceled** | Run bị dừng, không còn đang chạy bình thường | Ai dừng, có bước cleanup nào bị bỏ qua? |
| **Paused / Waiting for manual step** | Chờ thao tác có quyền | Đây không phải hàng đợi vì thiếu CPU. |

Tên trạng thái cụ thể phụ thuộc UI/API/loại step và có thể được biểu diễn bằng `state.name`, `state.stage.name` hoặc `state.result.name`; kiểm tra JSON thực tế thay vì hardcode một trường.

### 3.2. Một pipeline có thể có nhiều “hàng đợi” logic

Ví dụ:

```text
09:00  PR tạo pipeline run
09:01  Step "build" bắt đầu
09:06  Step "build" kết thúc
09:06  Nhóm 3 parallel steps đủ điều kiện, 1 step chờ runner
09:12  Step cuối nhóm bắt đầu
09:19  Nhóm parallel hoàn tất
09:19  Manual approval đang chờ con người
10:05  Người có quyền tiếp tục step
10:08  Pipeline kết thúc
```

Khoảng **09:19–10:05** là **manual approval wait**, không phản ánh thiếu runner. Chỉ step cuối nhóm 09:06–09:12 là một ví dụ queue wait do cấp phát công suất. Nếu chỉ đo tổng 68 phút của pipeline rồi kết luận “CI queue chậm 68 phút” sẽ sai.

### 3.3. Khi status màu đỏ không phải do tài nguyên

Một step chạy `npm test` thất bại vì assertion lỗi dù host chỉ dùng 25% CPU và còn dư RAM. Đó là **test failure**, không phải **resource starvation**. Nếu script lỗi:

- Đọc exit status và log đầu tiên gây fail.
- Xem code/commit SHA và dữ liệu test.
- Nếu có `Out of memory`, `No space left on device`, Docker daemon error hay process bị kill, mới đi sâu phân tích tài nguyên.
- Không “sửa” test fail bằng cách nâng RAM hoặc tăng số runner.

Ngược lại, các lỗi ngắt quãng do OOM, thiếu inode, Docker daemon hoặc network overload có thể là **hạ tầng**, ngay cả khi code không đổi. Cần ghép hai nguồn bằng chứng.

## 4. Bốn chỉ số cần theo dõi trước tiên

### 4.1. Queue wait và execution duration

Nếu có timestamp phù hợp:

\[
T_{\mathrm{queue}} = t_{\mathrm{step\ started}} - t_{\mathrm{step\ eligible}}
\]

\[
T_{\mathrm{run}} = t_{\mathrm{step\ finished}} - t_{\mathrm{step\ started}}
\]

Khi API chỉ cho biết **pipeline created_on** và **pipeline started/finished**, có thể báo chỉ số ở cấp pipeline nhưng không trình bày nó như queue wait cấp step. Với manual step, cần **loại khoảng chờ con người** khỏi số liệu queue.

Mốc đo nên dùng **UTC**, chuẩn hóa millisecond/second và ghi nguồn: Bitbucket API, log scheduler, runner agent hay monitoring hệ thống.

### 4.2. Pending count và throughput

- **Pending count**: số step hoặc pipeline đủ điều kiện thực thi nhưng chưa bắt đầu tại một mốc quan sát.
- **Throughput**: số step hoặc pipeline hoàn thành trong một khoảng thời gian, ví dụ 30 runs/giờ. Chọn **đơn vị đếm** rõ ràng.
- **Running count**: số step đang chạy thực tế trong nhóm matching tại thời điểm quan sát.
- **Oldest queued age**: thời gian step eligible lâu nhất chưa được cấp phát.

Không đếm số lượng pipeline pending và số step pending như một đại lượng duy nhất. Một pipeline có 4 parallel steps có thể tạo nhiều step demand cùng lúc.

### 4.3. Utilization và saturation

Giả sử nhóm QA có 4 runner matching online. Lúc 10:00 có 3 runner busy, 1 idle:

\[
U_{\mathrm{runner}} = \frac{R_{\mathrm{busy}}}{R_{\mathrm{matching,\ online}}}
                     = \frac{3}{4} = 75\%
\]

**Runner utilization** chỉ cho biết số instance được sử dụng, **không đồng nghĩa 75% CPU host**. Có thể cả 3 runner cùng chờ network; hoặc 2 runner làm host OOM vì test cần quá nhiều RAM.

Để đánh giá saturation, kết hợp:

- Busy/online runner count.
- Số step pending và oldest queued age.
- CPU utilization/load trung bình và đỉnh.
- RAM còn khả dụng, swap, OOM kill.
- Disk free, disk I/O latency, inode và Docker storage pressure.
- Network bandwidth, DNS, lỗi/tốc độ tải dependency.

### 4.4. Tỷ lệ lỗi, chờ và độ ổn định

| Metric | Cách đo | Giá trị |
| --- | --- | --- |
| `p50/p95 queue wait` | Phân vị theo step eligible → start | Phát hiện nghẽn vào giờ cao điểm. |
| `p50/p95 execution time` | Phân vị step start → finish | Phát hiện build chạy chậm bất thường. |
| `pending count` | Snapshot số step đang chờ hợp lệ | Chỉ báo backlog tức thời. |
| `oldest queued age` | Tuổi step đợi lâu nhất | Phát hiện job bị starvation. |
| `busy runner ratio` | Busy/online matching | Tải trên pool runner. |
| `success/failure rate` | Run kết thúc thành công/thất bại trên tổng run đã kết thúc | Đánh giá chất lượng; tách lỗi ứng dụng và infrastructure. |
| `runner availability` | Thời gian online/được phép nhận step | Theo dõi mất kết nối và bảo trì. |
| `OOM/disk errors` | Sự kiện từ host/runtime | Cảnh báo thiếu tài nguyên thực. |

Các ngưỡng cảnh báo cần chọn từ **baseline thực tế**, không đặt một ngưỡng CPU 80% chung cho mọi runtime rồi mặc định là sự cố.

## 5. Quan sát Pipelines history và runner trong giao diện Bitbucket

### 5.1. Đọc một pipeline đang chờ

Giả sử PR `PAY-142` báo merge checks đang chờ trong 15 phút. Quy trình:

1. Mở đúng **workspace/repository** trên Bitbucket Cloud.
2. Vào **Pipelines** để xem danh sách run, lọc theo branch/trạng thái nếu UI hỗ trợ.
3. Chọn run tương ứng PR/commit SHA; không lấy run của nhánh `main` thay cho run PR.
4. Ghi **build number**, **pipeline UUID/link**, loại trigger, thời gian tạo và commit.
5. Mở các **step** để xác định step nào đã chạy, đang chờ, thất bại hoặc đợi manual action.
6. Với step khai báo `runs-on`, ghi **toàn bộ nhãn bắt buộc** và loại runner.
7. Xem log: có dòng khởi động container/script chưa? Có lỗi Docker, disk, network, image pull hay thiếu runner không?
8. Đối chiếu với trang quản lý **Runners** và số bước đang chạy trên pool đó.
9. Nếu đã chạy, xem log ứng dụng/test; nếu chưa chạy, ưu tiên kiểm tra runner/labels/concurrency.

**Một pipeline pending có thể có nhiều nguyên nhân.** Cần phân biệt: step đã đủ điều kiện nhưng chưa nhận runner, hay pipeline đang chờ manual step hoặc còn step phụ thuộc. Không lập tức kết luận scheduler Bitbucket bị lỗi.

### 5.2. Kiểm tra trang quản lý runner

Tùy runner được đăng ký ở **repository** hay **workspace**, vị trí quản lý thường ở **Repository settings → Pipelines → Runners** hoặc phần **Workspace settings** tương ứng. Tên menu có thể thay đổi.

Trong danh sách được phép xem, ghi:

| Thuộc tính | Cần đối chiếu |
| --- | --- |
| Runner name/UUID | Runner instance nào thực sự được đăng ký? |
| Scope | Runner chỉ cho một repository hay chia sẻ cho workspace? |
| Type/runtime | Linux Docker, Linux Shell, Windows, macOS... có khớp `runs-on`? |
| Labels | Mọi label step yêu cầu có nằm trên runner không? |
| Online/Offline | Agent còn kết nối với Bitbucket không? |
| Busy/Idle (nếu UI hiển thị) | Instance có nhận step khác không? |
| Enabled/Disabled (nếu UI hỗ trợ) | Runner có được phép nhận step không? |
| Version (nếu hiển thị) | Có đang dùng runner phiên bản được hỗ trợ? |
| Scope/owner | Nhóm nào được phép chỉnh hoặc vận hành runner? |

Không phải mọi trạng thái đều được hiển thị theo cùng một cách trong mọi bản UI; dùng log agent/monitoring host để đối chiếu khi cần.

### 5.3. Tìm step gây nghẽn theo nhãn

Giả sử có hai pool:

```text
Pool general:  self.hosted, linux          4 runner online
Pool secure:   self.hosted, linux, secure  1 runner online
```

Step trong YAML:

```yaml
- step:
    name: Internal dependency scan
    runs-on:
      - self.hosted
      - linux
      - secure
    script:
      - echo "Demo only: replace with an approved scan command"
```

Dù pool general có 4 runner idle, step này vẫn chỉ eligible với **pool secure** có label `secure`. Nếu runner secure đang busy/offline, step pending. Không nên gỡ label `secure` để cho job chạy trên runner general: có thể vô tình đưa dữ liệu/secret tới host không đủ điều kiện.

### 5.4. Mẫu nhật ký quan sát trước khi sửa

```text
UTC observed:         2026-12-15T02:20:00Z (ví dụ)
Workspace/repository: acme-lab/checkout-api
Pipeline/run:         #426 / <run-url>
Commit SHA:           <FULL_SHA>
Step name:            Integration tests
Step state:           Pending
runs-on:              self.hosted, linux, qa
Matching online:      2
Matching busy:        2
Matching idle:        0
Oldest queue age:     <OBSERVED_OR_ESTIMATED>
Host CPU/RAM/disk:    <MEASUREMENTS_WITH_TIME>
Likely cause:         Runner pool busy; cần thêm bằng chứng
Action owner:         QA CI / Platform
```

Đây là **mẫu**, không phải dữ liệu đo thật. Nếu trang UI không cho biết chính xác queue age, ghi `not directly observed` và mô tả cách ước lượng.

## 6. Đọc trạng thái qua Bitbucket Cloud REST API (read-only)

### 6.1. Khi nào nên dùng API?

Trang UI phù hợp để điều tra một run. Khi cần theo dõi:

- Nhiều repository trong workspace.
- Tốc độ tăng backlog trong giờ cao điểm.
- p50/p95 thời gian các step.
- Phân biệt job được tạo vì push, PR, schedule hoặc manual.
- Số pipeline bị pending/failed trong 15 phút gần nhất.

...thì cần dữ liệu có cấu trúc và có thể tổng hợp. Bitbucket Cloud REST API cung cấp **pipeline runs và steps**, còn các chỉ số CPU/RAM/disk host thường phải thu bằng **monitoring của host**, không chỉ REST Pipelines.

### 6.2. Các endpoint đọc cơ bản

| Tác vụ | Phương thức | Endpoint (tương đối từ `/2.0`) |
| --- | --- | --- |
| Liệt kê pipeline runs | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines` |
| Lấy một run | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}` |
| Liệt kê steps của run | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps` |
| Chi tiết một step | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}` |
| Log của step | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}/log` |

Các resource có thể được phân trang và có những trường tùy loại runtime. Dùng tài liệu **Bitbucket Cloud REST API — Pipelines** để kiểm tra schema/fields tại thời điểm phát triển, đừng dựa vào một bản JSON mẫu để kết luận API luôn có `started_on` ở mọi trạng thái.

**Quyền:** Atlassian API token cho read Pipelines thường có scope `read:pipeline:bitbucket` và phải thuộc danh tính có quyền xem repository. OAuth dùng `pipeline` cho các thao tác đọc liên quan. **Scope không tự cho quyền đọc mọi private repo**. Với Atlassian API token dạng Basic, phải dùng cách xác thực phù hợp, không ép vào Bearer.

### 6.3. Liệt kê runs bằng curl

Giả sử đã nạp **Bearer token thích hợp** vào môi trường an toàn:

```bash
export BB_WORKSPACE="acme-lab"
export BB_REPO="checkout-api"
export BB_API="https://api.bitbucket.org/2.0"
export BB_PIPELINES="${BB_API}/repositories/${BB_WORKSPACE}/${BB_REPO}/pipelines"

# BB_ACCESS_TOKEN được cung cấp từ secret manager; không hardcode.
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PIPELINES}?pagelen=20"
```

Kết quả thường là JSON có `values[]` và `next` khi có trang tiếp theo. Đừng chỉ xử lý trang đầu rồi công bố tổng số runs của repository.

Nếu có `jq`, có thể khảo sát cấu trúc:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  "${BB_PIPELINES}?pagelen=20" |
  jq '.values[] | {uuid, build_number, created_on, completed_on, state, target}'
```

Mẫu chỉ **đọc dữ liệu**, không chạy pipeline. Các trường JSON có thể tùy schema hoặc thiếu giá trị; hãy xem response thật để viết parser bền vững.

### 6.4. Đọc các steps của một run

ID có thể xuất hiện dưới dạng UUID với dấu ngoặc nhọn. Với `curl`, có thể dùng `--globoff` để tránh curl diễn giải dấu `{`/`}` như URL glob.

```bash
# Chỉ dùng UUID thật lấy từ GET; ví dụ sau giả định biến đã hợp lệ.
curl --globoff --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PIPELINES}/${PIPELINE_UUID}/steps"
```

Ghi và đối chiếu `step UUID`, tên step, `state`, timestamps nếu có, pipeline UUID, runner labels/type khi thông tin được cung cấp. Nếu muốn thống kê **queue wait chính xác**, cần xác định được thời điểm step trở nên eligible; không mặc định `created_on` của pipeline chính là mốc ấy.

### 6.5. Một collector Python chỉ đọc có kiểm soát

Đoạn sau **không tạo, xóa, rerun hay stop pipeline**. Nó đọc các trang danh sách runs và in metadata tối thiểu. Dùng Bearer access token phù hợp, môi trường Python có thư viện `requests`.

```python
import os
from urllib.parse import urlparse
import requests

workspace = "acme-lab"
repo = "checkout-api"
url = (
    "https://api.bitbucket.org/2.0"
    f"/repositories/{workspace}/{repo}/pipelines"
)
token = os.environ["BB_ACCESS_TOKEN"]
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
})

def allowed_url(value: str) -> bool:
    u = urlparse(value)
    prefix = f"/2.0/repositories/{workspace}/{repo}/pipelines"
    return (
        u.scheme == "https" and
        u.netloc == "api.bitbucket.org" and
        u.path.startswith(prefix)
    )

page_count = 0
while url and page_count < 10:
    if not allowed_url(url):
        raise RuntimeError("Unexpected next URL")
    response = session.get(url, timeout=20, allow_redirects=False)
    response.raise_for_status()
    data = response.json()

    for run in data.get("values", []):
        print({
            "uuid": run.get("uuid"),
            "build_number": run.get("build_number"),
            "created_on": run.get("created_on"),
            "state_name": (run.get("state") or {}).get("name"),
        })

    url = data.get("next")
    page_count += 1

if url:
    print("Pagination cap reached; data is incomplete")
```

**Giới hạn:** Mẫu chưa có retry/backoff cho `429`, chưa thu step-level data, chưa tính queue time và chưa tự đối chiếu host metrics. Một hệ thống production nên dùng token tối thiểu, xoay vòng bí mật, không log response nhạy cảm, xác minh URL trang tiếp và xử lý lỗi tạm thời có giới hạn.

### 6.6. Đọc API mà không vượt rate limit

Hệ thống monitoring không nên gọi API mỗi giây cho hàng trăm repo. Thay vào đó:

1. Đặt chu kỳ thu thập phù hợp, ví dụ vài phút hoặc theo yêu cầu SLO.
2. Duyệt pagination có giới hạn và chỉ chọn phạm vi/timestamps cần quan sát.
3. Tôn trọng `429`, `Retry-After` và các header rate-limit khi API cung cấp.
4. Dùng exponential backoff có jitter cho lỗi tạm thời, **không retry vô hạn**.
5. Dùng cache/correlation để không đọc log quá nhiều.
6. Không dùng token có quyền `write:pipeline:bitbucket` khi chỉ cần lấy trạng thái.
7. Ghi rõ khi dữ liệu chưa đầy đủ vì phân trang/rate limit; không báo dashboard xanh giả tạo.

## 7. Quan sát tài nguyên thật trên máy runner

### 7.1. Hai bề mặt cần quan sát

| Nguồn dữ liệu | Trả lời tốt | Không trả lời đầy đủ |
| --- | --- | --- |
| **Bitbucket UI/API** | Step nào queued/running/failed, repo/SHA/runner matching, build log | CPU/RAM/disk của máy vật lý chính xác theo thời gian. |
| **Host/VM/Container monitoring** | Tải CPU, available RAM, disk I/O, network, OOM, Docker/runtime status | PR đã đạt code review, merge checks hoặc SHA build đúng chưa. |

**Kết hợp** hai nguồn qua timestamp UTC, host ID và runner UUID/labels. Một biểu đồ CPU cao nhưng không biết nó có tương ứng run nào sẽ khó tìm nguyên nhân.

### 7.2. Linux: phép đo nhanh chỉ đọc

Trên **host runner Linux** được phép quan sát:

```bash
# Thông tin tải hệ thống
uptime

# Bộ nhớ và swap
free -h

# Dung lượng đĩa và inode
df -h
df -i

# Snapshot processes (phải lọc thông tin nhạy cảm khi báo cáo)
top -b -n 1 | head -n 25

# Thống kê Docker container một lần, nếu host dùng Docker
docker stats --no-stream

# Docker disk usage (không xóa dữ liệu)
docker system df
```

Các lệnh trên chỉ **đọc trạng thái**. Không chuyển chúng thành lệnh xóa `docker system prune -a` hay sửa services khi chưa xác minh tác động tới runner và workloads khác.

Nếu lệnh `top -b` không được hỗ trợ trên distro nhất định, dùng công cụ quan sát tương ứng; không cần quyền root cho mọi phép đo cơ bản.

### 7.3. Windows runner: PowerShell

Trên host Windows được quản trị:

```powershell
# Bộ nhớ hệ điều hành
Get-CimInstance Win32_OperatingSystem |
    Select-Object TotalVisibleMemorySize, FreePhysicalMemory

# Tổng CPU tại thời điểm lấy mẫu
Get-Counter '\Processor(_Total)\% Processor Time'

# Dung lượng các ổ đĩa
Get-CimInstance Win32_LogicalDisk |
    Select-Object DeviceID, Size, FreeSpace

# Tài nguyên của processes (CPU ở đây là thời gian CPU tích lũy)
Get-Process |
    Sort-Object CPU -Descending |
    Select-Object -First 10 ProcessName, CPU, WorkingSet64
```

Trong PowerShell, `Get-Process.CPU` là **thời gian CPU tích lũy**, **không phải tỷ lệ % CPU tức thời**. Muốn xem CPU per process theo thời gian, cần performance counters hoặc monitoring agent phù hợp.

### 7.4. macOS/Linux Shell runner

Một số runner thực thi shell trực tiếp trên host (không cô lập mỗi step trong Docker giống Linux Docker runner). Điều này có thể gây tranh chấp tài nguyên/process và rủi ro bảo mật khác.

Trên macOS có thể xem:

```bash
uptime
vm_stat
df -h
top -l 1 | head -n 25
```

Trên Linux Shell, dùng các lệnh Linux phù hợp; lưu ý quyền của runner process và những file mà step có thể truy cập trực tiếp. Không giả định shell runners hỗ trợ Docker service hoặc `image` theo cách của Linux Docker runners.

### 7.5. CPU, RAM, disk và network: đọc nguyên nhân nào?

| Tài nguyên | Dấu hiệu | Tác động tới step | Cách điều tra |
| --- | --- | --- | --- |
| **CPU** | Load cao kéo dài, CPU gần bão hòa | Test/build chậm, timeout | Đối chiếu số runner đồng thời, CPU per process/cgroup. |
| **RAM** | Available thấp, swap tăng, OOM kill | Process bị kill, container fail | Xem memory limits host/container, peak RSS và logs. |
| **Disk space** | `No space left on device` | Clone, npm install, build/container bị lỗi | `df -h`, `df -i`, Docker disk usage; cleanup có duyệt. |
| **Disk I/O** | I/O wait/latency cao, throughput đĩa đạt giới hạn | Git checkout, dependency extraction, test data chậm | iostat/storage metrics theo thời gian. |
| **Network** | DNS lỗi, pull image/package chậm | Delay khởi động, test integration timeout | Kiểm tra DNS/proxy/registry, latency và limits. |
| **Docker daemon** | Runner online nhưng container không khởi chạy | Pending/runtime error | Kiểm tra Docker service và runner logs theo quyền. |
| **Runner agent** | Offline/disconnected/restarts | Không nhận bước mới | Xem agent health, host uptime, connectivity/TLS. |

**Không suy từ một lần `free -h` rằng host luôn đủ RAM.** Nhiều lỗi OOM chỉ xuất hiện khi các runner/test chạy đồng thời vào giờ cao điểm; cần số liệu theo thời gian, có liên hệ với pipeline run.

## 8. Phân biệt runner capacity với container resource limits

### 8.1. Host đủ RAM chưa chắc step đủ RAM

Ví dụ host có 32 GiB RAM, nhưng container/step của một job bị cấu hình giới hạn thấp hơn. Step có thể OOM dù trên host vẫn còn RAM. Ngược lại, cho mỗi step giới hạn lớn cũng không làm RAM vật lý tăng; nhiều container có thể cùng tranh chấp bộ nhớ host.

Phân biệt:

- **Host memory available**: RAM hệ điều hành còn có thể cấp.
- **Runner process memory**: RAM agent/runtime và các process liên quan.
- **Step/container memory limit**: giới hạn riêng cho workload CI trong runtime.
- **Services memory**: database/cache/Docker service sidecars nếu có.
- **Peak working set/RSS**: đỉnh nhu cầu, thường đáng quan tâm hơn trung bình.

Việc sử dụng `size`, service memory hoặc các tùy chọn tài nguyên trong YAML phụ thuộc **loại runner** và khả năng được hỗ trợ. Không copy cấu hình tăng size từ Bitbucket-hosted sang Linux Shell/Windows runner mà chưa kiểm tra schema.

### 8.2. Nhiều runner trên một host không miễn phí

Giả sử host có 8 vCPU, 16 GiB RAM, và hai runner cùng loại:

```text
Runner A -> Node.js integration tests: peak 5 GiB
Runner B -> Java integration tests:  peak 7 GiB
Docker/OS/agent overhead:          khoảng 3 GiB
Total estimated peak:              khoảng 15 GiB
```

Các số **giả định** cho minh họa. Tăng từ hai lên bốn runner trên cùng host mà không tăng RAM hoặc đo concurrency có thể gây OOM, disk I/O và CPU saturation. **Thêm runner instance chỉ hữu ích khi có tài nguyên thật hoặc thêm host phù hợp.**

### 8.3. Cách tính ngân sách sơ bộ

Nếu một job có peak RAM đo được là `M_step`, overhead của host/runtime là `M_overhead` và cần chừa `M_reserve`:

\[
C_{\mathrm{RAM}} \leq
\left\lfloor \frac{M_{\mathrm{host}}-M_{\mathrm{overhead}}-M_{\mathrm{reserve}}}
{M_{\mathrm{step}}} \right\rfloor
\]

Ví dụ minh họa: host 32 GiB, overhead + reserve 8 GiB, mỗi step peak 6 GiB → theo **RAM đơn thuần** khoảng 4 step. Nhưng thực tế cần lấy **min** với CPU, disk, runner instances, limits dịch vụ và các step sidecars.

### 8.4. Container isolation và lỗi ảnh hưởng chung

Đối với Linux Docker runner, container tạo isolation ở mức runtime nhưng có thể vẫn chia sẻ:

- Docker daemon/storage trên host.
- Network bandwidth và DNS/proxy.
- CPU scheduler và memory pressure.
- Cache, registry mirrors hoặc volume theo cấu hình.

Đối với shell runner, script có thể chạy trực tiếp với quyền của runner service account, làm tăng rủi ro ảnh hưởng toàn host. Giám sát phải gắn với **security boundary**, không chỉ throughput. Không cho PR từ fork không tin cậy dùng runner có quyền truy cập mạng sản xuất.

## 9. Thiết kế dashboard cho hàng đợi và tài nguyên

### 9.1. Một dashboard tốt trả lời được câu hỏi gì?

Người vận hành không chỉ muốn nhìn một con số “runner online”. Họ cần:

1. **Có backlog không?** Bao nhiêu step đang chờ và bước chờ lâu nhất bao nhiêu?
2. **Backlog tập trung ở đâu?** Pool `qa`, `release`, Windows, macOS hay một repository?
3. **Có slot đủ điều kiện không?** Online matching runner nào đang busy/idle?
4. **Host còn chịu thêm tải không?** CPU, RAM, disk I/O/network có cận ngưỡng?
5. **Các run bắt đầu rồi có hiệu quả không?** Duration, throughput và tỷ lệ lỗi?
6. **PR/merge checks bị ảnh hưởng?** Có bao nhiêu PR đang chờ CI trên revision hiện tại?
7. **Kỳ chạy manual/scheduled có tạo đỉnh tải?** Giờ nào backlog tăng?
8. **Có dấu hiệu bảo mật hoặc ổn định bất thường?** Runner offline, script crash, OOM hoặc số lượt kích hoạt đột biến?

Một dashboard đẹp mà không nối được run với **repository, step, labels, runner và host** thường không đủ để xử lý sự cố.

### 9.2. Bảng dữ liệu tối thiểu

| Nhóm | Trường nên thu | Nguồn |
| --- | --- | --- |
| **Run** | workspace, repo, pipeline UUID/build number, trigger type, commit SHA, created/finished UTC | Bitbucket UI/API |
| **Step** | step UUID/name, state, start/end nếu có, `runs-on`, duration | Bitbucket API/log/config được phép |
| **Runner** | runner UUID/name, scope, type, labels, online/busy, version | Bitbucket runner management/agent |
| **Host** | host ID, OS, CPU, load, available RAM, swap, disk, inode, I/O, network | Host metrics |
| **Sự kiện** | OOM, Docker daemon error, disconnect, restart, rate limit | Host/runtime/runner logs |
| **Business context** | PR ID, branch, merge check pending, release environment nếu liên quan | Bitbucket PR/Pipelines và hệ thống release |

**Không đưa token hoặc raw secrets vào dashboard.** Thay vì lưu stdout đầy đủ, chỉ lưu những trường cần giám sát và link đến logs có phân quyền.

### 9.3. Metric labels và nguy cơ cardinality

Trong Prometheus/monitoring tương tự, không gắn **toàn bộ commit SHA, branch tự do, PR title hoặc pipeline UUID** làm labels cho mọi time series: giá trị thay đổi liên tục có thể tạo cardinality cao và làm hệ thống monitoring quá tải.

Gợi ý:

- Labels mức thấp: `workspace`, `runner_pool`, `runner_type`, `environment`.
- Repo/step family: phân nhóm có kiểm soát nếu số lượng hợp lý.
- Run UUID/SHA: lưu trong **log, trace hoặc bảng events** để tra cứu chi tiết, không nhất thiết gắn vào mọi metric.
- Với repository private, giới hạn ai được xem dữ liệu monitor có thể tiết lộ tên project.

### 9.4. Bảng dashboard minh họa

| Panel | Ví dụ dữ liệu giả định | Cách đọc |
| --- | --- | --- |
| Pending eligible steps (5m) | QA = 6, Release = 0 | QA đang có backlog. |
| Oldest queue age | QA = 14 phút | Có step đợi dài; cần xem labels/runner. |
| Runner matching online | QA = 3/4 | Một runner offline. |
| Runner busy | QA = 3/3 online | Pool đang hết slot. |
| Host memory available | Host A = 1.2 GiB | Rủi ro OOM nếu tăng tải. |
| p95 step execution | Tăng từ 6m lên 11m | Không chỉ chờ, job đang chạy chậm hơn. |
| Infrastructure failures | 4 OOM/giờ | Cần xem giới hạn container/host. |
| PR checks waiting | 9 PR hiện tại | Ảnh hưởng đến lead time code review. |

Tất cả số liệu trong bảng là **giả định**. Khi chưa có phép đo thực, ghi “chưa thu thập” thay vì tạo một số trông có vẻ chính xác.

### 9.5. Chọn cửa sổ thời gian

- **1–5 phút:** nhận biết runner mất kết nối hoặc backlog tăng nhanh.
- **15–60 phút:** xác định đỉnh tải do push/parallel/scheduled workflows.
- **Theo ngày/tuần:** xem xu hướng p95 queue, build duration, giờ cao điểm, nhu cầu tăng pool.
- **Theo release:** so lead time từ PR đến merge, số lần chạy lại CI do thiếu capacity.

Số liệu được tính ở các cửa sổ khác nhau không nên so ngang mà không chú thích. Ví dụ “p95 queue 5m của sáng nay” và “p95 7 ngày” là hai thứ khác nhau.

## 10. Cảnh báo và ngưỡng vận hành

### 10.1. Cảnh báo phải dựa trên tác động

Một runner host đạt CPU 95% trong 10 giây khi compile code chưa chắc là lỗi. Ngược lại, một pool `release` offline 10 phút dù CPU máy chủ chỉ 5% có thể chặn phát hành toàn nhóm.

Ưu tiên tín hiệu:

- **Không có matching runner online** cho pool quan trọng trong một khoảng đáng kể.
- **Oldest eligible queue wait** vượt ngưỡng theo SLO đội.
- **Pending count tăng liên tục** và busy ratio gần mức tối đa.
- **OOM/disk full** làm nhiều step fail hoặc runner disconnect.
- **Manual step/approval** chờ quá hạn nghiệp vụ (theo một cảnh báo **khác**, không gộp với queue capacity).
- **Schedule không tạo run** khi đến kỳ, hoặc test không có kết quả phù hợp.

### 10.2. Bộ ngưỡng minh họa để bắt đầu đo

| Tình huống | Điều kiện tham khảo | Hành động |
| --- | --- | --- |
| Runner pool mất hoàn toàn | `online_matching = 0` trong 5 phút với queue thật | Báo Platform, kiểm tra agent/network. |
| Backlog kéo dài | `oldest queue age > 10 phút` và `pending > 0` | Phân loại thiếu slot, labels hay quota. |
| Bão hòa pool | Busy/online matching gần 100% trong 15 phút **và backlog tăng** | Điều chỉnh lịch, test thời lượng, cân nhắc thêm capacity. |
| Host sắp hết disk | Dung lượng còn lại dưới ngưỡng do đội chọn, trend giảm nhanh | Điều tra cache/image/build output, lập kế hoạch dọn có kiểm soát. |
| OOM liên tiếp | Từ 2 lần OOM có bằng chứng trong khoảng quan sát | Xem peak memory/limits và job cùng thời điểm. |
| CI ảnh hưởng review | Nhiều PR đang chờ required build status quá SLO | Thông báo developer/QA, ưu tiên khôi phục pool. |

**Đây là ngưỡng học tập, không phải SLA Bitbucket hoặc ngưỡng mặc định Atlassian.** Đội phải điều chỉnh theo baseline, loại workload, giờ làm việc, thời gian build bình thường và mức rủi ro.

### 10.3. Tránh alert fatigue

- Cảnh báo theo **pool có công việc đang chờ**, không báo CPU cao đơn độc.
- Tách cảnh báo **có tác động** (PR đang bị chặn) với cảnh báo **dự báo** (disk còn ít).
- Gộp nhiều step cùng nguyên nhân thành một incident khi hợp lý.
- Có người sở hữu mỗi alert, đường dẫn runbook và điều kiện tự giải quyết.
- Không để notification tạo thêm webhook/CI trigger lặp vô hạn.
- Có suppression trong maintenance window đã đăng ký, nhưng vẫn ghi log bảo mật quan trọng.

### 10.4. Mẫu SLO có thể áp dụng

Ví dụ mục tiêu nội bộ:

> Trong giờ làm việc, **95% các step đã đủ điều kiện** của pool QA bắt đầu trong vòng **5 phút**; loại trừ **manual approval wait** và ghi rõ trường hợp thiếu telemetry.

Để đo mục tiêu ấy, cần:

1. Định nghĩa “step eligible” rõ ràng.
2. Thu thập timestamp với UTC và nguồn đáng tin.
3. Phân loại run do push, PR, custom, schedule để tránh sai lệch mẫu.
4. Có cách nhận biết thời gian chờ do manual step/dependency.
5. Phân tích theo pool/label thay vì toàn workspace trộn lẫn.
6. Khi thiếu thông tin eligibility, **không tuyên bố SLO đạt** chỉ từ thời gian tạo pipeline.

SLO được dùng để ưu tiên cải thiện, không phải lý do bỏ qua các test bảo mật nhằm giảm hàng đợi.

## 11. Tối ưu đồng thời và dung lượng theo đúng nguyên nhân

### 11.1. Thứ tự ưu tiên điều chỉnh

1. **Sửa lỗi routing**: runner offline, sai labels, runner scope, sai runtime.
2. **Loại bỏ job lặp vô ích**: double triggers, webhook retry, schedule chồng nhau.
3. **Giảm execution time đúng cách**: dependency caches an toàn, test chọn lọc, chia test phù hợp, tối ưu container image.
4. **Giãn đỉnh tải**: schedules ngoài giờ cao điểm, phân bố custom run.
5. **Đo host capacity**: CPU/RAM/disk/network, OOM, peak concurrency.
6. **Thêm runner instances hoặc hosts** khi thực sự thiếu slot và có ngân sách tài nguyên.
7. **Xem lại giới hạn workspace/gói** nếu pool còn rảnh nhưng step vẫn không được scheduler cấp phát.
8. **Đo lại** p95 queue, execution time, errors và chi phí sau thay đổi.

Không bắt đầu bằng tăng số runner vô hạn hoặc gỡ security labels.

### 11.2. Cân bằng parallelism

Giả sử một pipeline chứa:

```text
Build:            3 phút (phải hoàn tất trước test)
Unit tests A:     5 phút
Unit tests B:     5 phút
Integration:      8 phút
```

Nếu ba nhóm test cùng chạy song song và **có đủ tài nguyên**, đường găng lý tưởng sau build gần 8 phút; tổng khoảng 11 phút (bỏ qua overhead). Nếu chỉ có **1 runner**, những step có thể phải chạy lần lượt; thời gian tổng tăng, và tạo `parallel` không giúp nhiều.

Thậm chí trên host yếu, chạy 3 step nặng cùng lúc có thể khiến mỗi step chậm hơn, tăng swap và thất bại. Cần đo throughput và execution p95 sau khi đổi parallelism.

### 11.3. Nên thêm runner instance hay host mới?

| Quan sát | Điều nên cân nhắc |
| --- | --- |
| Runner matching đều busy, host CPU/RAM còn dư | Thêm runner instance trên host theo hướng dẫn tương thích và chính sách, thử nghiệm giới hạn. |
| Runner matching busy, host CPU/RAM cũng căng | Thêm **host capacity** hoặc tối ưu workload, không chỉ thêm instance. |
| Nhiều runner idle nhưng job pending | Kiểm tra **labels, scope, quota và scheduler**, không thêm runner mù. |
| Runner online nhưng Docker daemon lỗi | Sửa runtime/host, không thay runner label để che lỗi. |
| Chỉ một schedule gây spike | Đổi giờ/tần suất hoặc hạn chế chạy song song. |
| PR từ fork bị chặn bởi trust policy | Thiết kế CI không dùng secret hoặc kiểm soát trust, không bỏ policy. |

Tùy loại runner, việc cài nhiều instance trên cùng host có thể có yêu cầu khác nhau. Đừng tự tạo hai agent sử dụng cùng cấu hình/identity của một runner để “nhân đôi” công suất; đăng ký mỗi instance theo hướng dẫn Atlassian.

### 11.4. Tối ưu test mà không làm yếu merge checks

Có thể giảm thời lượng:

- Dùng lockfile/caches có key an toàn cho dependency và kiểm tra cache poisoning.
- Tách unit, integration và smoke theo nhu cầu, tránh chạy bộ test rất nặng trên mọi thay đổi không liên quan **nếu policy cho phép**.
- Chạy các test độc lập song song trên pool có đủ công suất.
- Dùng container image có sẵn toolchain thay vì cài lại toàn bộ mỗi run.
- Kiểm soát network calls trong unit test, dùng mock/fixture phù hợp.
- Giảm log quá lớn hoặc artifact dư thừa nhưng **không xóa bằng chứng cần audit**.
- Theo dõi test flakiness thay vì rerun vô hạn cho tới khi xanh.

**Không** thay `npm test` bằng `echo "pass"` hoặc tắt security scans để dashboard CI xanh hơn. Merge checks phải phản ánh công việc kiểm thử thực.

### 11.5. Schedules và custom pipelines là nguồn tải đáng kể

Một lịch chạy hourly có thể tiêu tốn 24 runs/ngày ngay cả khi repo không có commit mới. Nếu các job kéo dài hoặc dùng runner `secure` hiếm, chúng có thể làm chậm PR review.

Đề xuất:

1. Gán owner rõ cho mọi schedule.
2. Chọn khung giờ không trùng đỉnh test PR nếu không cần.
3. Giảm tần suất những tác vụ ít giá trị hoặc chia workload.
4. Thiết lập idempotency với job có side effect.
5. Theo dõi run **Scheduled** tách khỏi run **PR/Push** khi phân tích tải.
6. Dừng/xóa lịch không còn dùng theo phê duyệt, không tự xóa lịch production.

## 12. Security: giám sát runner không làm lộ dữ liệu

### 12.1. Những dữ liệu có thể nhạy cảm

- `Authorization` headers, API token, SSH private keys và webhook secrets.
- Repository URL private, branch name nội bộ, PR descriptions và logs chứa dữ liệu khách hàng.
- Output shell có chứa biến môi trường, command line arguments hoặc đường dẫn bí mật.
- Artifacts với test fixtures/dumps/log production.
- Runner hostnames, IP nội bộ, network routes và danh sách processes của hệ thống.

Dashboard cho mọi developer không nên tự động phát tán **full logs và environment variables** của tất cả runner.

### 12.2. Nguyên tắc phân quyền

| Vai trò | Quyền cần thiết |
| --- | --- |
| Developer | Xem kết quả build/PR của repo có quyền, không mặc định sửa runner. |
| QA/Release | Xem trạng thái run, test reports và yêu cầu rerun theo policy. |
| Platform/SRE | Xem runner pool/host metrics, điều tra capacity, quản lý agent theo quyền. |
| Security | Đánh giá runner trust boundary, secrets, incident và audit. |
| CI service identity | Token chỉ đọc Pipelines nếu làm collector; quyền ghi chỉ khi thực sự cần tạo/stop job. |

Không dùng một token administrator chung cho mọi dashboard. Phân quyền theo repository, workspace và host monitoring, có xoay vòng, expiry, audit và thu hồi.

### 12.3. Runner host là ranh giới tin cậy

Trên self-hosted runner, code từ repository có thể chạy các lệnh do developer sửa. Nếu runner có quyền mạng tới production hoặc giữ secrets:

- PR từ fork/chưa được tin cậy **không** tự được chạy trên pool nhạy cảm.
- Repository/branch cần code review và branch restrictions hợp lý.
- Token/credentials nên tách theo môi trường; chỉ cấp vào step được phép.
- Containers/runner cần cập nhật bảo mật và cô lập filesystem/network theo loại runner.
- Không gắn secret vào log/dashboard để debug job pending.
- Khi nghi compromised runner, thực hiện **incident response**, không chỉ restart agent rồi tuyên bố khôi phục.

### 12.4. Thu metrics và logs an toàn

- **Read-only collectors** cho các status và host metrics là mặc định.
- Bảo vệ transport bằng HTTPS/TLS, xác thực người đọc monitoring.
- Redact secret/PII trước khi lưu log chia sẻ.
- Có retention policy phù hợp và giới hạn cardinality.
- Audit hành động stop/restart/remove runner hoặc sửa labels.
- Không để metrics endpoint công khai trên Internet nếu có thông tin hạ tầng nội bộ.
- Với API collector, allowlist host `api.bitbucket.org` và kiểm soát redirect để không gửi Bearer token tới host không tin cậy.

## 13. Case study: tám bước kiểm thử chờ hai runner QA

### 13.1. Bối cảnh

Nhóm Commerce có workspace `acme-lab` với repository `checkout-api` và `catalog-api`. Những PR trong hai repo đều cần unit tests trên pool có labels:

```yaml
runs-on:
  - self.hosted
  - linux
  - qa
```

Pool có **hai runner online** tương ứng `qa-runner-1` và `qa-runner-2`. Vào lúc 09:00, tám step kiểm thử độc lập đủ điều kiện chạy gần như đồng thời. Mỗi step cần khoảng **6 phút thực thi** trong môi trường giả định.

**Giả định rõ để tính:** Không có giới hạn workspace thấp hơn, không có chậm khởi tạo, mỗi runner xử lý một step tại một thời điểm, không có script failure và không có competing workloads ngoài tám step. Mô hình này chỉ dùng để học, không mô tả scheduler chính xác của một tài khoản thật.

### 13.2. Tính queue wait

Nếu scheduler cấp phát lần lượt theo từng nhóm hai step:

| Step | Eligible lúc | Bắt đầu | Hoàn thành | Queue wait | Execution |
| --- | --- | --- | --- | --- | --- |
| A | 09:00 | 09:00 | 09:06 | 0 phút | 6 phút |
| B | 09:00 | 09:00 | 09:06 | 0 phút | 6 phút |
| C | 09:00 | 09:06 | 09:12 | 6 phút | 6 phút |
| D | 09:00 | 09:06 | 09:12 | 6 phút | 6 phút |
| E | 09:00 | 09:12 | 09:18 | 12 phút | 6 phút |
| F | 09:00 | 09:12 | 09:18 | 12 phút | 6 phút |
| G | 09:00 | 09:18 | 09:24 | 18 phút | 6 phút |
| H | 09:00 | 09:18 | 09:24 | 18 phút | 6 phút |

Tập queue wait theo phút là:

```text
[0, 0, 6, 6, 12, 12, 18, 18]
```

Với **nearest-rank percentile**, p95 của chỉ tám mẫu là **18 phút**. Đây là một tập quá nhỏ để kết luận SLO tuần, nhưng giúp thấy vì sao thời gian test riêng từng step vẫn 6 phút mà người cuối cùng có thể mất **24 phút từ lúc đủ điều kiện đến lúc nhận kết quả**.

### 13.3. Phân tích bằng bằng chứng

Người vận hành kiểm tra:

1. Trong Pipelines history, tám step có cùng bộ labels `qa`.
2. Hai runner matching đều online; trong lúc backlog, **busy ratio gần 100%**.
3. Host metrics cho thấy CPU trung bình 45%, RAM còn dư 8 GiB, disk I/O ổn định (**số giả định**).
4. Log step không có lỗi OOM/disk và execution time giữ quanh 6 phút.
5. Có backlog vì số **eligible runner slots**, chưa có chứng cứ nghẽn CPU.

**Giả thuyết hợp lý:** Thiếu runner instances phù hợp ở khung cao điểm. Nhưng cần kiểm tra **workspace concurrency limit** trước khi thêm runner.

### 13.4. Thử cải thiện có kiểm soát

Giả sử Platform thử nghiệm **runner instance thứ ba** trên host có đủ tài nguyên và mọi giới hạn dịch vụ cho phép:

```text
Lúc 09:00: A, B, C bắt đầu
Lúc 09:06: D, E, F bắt đầu
Lúc 09:12: G, H bắt đầu
Lúc 09:18: Tất cả hoàn thành
```

Queue wait sẽ là:

```text
[0, 0, 0, 6, 6, 6, 12, 12]
```

Theo nearest-rank, p95 trên tám mẫu **giảm từ 18 xuống 12 phút**, còn total completion time giảm từ 24 xuống 18 phút, nếu mọi giả định giữ nguyên.

**Không triển khai dựa trên tính toán đơn thuần**: ba runner có thể làm host bị thiếu RAM, tăng execution time hoặc gặp workspace limit. Đội phải chạy canary, đo peak CPU/RAM/disk và so throughput/failure rate trước–sau.

### 13.5. Kịch bản khác: nguyên nhân không nằm ở số runner

Nếu kiểm tra cho thấy:

```text
Runner A: ONLINE / IDLE / labels: self.hosted, linux
Runner B: ONLINE / IDLE / labels: self.hosted, linux
Step yêu cầu: self.hosted, linux, qa
```

...thì cả hai **không matching label `qa`**. Bài toán không phải thiếu slot “2 runner đang busy”. Cần cấu hình/routing đúng **theo chính sách**: kiểm tra runner đã được đăng ký đúng pool hay step yêu cầu sai label, không đơn giản gỡ `qa` khi label ấy biểu diễn trust boundary.

Nếu matching runner online và idle nhưng step vẫn pending, hãy xem workspace concurrency, scheduler status, scope, type/runtime và lỗi điều phối. **Không quy mọi pending về CPU hoặc RAM.**

### 13.6. Tác động lên code review

Một PR có thể bị merge checks chặn vì required pipeline vẫn pending. Khi team mất 20 phút chờ CI, developer dễ bấm rerun nhiều lần, tạo thêm backlog. Thay vì:

- Chặn/cho phép merge trái quy định.
- Xóa required check.
- Dùng kết quả xanh của SHA cũ.
- Chạy pipeline khác không cùng test scope rồi tuyên bố tương đương.

...người quản trị nên **công bố incident và thời gian chờ thực tế**, điều tra pool runner, giảm triggers lặp, điều phối tải, sau đó xác minh required check **trên revision PR hiện tại**.

## 14. Runbook xử lý hàng đợi bất thường

### 14.1. Bước 1 — Xác định phạm vi ảnh hưởng

Ghi những thông tin **không nhạy cảm**:

```text
Observed UTC time: <TIMESTAMP>
Workspace/repository: <NAME_OR_INTERNAL_ID>
Affected PR/branch: <ID_AND_SAFE_NAME>
Pipeline UUID/build: <RUN_ID>
Commit SHA: <REVISION>
Step: <STEP_NAME_AND_ID>
Requested labels: <RUNS_ON>
Status and duration: <OBSERVED>
Affected users: <NUMBER_OR_TEAM>
```

Hỏi:

- Chỉ một step bị pending hay mọi PR cùng pool?
- Bị từ lúc nào? Có trùng lịch test hoặc release window không?
- Cần khôi phục **merge checks** hoặc production release nào theo độ ưu tiên?
- Run đã bắt đầu mà chậm, hay chưa có step nào chạy?

### 14.2. Bước 2 — Phân loại nhanh bằng cây quyết định

```mermaid
flowchart TD
    A["Step/pipeline chậm"] --> B{"Đã bắt đầu chạy?"}
    B -- "Chưa" --> C{"Đang chờ manual<br/>hoặc step trước?"}
    C -- "Có" --> D["Xác định approval/dependency<br/>không gọi là queue capacity"]
    C -- "Không" --> E{"Matching runner<br/>online?"}
    E -- "Không" --> F["Agent offline/label/scope<br/>runtime sai"]
    E -- "Có" --> G{"Có runner idle<br/>và quota còn?"}
    G -- "Không" --> H["Thiếu slot/quota<br/>đo backlog và concurrency"]
    G -- "Có" --> I["Xem scheduler/runtime,<br/>logs và hỗ trợ"]
    B -- "Rồi" --> J{"Có OOM/disk/network<br/>hoặc CPU cao?"}
    J -- "Có" --> K["Host/container bottleneck<br/>đo theo run timestamp"]
    J -- "Không" --> L["Test/script/service ngoài<br/>xem log và code revision"]
```

Đây là cách **ưu tiên câu hỏi**, không phải chẩn đoán tự động có thể khẳng định mọi nguyên nhân.

### 14.3. Bước 3 — Kiểm tra runner offline

Nếu `matching_online = 0`:

1. Kiểm tra runner được đăng ký trong đúng workspace/repo.
2. Kiểm tra runner service/agent vẫn sống và kết nối được Bitbucket.
3. Kiểm tra network, DNS, TLS, proxy và firewall theo tài liệu runner.
4. Xem host disk/RAM và Docker daemon nếu loại runner phụ thuộc Docker.
5. Xác minh version agent được hỗ trợ và có lỗi auth/config không.
6. Chỉ owner có quyền mới restart/update runner theo runbook và lịch bảo trì.
7. Khi runner online lại, xác minh một **step sandbox** được nhận và hoàn thành.

Không đổi runner credential hoặc mở firewall rộng toàn Internet chỉ để thử “cho chạy được”.

### 14.4. Bước 4 — Kiểm tra nhãn và scope

Nếu step yêu cầu `runs-on: [self.hosted, linux, secure]`:

- Runner có đúng **cả ba nhãn** không?
- Loại runner có tương thích với step (Linux Docker vs Linux Shell) không?
- Runner đăng ký ở repository/workspace mà pipeline thực sự có thể sử dụng không?
- Runner bị Disabled hoặc nằm trong maintenance window không?
- Có policy security phân tách `secure` với `general` không?

Nếu sai, sửa cấu hình **qua PR/approved admin change**, giữ trust boundary; không tự gỡ `secure` để chuyển workload nhạy cảm sang pool công khai.

### 14.5. Bước 5 — Kiểm tra slot và quota

Nếu runner đúng nhãn online nhưng busy:

1. Đếm eligible runner instances đang online.
2. Đếm busy/idle ở cùng thời điểm.
3. Đếm pending steps và thời gian step lâu nhất chờ.
4. Xem run nào đang giữ slot lâu bất thường; kiểm tra logs thay vì stop bừa.
5. Xem có schedule/custom/manual jobs chồng lên cao điểm không.
6. Kiểm tra workspace/gói giới hạn concurrent steps và năng lực host.
7. Cân nhắc giãn lịch, giảm job trùng, tối ưu thời lượng hoặc bổ sung capacity theo quyền.

Nếu runner idle mà step vẫn pending, quay lại kiểm tra scope/labels/limits/scheduler; không suy “runner busy”.

### 14.6. Bước 6 — Kiểm tra lỗi thực thi và host

Nếu step đã chạy nhưng chậm hoặc failed:

- Xem lệnh đầu tiên gây lỗi.
- Kiểm tra `OOMKilled`/SIGKILL, memory pressure, swap.
- Kiểm tra disk free, inodes và Docker image/cache buildup.
- Kiểm tra CPU/load/IOWait và thời điểm các runner khác đồng thời tăng tải.
- Kiểm tra network timeout/registry unavailable/DNS.
- Kiểm tra môi trường test: database sandbox, test fixture, dependency lockfile.
- Phân biệt **lỗi logic ứng dụng** với **hạ tầng**; ghi evidence.

### 14.7. Bước 7 — Khôi phục có kiểm soát

Lựa chọn theo nguyên nhân:

| Nguyên nhân | Hành động khắc phục có kiểm soát | Điều không nên làm |
| --- | --- | --- |
| Agent offline | Khôi phục service/host/network, kiểm thử sandbox | Dùng token của người khác hoặc thay policy bảo mật. |
| Label mismatch | Sửa routing/runner registration theo quyền | Gỡ security label tùy tiện. |
| Pool bão hòa | Tối ưu step/giãn lịch/thêm capacity sau đo | Stop tất cả run hoặc tăng instances không đủ RAM. |
| Disk full | Điều tra và dọn theo runbook có phê duyệt | Chạy `docker system prune -a --volumes` tùy tiện trên host dùng chung. |
| OOM | Đo peak RAM, điều chỉnh concurrency/limits | Giấu lỗi bằng retry không giới hạn. |
| Test failure | Sửa code, test data, dependency | Gỡ required test/merge checks. |
| Service ngoài lỗi | Tách downtime/timeout và retry có giới hạn | Tăng runner khi bottleneck là API ngoài. |

### 14.8. Bước 8 — Hậu kiểm sau sự cố

Ghi:

1. Thời gian bắt đầu/kết thúc sự cố theo UTC.
2. Phạm vi repository/PR/runner pools bị ảnh hưởng.
3. Root cause có bằng chứng (không chỉ phỏng đoán).
4. Thao tác đã làm, người phê duyệt và thay đổi config/host.
5. Các chỉ số trước–sau: queue p95, step duration, oldest age, OOM count.
6. Bằng chứng PR build lại trên SHA hiện tại và merge checks đúng.
7. Hành động phòng ngừa có owner và ngày kiểm tra lại.

Không tuyên bố khắc phục nếu chỉ thấy **một runner online** mà tất cả required jobs vẫn pending.

## 15. Bài thực hành: giám sát runner sandbox ở chế độ chỉ đọc

**Điều kiện lab:** Một repository Bitbucket Cloud sandbox `devops-lab/runner-practice` đã có Pipelines. Có thể dùng hai runner mô phỏng hoặc chỉ quan sát runner do giảng viên cung cấp. **Không yêu cầu** người học đăng ký runner mới, chạy lệnh đòi quyền admin, sửa firewall hoặc tạo workload nặng trên máy dùng chung.

### Phần A — Đọc YAML và nhãn

Giảng viên cung cấp:

```yaml
image: alpine:3.20

pipelines:
  custom:
    runner-observation:
      - step:
          name: Sandbox observation
          runs-on:
            - self.hosted
            - linux
            - training
          script:
            - echo "Sandbox runner exercise"
            - echo "Commit is $BITBUCKET_COMMIT"
```

1. Xác định tên custom pipeline.
2. Ghi chính xác các labels của step.
3. Tìm trong runner inventory xem runner nào **đủ cả ba labels**.
4. Đếm số runner online, busy và idle (nếu thông tin có).
5. Nếu không có runner matching, giải thích tại sao step không thể chạy ngay.
6. Chỉ khi được giảng viên cho phép, chạy custom pipeline và xem log; không chạy các phép stress test.

### Phần B — Quan sát một run

1. Mở Pipelines history của sandbox.
2. Chọn run cụ thể và ghi build number, UUID, branch, SHA.
3. Ghi loại trigger và các step trong run.
4. Ghi trạng thái từng step, thời điểm bắt đầu/kết thúc nếu có.
5. Xác định step nào đang chạy, đã fail, pending hoặc chờ manual action.
6. Nếu chỉ có timestamp run tạo/kết thúc, **không coi khoảng đó là queue wait cấp step**.
7. Mở log có quyền, ghi dấu hiệu runtime (script exit, image pull, OOM...), **loại bỏ secrets**.

### Phần C — Thu metrics host chỉ đọc

Với host Linux do lab chỉ định, có thể chạy:

```bash
date -u
uptime
free -h
df -h
df -i
docker stats --no-stream
docker system df
```

Nếu không có quyền SSH/host, dùng **ảnh chụp metrics đã được giảng viên cung cấp** và ghi rõ dữ liệu mô phỏng. Không đoán host RAM từ trạng thái `Successful`.

### Phần D — Tính bằng tay hàng đợi và throughput

Giảng viên cung cấp bảng tám step ở **case study phần 13**. Học viên:

1. Tính queue wait = start − eligible cho từng step.
2. Tính duration = finish − start.
3. Tính p50/p95 theo quy tắc phân vị thống nhất.
4. Giải thích vì sao pending tăng dù CPU host còn rảnh.
5. Tính lại nếu có ba runner instances đủ capacity.
6. Nêu rủi ro khi thêm instance nhưng không tăng RAM host.

### Phần E — Chẩn đoán một incident giả định

Nhận dữ liệu:

```text
09:00 - 4 QA steps đủ điều kiện, labels: self.hosted, linux, qa
09:05 - 4 steps vẫn pending
Pool QA: 2 runner đã đăng ký, cả hai OFFLINE
Pool General: 6 runner ONLINE/IDLE, labels: self.hosted, linux
Host QA: CPU 8%, RAM còn 11 GiB, agent disconnect
```

Học viên trả lời:

- Đây có phải **CPU saturation** không?
- Vì sao 6 runner general idle không chạy step QA?
- Bằng chứng nào cho thấy nguyên nhân gần nhất là **offline/label mismatch**?
- Ai được quyền khôi phục runner?
- Sau khi agent online, cần xác minh bằng step/run nào?
- Vì sao không bỏ `qa` label để bypass?

### Phần F — Viết đề xuất cải thiện

Soạn một kế hoạch tối đa một trang:

- Hiện tượng và mức ảnh hưởng đến pull request/merge checks.
- Metric và nguồn dữ liệu sử dụng.
- Phân loại root cause và điểm chưa được xác minh.
- Một giải pháp ưu tiên ít thay đổi nhất.
- Rủi ro bảo mật, chi phí và ai phải phê duyệt.
- Cách đo trước–sau.
- Kế hoạch rollback hoặc khôi phục nếu cải thiện không hiệu quả.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Trạng thái** | Phân biệt eligible queue, running, manual wait và dependency wait. |
| **Nhãn** | Đếm đúng matching/online/busy runner theo `runs-on`. |
| **Đồng thời** | Hiểu giới hạn workspace, runner instance và host tài nguyên. |
| **Chỉ số** | Tính queue wait, duration, p50/p95 và nhận diện dữ liệu ước lượng. |
| **Quan sát** | Ghi run ID/SHA, step status, log và host metrics có timestamp. |
| **Phân loại lỗi** | Không nhầm OOM/CPU với nhãn sai, runner offline hoặc test failure. |
| **Bảo mật** | Không chia sẻ secrets, không bypass security labels hoặc quyền admin. |
| **Cải thiện** | Có đề xuất dựa trên bằng chứng, owner và kế hoạch đo lại. |
| **Trung thực** | Ghi rõ dữ liệu mô phỏng hoặc chưa quan sát thay vì báo kết quả thật giả tạo. |

## 16. Checklist cho người vận hành runner

### 16.1. Trước khi mở rộng công suất

- [ ] Đã xác định đúng repository, PR, commit SHA và step đang chờ?
- [ ] Step có thực sự **eligible** hay đang chờ manual approval/dependency?
- [ ] Có danh sách runner theo **scope, type, labels** không?
- [ ] Bao nhiêu runner matching online/busy/idle ở thời điểm quan sát?
- [ ] Runner nào offline, disconnected hoặc disabled?
- [ ] Workspace còn quyền/quota/concurrency theo gói hiện hành không?
- [ ] Host có số liệu **peak** CPU/RAM/disk/network cùng khoảng thời gian?
- [ ] Có lỗi Docker/agent, OOM, disk full hoặc external service không?
- [ ] Có run trùng vì push + schedule, webhook retry hoặc người dùng bấm rerun liên tiếp?
- [ ] Đã kiểm tra việc tăng parallel steps có thật sự giảm wall-clock time không?
- [ ] Nếu thêm runner instance, host còn năng lực và quota thật không?
- [ ] Có owner, phê duyệt và kế hoạch rollback cho thay đổi capacity không?

### 16.2. Khi theo dõi lịch và giờ cao điểm

- [ ] Có baseline p50/p95 eligible queue wait cho từng pool/loại workload?
- [ ] Dashboard phân biệt pipeline runs với **steps**?
- [ ] Có metric `pending count` và `oldest queued age`?
- [ ] Có phân biệt **scheduled/manual/PR/push triggers** khi đếm tải?
- [ ] Có ghi UTC, nguồn timestamp và cách đo queue eligibility?
- [ ] Dữ liệu thiếu hoặc ước lượng đã được đánh dấu rõ?
- [ ] Có alert khi matching pool offline hoặc queue vượt SLO?
- [ ] Alert có owner và runbook, không gửi tràn lan không cần thiết?
- [ ] Có kế hoạch xử lý schedule chạy chồng nhiều giờ?
- [ ] Test flakiness và lỗi mạng ngoài đã được tách khỏi lỗi runner?

### 16.3. Khi xử lý một incident

- [ ] Không bypass branch restrictions, reviewer hoặc merge checks để bỏ qua CI?
- [ ] Không cho code từ fork không tin cậy chạy trên secure runner?
- [ ] Không mở rộng quyền token/SSH/firewall chỉ để chữa một job pending?
- [ ] Không xóa Docker images/volumes hoặc artifacts trên host chung thiếu phê duyệt?
- [ ] Không dán secrets/PII/raw runtime env vào ticket hoặc dashboard?
- [ ] Có snapshot run/runner/host metrics trước khi thay đổi?
- [ ] Biện pháp khôi phục đúng nguyên nhân (labels, offline, quota, OOM, script)?
- [ ] Sau khi khôi phục, đã quan sát **step thực sự hoàn thành**?
- [ ] PR/build status sau khắc phục gắn **SHA hiện tại**, không phải một run cũ?
- [ ] Có root cause, số liệu trước–sau và owner cho việc ngăn tái diễn?

## 17. Câu hỏi tự kiểm tra

**1. Runner và pipeline step khác nhau như thế nào?**  
Step là đơn vị công việc CI cần thực thi; runner là agent/runtime đủ điều kiện nhận và chạy step, không phải mỗi repository có đúng một runner cố định.

**2. Một runner instance có thực thi vô số step cùng lúc không?**  
Không. Khi lập kế hoạch, một instance xử lý một step tại một thời điểm; nhiều step đồng thời cần các instances matching và tài nguyên host đủ.

**3. Vì sao số runner đã đăng ký không bằng số slot khả dụng?**  
Vì một số runner offline, disabled, bận, sai scope/type/labels hoặc host/workspace không còn capacity.

**4. `runs-on` được so khớp theo một hay tất cả labels?**  
Step cần runner đủ **tất cả nhãn** được yêu cầu theo loại runtime tương ứng.

**5. Nếu runner general idle mà step cần `qa` vẫn pending, cần kiểm tra gì?**  
Runner general có đủ nhãn `qa` không, scope/type có phù hợp không; không tự gỡ label nhạy cảm.

**6. `Pending` có luôn nghĩa thiếu CPU/RAM không?**  
Không. Có thể runner offline, sai labels, hết slot/quota, chờ runtime hoặc pipeline đang ở tình trạng khác.

**7. Thời gian từ pipeline created đến completed có phải queue wait?**  
Không. Nó chứa thời gian chạy, manual wait và dependencies; queue wait đúng cần mốc **step eligible → step started**.

**8. Manual step chờ 40 phút có làm queue capacity xấu đi không?**  
Không nên tính 40 phút đó là chờ cấp phát runner; nó là thời gian chờ con người/quy trình.

**9. Runner utilization 100% có chứng minh CPU 100% không?**  
Không. Busy runner có thể đang chờ network hoặc I/O, CPU host vẫn thấp.

**10. Vì sao có thể OOM khi host còn RAM trống?**  
Step/container có **memory limit riêng**, hoặc peak usage và các giới hạn cgroup/runtime khác với tổng host RAM.

**11. Đặt `parallel` cho ba step có bảo đảm cả ba chạy cùng lúc không?**  
Không. Cần đủ runner slots, capacity workspace và CPU/RAM/disk/network.

**12. Làm sao đo p95 queue wait?**  
Lấy tập wait từ mốc eligible → started cho các step đúng phạm vi, chọn quy tắc percentile thống nhất, loại manual wait và ghi nguồn/timestamp.

**13. Vì sao không đếm `commits` hoặc PR IDs thay cho pending steps?**  
Một commit/PR có thể tạo nhiều runs và parallel steps; số đối tượng Git không tương đương số step yêu cầu runner.

**14. Khi pool matching có 0 runner online, cần ưu tiên kiểm tra gì?**  
Registration/scope, trạng thái agent, host/network/TLS/Docker và labels, thay vì tăng parallelism trong YAML.

**15. Khi matching runners đều busy nhưng host còn dư CPU/RAM, giải pháp gì đáng thử?**  
Sau khi xác minh workspace quota, có thể thử thêm runner instance theo hướng dẫn và đo lại; không kết luận chắc chắn trước canary.

**16. Vì sao thêm bốn instances trên một host 16 GiB có thể làm CI chậm hơn?**  
Các workloads chia sẻ RAM/CPU/disk, gây swap, OOM hoặc I/O saturation dù số slots tăng.

**17. API nào cho biết danh sách pipeline runs và steps?**  
Cloud REST `GET /2.0/repositories/{workspace}/{repo_slug}/pipelines` và endpoint steps của từng `pipeline_uuid`, theo quyền đọc phù hợp.

**18. API Pipelines có tự cung cấp CPU/RAM của host runner không?**  
Không nên giả định vậy; thường phải lấy host/container metrics từ monitoring hệ điều hành và ghép với metadata run.

**19. Vì sao collector chỉ đọc cần validate URL `next`?**  
Để tránh gửi token khi phân trang/redirect tới host không đáng tin; giới hạn đúng API host/path.

**20. Khi step fail vì một unit test assertion, tăng RAM có phải giải pháp mặc định không?**  
Không. Cần đọc log và sửa test/code/data; chỉ điều tra RAM khi có chứng cứ liên quan.

**21. Vì sao một lịch hourly có thể làm backlog PR tăng dù không có push mới?**  
Schedule vẫn tạo runs theo thời gian và tranh slot/CPU với PR jobs; cần xem giờ cao điểm và tải tương ứng.

**22. Vì sao không nên chạy `docker system prune -a --volumes` để chữa disk full tức thì?**  
Lệnh có thể xóa images, caches và volumes mà workloads khác đang cần; cần runbook, backup/đánh giá tác động và phê duyệt.

**23. Nếu pipeline báo Successful, có chắc merge checks và reviewer approvals đã đạt không?**  
Không. Cần xem **revision PR hiện tại**, các required checks, review status và branch restrictions.

**24. Runner online lại có nghĩa incident đã giải quyết chưa?**  
Chưa đủ. Phải quan sát step matching được cấp phát, chạy và tạo kết quả đúng, rồi kiểm tra backlog giảm.

**25. Vì sao không dùng một token admin chung để giám sát mọi runner?**  
Vì collector chỉ cần scope đọc; token admin tăng blast radius và rủi ro lộ bí mật, trái nguyên tắc least privilege.

**26. Khi nào cần xem xét thêm host thay vì chỉ thêm runner instance?**  
Khi host CPU/RAM/disk/network đã bão hòa, peak usage cao hoặc test đồng thời gây OOM, tăng instance cùng host có thể phản tác dụng.

**27. Trong bảng tám step phần case study, p95 queue wait theo nearest-rank là bao nhiêu?**  
**18 phút** với hai runner giả định; khi thử ba runner và các giả định giữ nguyên, **12 phút**.

**28. Khi có dữ liệu không đủ để tách queue wait khỏi dependency wait, nên báo gì?**  
Báo **không đo chính xác được** hoặc ghi ước lượng và phương pháp, không công bố queue SLO đạt dựa trên khoảng thời gian sai.

## Tài liệu tham khảo

1. [Runners — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — Tổng quan về self-hosted runners, loại runtime, đăng ký/phạm vi và hoạt động.
2. [Runners troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/) — Phân tích runner offline, lỗi kết nối, labels, Docker và tình trạng chờ.
3. [Bitbucket Pipelines configuration reference — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — `runs-on`, `parallel`, `step`, runtime, services và các giới hạn cấu hình.
4. [Step options — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — Điều kiện thực thi steps, manual trigger, artifact, timeout và resource options.
5. [View your pipeline — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/) — Pipelines history, trạng thái, log, test results và thông tin run.
6. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — API đọc pipeline runs/steps/logs và các thao tác liên quan.
7. [Pipeline start conditions — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `default`, `branches`, `pull-requests`, `custom` và trigger rules.
8. [Scheduled and manually triggered pipelines — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/) — Manual, custom và scheduled runs; tình huống tải phát sinh theo thời gian.
9. [Variables and secrets — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Quản trị variables và secret scopes, kiểm soát rủi ro dữ liệu trong CI.
10. [Suggest or require checks before a merge — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks khi build pending/failed, mối liên hệ với code review.

## Tóm tắt

Theo dõi Bitbucket Pipelines Runner phải xem **đúng lớp nguyên nhân**. Một step `Pending` có thể đang chờ **runner đủ nhãn và còn slot**, bị giới hạn ở **workspace**, thiếu **capacity host**, hoặc thực ra đang chờ **step trước/manual approval**. Cần tách **queue wait** khỏi **execution time**, đo số **matching/online/busy runners**, backlog, p95, CPU/RAM/disk/network và trạng thái agent. Bitbucket UI/API cung cấp thông tin pipeline/step/run; host monitoring cung cấp sức khỏe tài nguyên thực tế. Khi backlog tăng, hãy **xác minh scope/labels và trạng thái online trước**, đo quota và tài nguyên rồi mới quyết định điều chỉnh schedules, parallelism hoặc bổ sung runner/host. Mọi tối ưu phải giữ **code review, merge checks, secrets, runner trust boundary và revision SHA**; không bỏ kiểm tra bắt buộc chỉ để giảm thời gian chờ. Một quy trình đo lường, cảnh báo và hậu kiểm có bằng chứng giúp đội ngũ cộng tác DevOps trên Bitbucket **giảm thời gian đợi CI mà vẫn an toàn và dễ truy vết**.




