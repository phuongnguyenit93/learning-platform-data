# Gán nhãn và định tuyến step bằng runs-on

## 1. Mục tiêu bài học và tình huống thực tế

Trong một repository dùng **Bitbucket Cloud**, nhóm có thể muốn chạy unit test trên máy của Atlassian, chạy integration test cần truy cập hệ thống nội bộ trên **Linux Docker self-hosted runner**, biên dịch ứng dụng Windows trên **Windows runner** và kiểm tra ứng dụng macOS trên **macOS runner**. Các máy này có CPU, công cụ và mức tin cậy khác nhau. Làm sao Bitbucket biết **step nào phải đến loại máy nào**?

Câu trả lời nằm ở thuộc tính **`runs-on`** của mỗi `step` trong `bitbucket-pipelines.yml`. Bạn chọn một tập **runner labels** (nhãn), Bitbucket sẽ tìm một runner đã đăng ký và còn khả dụng **mang đủ mọi nhãn đó**. Tuy vậy, nhãn chỉ là cơ chế **định tuyến công việc**: nó không tự xác thực người có quyền deploy, không thay thế network isolation và không bảo đảm máy có tất cả dependency mà script cần.

Bài thuộc chương **Runner** của module `COLLABORATION_BITBUCKET` — tổ chức cộng tác với workspace, Git repository, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật thay đổi/phát hành theo nhóm.

Sau bài, bạn có thể:

1. Phân biệt Bitbucket-hosted build và **self-hosted repository/workspace runner**.
2. Nhận diện **nhãn nền tảng** `self.hosted`, `linux`, `linux.shell`, `linux.arm64`, `windows`, `macos`; tạo nhãn tùy chỉnh có ý nghĩa.
3. Dùng `runs-on` **ở đúng cấp step** để định tuyến, hiểu cách khớp **tất cả nhãn (AND)**, không phải OR hoặc ưu tiên theo thứ tự.
4. Thiết kế các pipeline hỗn hợp: step thông thường trên hạ tầng Atlassian và step riêng trên runner lab.
5. Phát hiện ba nhóm nguyên nhân: **không có runner phù hợp**, **runner offline** và **runner phù hợp đang bận/queue**.
6. Hiểu giới hạn giữa **Linux Docker**, **Linux Shell**, **Windows PowerShell**, **macOS Shell** và **ARM Docker**.
7. Tách định tuyến khỏi phân quyền: runner có nhãn `env.prod` **không tự trở thành một security gate**.
8. Thực hành so sánh kỳ vọng/quan sát bằng một repository lab và không tiết lộ runner registration token.

> **Phạm vi:** Tài liệu áp dụng cho **Bitbucket Cloud Pipelines** tại https://bitbucket.org, không phải Bitbucket Data Center/Server. Những workspace, runner labels, branch và máy trong ví dụ đều giả định. Chỉ đăng ký runner trên hạ tầng bạn quản lý khi được cho phép; không cần cài hay chạy runner thật để hiểu cú pháp bài học.

## 2. Runner là gì và tại sao dùng self-hosted?

### 2.1. Hai nơi chạy step

| Hình thức | Máy thực thi | Cách chọn | Khi phù hợp |
| --- | --- | --- | --- |
| **Bitbucket-hosted step** | Hạ tầng do Atlassian vận hành. | Thường là step **không khai báo `runs-on`**. | Lint/test/build thông thường, không cần môi trường đặc thù. |
| **Self-hosted step** | Máy/VM/host do tổ chức tự quản lý đã đăng ký làm runner. | `runs-on` chứa các nhãn runner phù hợp, trước hết là `self.hosted`. | Build Windows/macOS, phần cứng đặc biệt, dependency nội bộ hoặc yêu cầu mạng/kiểm soát hạ tầng. |

Self-hosted runner vẫn dùng bộ điều phối **Bitbucket Pipelines**: file YAML, trigger, logs và build statuses nằm trong quy trình Bitbucket; **script được thực thi trên hạ tầng riêng**. Atlassian hiện mô tả build minutes của self-hosted runners không bị tính như Bitbucket-hosted build minutes, **nhưng tổ chức vẫn phải trả chi phí VM/phần cứng, vận hành, bảo mật và có thể có tính năng runner Premium/concurrency**. Không đánh đồng “không tính build minutes” với “miễn phí hoàn toàn”.

### 2.2. Runner thuộc repository hay workspace?

| Loại runner | Phạm vi đăng ký | Hệ quả định tuyến |
| --- | --- | --- |
| **Repository runner** | Được đăng ký ở một repository cụ thể. | Dùng cho các pipelines của repository đó, giúp giới hạn phạm vi chia sẻ. |
| **Workspace runner** | Được đăng ký ở workspace. | Có thể phục vụ nhiều repositories trong workspace theo khả năng truy cập và cấu hình runner. |

**Không nhầm:** Workspace runner không đồng nghĩa một **runner group**, và một nhãn tự đặt không làm runner “thuộc riêng” một repository. Nếu cùng một workspace runner mang nhãn `ci.general` và nhiều repos dùng nhãn đó, runner có thể nhận steps từ nhiều repos theo chính sách nền tảng.

**Runner groups** và một số tùy chọn nâng cao (ví dụ priority queue/automation/concurrency) có thể thuộc tính năng **Premium runners**; chỉ thiết kế phụ thuộc chúng khi workspace đã bật và xác nhận entitlement, phiên bản runner theo tài liệu Atlassian.

### 2.3. Một step được giao cho một runner phù hợp

Một runner chạy một step phù hợp theo cơ chế nền tảng; bạn có thể có nhiều runners cùng nhãn để tăng khả năng xử lý. Scheduler không bảo đảm chọn một **host cụ thể** nếu có nhiều máy cùng thỏa yêu cầu. Vì vậy:

- Cần **loại máy/năng lực** → dùng nhãn phù hợp.
- Cần chạy vào **một host duy nhất vì trạng thái dữ liệu** → nên thiết kế môi trường/runner riêng, không suy vị trí chỉ từ tên nhãn.
- Cần giữ dữ liệu giữa steps → dùng **artifacts, cache hoặc dịch vụ được quản lý**, không dựa vào việc các steps sẽ được gửi đến cùng một host.
- Cần quyền production → dùng **deployment permissions, branch restrictions, cloud role và review**; nhãn không cấp phép.

Nguồn: [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/) và [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/).

## 3. Bộ nhãn nền tảng và custom labels

### 3.1. Nhãn nền tảng phải đúng loại runner

Khi tạo runner, Bitbucket tự gắn nhãn **`self.hosted`** và nhãn chỉ loại môi trường. Những loại thường dùng:

| Loại runner | Bộ nhãn cơ bản cần mô tả trong `runs-on` | Chú ý |
| --- | --- | --- |
| **Linux Docker x86_64** | `self.hosted`, `linux` | Chạy step trong container theo image phù hợp. |
| **Linux Docker ARM64** | `self.hosted`, `linux.arm64` | Cần image hỗ trợ ARM; `atlassian/default-image:4` trở lên hỗ trợ ARM theo Atlassian. |
| **Linux Shell** | `self.hosted`, `linux.shell` | Script chạy trực tiếp bằng shell trên host, **không phải Linux Docker runner**. |
| **Windows** | `self.hosted`, `windows` | Script chạy trong PowerShell của runner Windows. |
| **macOS** | `self.hosted`, `macos` | Script chạy trong shell của runner macOS. |

**Lỗi rất thường gặp:** Chỉ ghi:

~~~yaml
runs-on:
  - self.hosted
  - ci.special
~~~

... rồi kỳ vọng runner **Windows hoặc Linux Shell**. Khi **không chỉ định nhãn nền tảng**, scheduler mặc định coi step là **Linux Docker** và tìm runner tương ứng. Dù runner Windows có `ci.special`, nó không khớp `linux` được mặc định áp dụng. Để dễ hiểu và tránh sai loại môi trường, **luôn khai báo rõ cả `self.hosted`, nhãn platform và custom labels**.

Các nhãn như `linux.shell` và `linux` không thể thay nhau. Đổi nhãn trong YAML **không chuyển** một Linux Docker runner thành Linux Shell runner. Muốn thay loại runtime, cần một runner **được đăng ký với đúng loại**, cài đủ prerequisite và cấu hình phù hợp.

Nguồn: [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/) và [KB — No online runner matches the required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/).

### 3.2. Đặt custom labels

**Custom labels** giúp phân biệt các runner **cùng loại platform** theo năng lực/địa điểm/chính sách vận hành:

| Label ví dụ | Ý nghĩa do nhóm quy ước | Lưu ý |
| --- | --- | --- |
| `ci.general` | Runner Linux Docker dùng cho build/test thông thường. | Không hàm ý quyền truy cập bí mật. |
| `team.payments` | Nhóm payments quản lý/ưu tiên dùng host. | Chỉ có tác dụng khi runner đã gắn label. |
| `pool.arm` | Pool ARM để test kiến trúc CPU. | Vẫn phải có `linux.arm64`. |
| `build.windows` | Windows host có toolchain đã duyệt. | Vẫn phải có `windows`. |
| `test.macos` | macOS host phục vụ test ứng dụng. | Vẫn phải có `macos`. |
| `network.internal` | Host có đường mạng tới một dependency nội bộ. | Không tự cấp quyền network hoặc credential. |
| `env.staging` | Runner được vận hành cho tác vụ staging. | Không thay `deployment: staging` hoặc environment ACL. |

Theo tài liệu Atlassian về thêm runner, custom labels:

- Dùng **chữ thường, chữ số và dấu chấm (`.`)**; tránh dấu cách, gạch nối, dấu gạch dưới hoặc ký tự có dấu.
- Có thể cấu hình **tối đa 10 custom labels trên một runner** theo giới hạn được mô tả trong tài liệu.
- Không bắt buộc có custom label nếu chỉ một loại runner đủ phân biệt.
- Là **metadata dùng trong scheduler**, không phải biểu thức logic, regex, Git tag hay secret.

Không tự tạo nhãn giả dạng platform (`linux.shell`) để “ép” scheduler chọn Windows runner; platform labels do loại runner xác định. Nên có **quy ước đặt tên, người quản lý, tài liệu năng lực và lịch rà soát** để tránh quá nhiều nhãn đồng nghĩa.

### 3.3. Ghi nhãn theo năng lực kiểm chứng được

Nếu gắn `tool.java17`, phải xác nhận Java 17 thực sự tồn tại trong **môi trường script sử dụng**: với Linux Docker, toolchain có thể nằm trong **image**, không phải host; với Linux Shell, toolchain nằm trên **host**.

Do đó tên nhãn như `tool.java17` chỉ hợp lý khi team thực sự quản lý năng lực tương ứng trên runner/image và kiểm tra bằng smoke tests. Label `gpu` cũng không tự làm GPU xuất hiện trong container; phải cấu hình host runtime, drivers và container device access đúng cách.

## 4. Cơ chế khớp `runs-on`: **AND**, không phải OR

### 4.1. Đặt `runs-on` ở đâu?

`runs-on` là thuộc tính của **`step`** trong `bitbucket-pipelines.yml`:

~~~yaml
pipelines:
  custom:
    lab-runner-check:
      - step:
          name: Smoke on self-hosted Linux Docker
          runs-on:
            - self.hosted
            - linux
            - ci.general
          script:
            - echo "Step reached a Linux Docker runner with ci.general"
~~~

Một danh sách nhãn trong `runs-on` có ý nghĩa **tất cả đều phải khớp**. Bitbucket tìm **runner khả dụng có đầy đủ nhãn** và phạm vi đăng ký phù hợp. Thứ tự nhãn **không** quy định mức ưu tiên, không diễn đạt “thử nhãn này, nếu không có thì chọn nhãn kia”.

### 4.2. Ví dụ khớp và không khớp

Giả sử repository lab có ba runners được đăng ký/online:

| Runner | Loại | Nhãn có sẵn (tóm tắt) |
| --- | --- | --- |
| `R-L1` | Linux Docker | `self.hosted`, `linux`, `ci.general`, `team.payments` |
| `R-L2` | Linux Docker | `self.hosted`, `linux`, `ci.general`, `network.internal` |
| `R-W1` | Windows | `self.hosted`, `windows`, `build.windows` |

| `runs-on` trong step | Runner đủ nhãn | Diễn giải |
| --- | --- | --- |
| `[self.hosted, linux]` | R-L1 và R-L2. | Có thể chọn **bất kỳ runner phù hợp và khả dụng**. |
| `[self.hosted, linux, ci.general]` | R-L1 và R-L2. | Custom label chung không buộc vào một host. |
| `[self.hosted, linux, ci.general, team.payments]` | R-L1. | Tất cả yêu cầu đều có trên R-L1. |
| `[self.hosted, linux, ci.general, network.internal]` | R-L2. | Yêu cầu thêm một năng lực mạng. |
| `[self.hosted, linux, team.payments, network.internal]` | **Không có.** | Hai custom labels nằm ở **hai máy khác nhau** không tạo thành một match. |
| `[self.hosted, windows, build.windows]` | R-W1. | Đúng loại Windows runner. |
| `[self.hosted, linux, build.windows]` | **Không có.** | Nhãn Windows không biến host thành Linux Docker. |
| `[self.hosted, ci.general]` | Linux Docker theo nhãn nền tảng mặc định. | Tránh viết mơ hồ; nên thêm `linux` tường minh. |

### 4.3. Không có toán tử OR hoặc fallback trong danh sách

Sai ý tưởng:

~~~yaml
# Không diễn đạt "chọn linux HOẶC windows".
runs-on:
  - linux
  - windows
~~~

Danh sách trên yêu cầu **đồng thời** cả hai nền tảng và sẽ không khớp runner bình thường. Nếu cần CI đa hệ điều hành, định nghĩa **các steps riêng** (có thể song song), mỗi step mang platform label tương ứng; nếu chỉ cần một trong hai, thiết kế **lựa chọn pipeline hoặc điều kiện cấu hình** có kiểm chứng, không dựa vào thứ tự labels.

### 4.4. Không có `runs-on` thì sao?

Với một step bình thường:

~~~yaml
- step:
    name: Default hosted smoke
    script:
      - echo "Runs on Bitbucket-hosted infrastructure"
~~~

Không có `runs-on` nghĩa là step **không yêu cầu self-hosted runner** và sẽ dùng hạ tầng Bitbucket Cloud theo cấu hình step/runtime được hỗ trợ. **Nó không tự chọn một runner self-hosted trống để tiết kiệm chi phí**. Trong một pipeline, có thể cố ý kết hợp hosted và self-hosted steps.

Nguồn: [Atlassian — Step options: Runs-on](https://support.atlassian.com/bitbucket-cloud/docs/step-options/).

## 5. Đăng ký và gán nhãn runner qua giao diện Bitbucket

### 5.1. Kiểm tra trước khi đăng ký

- Có quyền quản trị repository/workspace tương ứng với phạm vi runner.
- Có máy/VM **được tổ chức quản lý**, đủ OS, CPU/RAM, Docker/Git/Java/PowerShell/Bash theo **loại runner**.
- Có kế hoạch network egress, proxy/firewall và cập nhật runner runtime.
- Có người vận hành runner, lịch patch, xử lý host offline và lưu log.
- Có danh sách **nhãn cần dùng** và lý do sử dụng; không gắn nhãn production cho host lab.
- Xác định có chạy mã PR chưa tin cậy không, và nếu có thì **runner này không được giữ production secrets hoặc network quyền cao**.
- Với workspace runner, hiểu các repos được quyền dùng chung host trước khi cấp quyền.

### 5.2. Tạo repository runner

1. Mở repository lab trên Bitbucket Cloud.
2. Vào **Repository settings → Pipelines → Runners**.
3. Chọn **Add runner**.
4. Chọn **loại hệ điều hành/runtime**, ví dụ **Linux Docker x86_64**, không chọn Linux Shell nếu máy được chuẩn bị cho Docker runtime.
5. Đặt tên dễ vận hành, ví dụ `runner-lab-linux-01`. **Tên hiển thị không tự thành custom label**.
6. Nhập custom label hợp lệ, ví dụ `training.ci`; Bitbucket thêm `self.hosted` và nhãn platform thích hợp.
7. Dùng hướng dẫn cài đặt/start được **Bitbucket tạo trong chính giao diện** cho loại runner đó; giữ registration token/credentials bí mật.
8. Khởi động runner trên máy được duyệt, kiểm tra trạng thái **Online** trong danh sách Runners.
9. Chạy một pipeline smoke có `runs-on` tương ứng; xem log và xác minh nó thực sự được chạy trên môi trường lab.

Không sao chép một **runner startup command có token thật** vào Markdown, PR, Slack hoặc tài liệu công khai. Token đăng ký/chứng thực runner là dữ liệu nhạy cảm; mọi ví dụ trong bài học cố ý không chứa lệnh đăng ký với credential.

### 5.3. Tạo workspace runner

1. Vào **Workspace settings → Pipelines → Workspace runners**.
2. Chọn **Add runner**, loại runtime, tên và custom labels.
3. Cài trên host theo lệnh được Bitbucket cấp, giữ secrets trong secret manager.
4. Kiểm tra trạng thái và xem **repository nào có thể gửi step** tới runner.
5. Chỉ cấp nhãn/phạm vi phù hợp với mức tin cậy của các repos; không dùng workspace runner có secret production để xử lý tất cả PR.

**Không xem repository runner và workspace runner là hoàn toàn giống nhau về quyền hoặc phạm vi.** Quyết định dùng loại nào cần dựa vào trách nhiệm vận hành, chia sẻ tài nguyên và ranh giới tin cậy.

### 5.4. Lưu ý về runner version và tính năng Premium

Các tính năng như runner groups hoặc mức concurrency linh hoạt có thể yêu cầu **Premium runners** và runner version tối thiểu được Atlassian nêu tại thời điểm sử dụng. Nếu dự án chỉ dùng `runs-on`/labels thông thường, **không cần dựng một group chỉ để chạy ví dụ học tập**. Khi nâng cấp, kiểm tra changelog, khả năng hỗ trợ runtime và đồng bộ version trên pool.

Nguồn: [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/) và [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 6. Ví dụ YAML định tuyến Linux Docker và Cloud trong cùng pipeline

### 6.1. Một PR workflow hai bước

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Public-code smoke on Bitbucket-hosted infrastructure
          script:
            - test -s README.md
            - echo "Hosted PR check complete"

      - step:
          name: Integration smoke on lab Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - test -s README.md
            - echo "Self-hosted integration smoke complete"
~~~

**Điều kiện:** Repo lab có `README.md` không rỗng, Pipelines được bật, một **Linux Docker runner Online** có custom label `training.ci`, image hỗ trợ kiến trúc runner. Bước một chạy trên hạ tầng Atlassian, bước hai yêu cầu **tất cả nhãn** và chạy trên runner riêng.

**Không dùng máy này cho PR từ nguồn không tin cậy** nếu host có secret/cổng mạng nội bộ. Đổi nguồn chạy bằng `runs-on` không tự làm script an toàn.

### 6.2. Custom pipeline thủ công để kiểm tra nhãn

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    check-runner-routing:
      - step:
          name: Confirm Linux Docker runner selection
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - echo "Selected a compatible lab runner"
            - uname -s
            - uname -m
            - test -s README.md
~~~

`custom` thích hợp nếu không muốn bước thử nhãn chạy trên mỗi push. Người có quyền **Write** phù hợp có thể chạy từ **Pipelines → Run pipeline** và chọn branch lab. **Custom pipeline không tự là PR pipeline**: không tự có ngữ cảnh merge result và các biến PR như `BITBUCKET_PR_ID` trong mọi trường hợp.

Không in toàn bộ env để “xác minh chạy ở host nào”; ghi OS/architecture hoặc log metadata không nhạy cảm. Nếu cần xác định đúng physical runner, kiểm tra thông tin run/runner ở UI và hệ thống quản trị host theo quyền.

## 7. Ví dụ định tuyến theo loại nền tảng

### 7.1. Linux Shell runner

~~~yaml
pipelines:
  custom:
    linux-shell-smoke:
      - step:
          name: Linux Shell only
          runs-on:
            - self.hosted
            - linux.shell
            - training.shell
          script:
            - echo "Linux Shell runner"
            - uname -s
            - test -s README.md
~~~

**Lưu ý:** `linux.shell` là runner chạy **trên shell của host**; không dựa vào Docker image để cung cấp dependency. Cần Git, Bash và Java/runtime đúng phiên bản theo tài liệu runner hiện hành.

### 7.2. Linux Docker ARM64 runner

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    arm64-smoke:
      - step:
          name: Linux ARM64 Docker
          runs-on:
            - self.hosted
            - linux.arm64
            - training.arm
          script:
            - uname -m
            - echo "ARM64 runner selected"
~~~

Chỉ chạy khi có runner ARM64 được đăng ký và image có bản ARM phù hợp. Atlassian khuyến cáo sử dụng `atlassian/default-image:4` **trở lên** với ARM. Đừng giả định Docker image x86_64 sẽ chạy nguyên vẹn trên ARM; kiểm tra manifest và dependencies.

### 7.3. Windows PowerShell runner

~~~yaml
pipelines:
  custom:
    windows-smoke:
      - step:
          name: Windows runner only
          runs-on:
            - self.hosted
            - windows
            - training.win
          script:
            - >-
              Write-Host 'Windows PowerShell step';
              Write-Host $env:COMPUTERNAME
~~~

Windows runner thực thi bằng PowerShell, không dùng Bash `uname`. Atlassian gợi ý **folded YAML style** khi lệnh PowerShell có các ký tự đặc biệt. Cần xác minh runner Windows có PowerShell/Git và quyền phù hợp. Các file path/script của Windows có thể khác Linux.

### 7.4. macOS Shell runner

~~~yaml
pipelines:
  custom:
    macos-smoke:
      - step:
          name: macOS runner only
          runs-on:
            - self.hosted
            - macos
            - training.macos
          script:
            - echo "macOS shell runner"
            - uname -s
            - uname -m
~~~

macOS runner hữu ích cho toolchain/platform-specific testing, nhưng việc có nhãn `macos` không tự cài Xcode hay bảo đảm license/SDK phù hợp. Người vận hành cần quản lý host và quyền theo chính sách.

### 7.5. Không dùng Linux Docker features trên mọi runner

| Khả năng | Linux Docker runner | Linux Shell / Windows / macOS Shell |
| --- | --- | --- |
| Chạy trong Docker image của step | Có, theo platform/image hỗ trợ. | **Không chạy step trong Docker container theo cùng cơ chế**. |
| Pipes và service containers | Có theo tính năng hỗ trợ. | Không được hỗ trợ như Linux Docker theo tài liệu Atlassian. |
| Bitbucket Pipelines SSH keys | Có theo tính năng hỗ trợ. | Không hỗ trợ theo danh sách giới hạn shell runners. |
| `size` định lượng memory/CPU | Có tác dụng trong phạm vi Docker runtime. | Không giới hạn RAM host theo `size` như container; kiểm soát bằng host. |
| Trạng thái giữa các steps | Có container isolation tương ứng. | Host shell chia sẻ môi trường; thay đổi system-wide có thể ảnh hưởng steps sau. |
| Công cụ `uname` / PowerShell | Linux shell trong container. | Khác nhau tùy OS/shell; không copy lệnh qua mọi platform. |

**An toàn:** Runner shell trực tiếp có thể để lại tác dụng phụ trên host, như cài package toàn máy hoặc đổi file ngoài build directory. Runner cố gắng dọn vùng build nhưng **không bảo đảm xóa tất cả thay đổi hệ thống**. Hạn chế chạy PR không tin cậy và dùng host chuyên dụng.

Nguồn: [Set up Linux Shell runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/), [Set up Windows runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/) và [Bitbucket runners comparison](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/).

## 8. Điều gì xảy ra khi runner đang bận, offline hoặc không khớp?

### 8.1. Quyết định của scheduler

~~~mermaid
flowchart TD
    STEP["Pipeline step có runs-on"] --> NORM["Chuẩn hóa bộ nhãn: self.hosted + platform + custom"]
    NORM --> AVAILABLE{"Có runner trong phạm vi repo/workspace mang ĐỦ nhãn?"}
    AVAILABLE -- "Không" --> BAD["Không có runner phù hợp: lỗi định tuyến"]
    AVAILABLE -- "Có" --> ONLINE{"Có runner phù hợp đang Online?"}
    ONLINE -- "Không" --> OFF["Runner offline: kiểm tra host/agent/network"]
    ONLINE -- "Có" --> FREE{"Có runner phù hợp còn khả năng nhận việc?"}
    FREE -- "Không" --> QUEUE["Step xếp hàng, chờ tài nguyên/concurrency"]
    FREE -- "Có" --> EXEC["Được giao cho một runner phù hợp"]
    QUEUE --> FREE
    EXEC --> LOG["Script chạy; lưu build status/logs"]
~~~

**Phân biệt hai thông báo:**

- **Không có online runner khớp các nhãn**: cần kiểm tra runner registration, label spelling, platform, phạm vi và trạng thái Online. Theo tài liệu Atlassian, step có thể **fail** nếu không có online runner nào phù hợp.
- **Runner phù hợp Online nhưng đang bận / giới hạn concurrency**: step có thể **được đưa vào queue** để đợi runner phù hợp rảnh.

Không xử lý tình trạng “không có runner phù hợp” bằng cách chỉ tăng `max-time`; cũng không xử lý queue do bận bằng cách sửa label ngẫu nhiên và bỏ qua loại platform thực sự cần.

### 8.2. Các giới hạn vận hành cần biết

Tài liệu Atlassian mô tả một số giới hạn runner:

| Yếu tố | Ý nghĩa thực tế |
| --- | --- |
| **Thời gian chạy step** | Giới hạn tối đa **120 phút/step** theo tài liệu runner. |
| **Thời gian chờ queue** | Step có thể xếp hàng đến **2,5 giờ** theo giới hạn được công bố. |
| **Dung lượng queue workspace** | Queue self-hosted runner steps có giới hạn, ví dụ **1.000 steps** theo tài liệu; khi đầy, step mới có thể fail. |
| **Concurrency** | Phụ thuộc số runner sẵn sàng, tài nguyên host, runner plan và giới hạn concurrency được cấu hình. |
| **Premium runners** | Có thể có runner groups, khả năng concurrency/priority queue nâng cao, yêu cầu cấu hình/gói/runner version tương ứng. |
| **Host capacity** | CPU, RAM, disk, Docker daemon, network và khả năng truy cập dependency quyết định độ ổn định. |

Các giới hạn/entitlement có thể thay đổi theo bản phát hành và gói. **Đối chiếu trang quản trị và docs Cloud mới nhất** trước khi tính capacity hoặc cam kết SLA; tránh dựa vào số cố định trong một tài liệu học để dự toán production.

### 8.3. Quan sát queue và tải của runner

1. Vào **Workspace settings → Pipelines → Workspace runners** nếu bạn có quyền.
2. Kiểm tra **Queue analytics / Steps in queue** khi giao diện và plan hỗ trợ.
3. Ghi runner status Online/Offline, số steps đang chờ và thời gian chờ.
4. Đối chiếu logs runner/host (chỉ khi có quyền), CPU, RAM, disk và kết nối mạng.
5. Kiểm tra runner version, concurrency limits và có nhiều repo dùng cùng workspace runner hay không.
6. So build number và commit SHA của các steps đang chờ; **không** tự tuyên bố build cũ đã test commit mới.

**Lưu ý:** Nếu một runner có custom label rất hẹp và bị bận, các runner khác **không mang đủ nhãn** không thể nhận step đó. Muốn cải thiện thông lượng, bổ sung runner có **đúng năng lực và mức tin cậy** thay vì thêm nhãn sai để lách scheduler.

Nguồn: [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/) và [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 9. Thiết kế nhãn theo năng lực, không theo mong muốn của script

### 9.1. Mẫu phân nhóm dễ quản lý

Một workspace dùng nhiều kiểu CI có thể chọn nhãn theo **ba chiều độc lập**:

| Chiều | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| **Platform (bắt buộc)** | `linux`, `windows`, `macos`. | Loại runner do Bitbucket đăng ký. |
| **Mục đích/pool** | `ci.general`, `pool.arm`, `test.ui`. | Năng lực host/image và owner. |
| **Ranh giới mạng/môi trường** | `network.internal`, `env.staging`. | Route, firewall và policy thật; label tự nó không thực thi ACL. |

Giả sử Linux Docker Runners:

~~~text
Runner A:
  labels = self.hosted, linux, ci.general, team.checkout
  image/runtime = Docker x86_64
  allowed network = isolated lab

Runner B:
  labels = self.hosted, linux, ci.general, network.internal
  image/runtime = Docker x86_64
  allowed network = approved integration environment

Runner C:
  labels = self.hosted, linux.arm64, pool.arm
  image/runtime = Docker ARM64
  allowed network = isolated lab
~~~

**Không** gắn `network.internal` cho Runner A chỉ để cho YAML pass nếu A thực sự không có route; cũng không gắn `linux` cho Runner C nếu loại runner thực là ARM và platform label của nó là `linux.arm64`.

### 9.2. Nên tránh nhãn quá chung

Khi mọi runner đều mang `ci.general`, câu lệnh:

~~~yaml
runs-on:
  - self.hosted
  - linux
  - ci.general
~~~

... có thể chọn bất kỳ runner Linux Docker còn khả dụng mang nhãn đó. Điều này hợp lý cho **pool hoàn toàn hoán đổi được** về năng lực và trust boundary. Nhưng nếu chỉ một máy có truy cập private dependency, **không** nên dùng nhãn chung để chạy integration test cần đường mạng đó; hãy tạo nhóm runner có môi trường tương đương và custom label đúng.

### 9.3. Cũng không nên đặt nhãn gắn với một hostname trừ khi thực sự cần

Nhãn `host01` làm CI khó mở rộng: mọi bước yêu cầu nó sẽ chờ máy `host01` dù các máy khác đủ năng lực. Nếu step **phải** chạy trên một host duy nhất để thao tác phần cứng đặc biệt, hãy mô tả rủi ro single point of failure. Nếu không, dùng **capability label** như `test.macos` hoặc `ci.general` để tạo pool có thể thay thế nhau.

### 9.4. Duy trì hồ sơ nhãn

| Thuộc tính | Cần ghi |
| --- | --- |
| Label | `training.ci`. |
| Loại runner | Linux Docker x86_64. |
| Phạm vi | Repository hay workspace. |
| Owner | Nhóm DevOps/CI. |
| Năng lực được đảm bảo | Toolchain, Docker/image compatibility, RAM/network. |
| Trust level | Nhận PR từ ai, có quyền nội bộ nào? |
| Runner count/HA | Có bao nhiêu máy đủ nhãn, dự phòng ra sao? |
| Kiểm thử định tuyến | YAML smoke, build ID, expected host platform. |
| Ngày rà soát | Khi nâng cấp runner, thay host, đổi network hoặc policy. |

Tên nhãn nhất quán giúp code review YAML rõ ràng: reviewer hiểu tại sao một step đòi hỏi `network.internal` hoặc `build.windows`, thay vì tin vào một chuỗi tùy ý.

## 10. Tách routing khỏi quyền truy cập và security gate

### 10.1. Runner label **không phải ACL**

Giả sử runner được gắn:

~~~text
self.hosted, linux, env.prod
~~~

Một step yêu cầu ba nhãn đó có thể được **định tuyến** đến runner tương ứng. Nhưng **`env.prod` tự nó không chứng minh**:

- Người tạo PR có quyền deploy production.
- Branch đã được review/merge theo chính sách.
- Secret production chỉ có ở step được phép.
- Host đã được sandbox/kiểm tra malware.
- User có thể dùng runner này nhưng không truy cập tài nguyên khác.
- Build artifact chính xác là bản đã phê duyệt.

**Biện pháp riêng cần có:** Deployment permissions theo gói, branch restrictions, PR merge checks, service identity/short-lived credentials, cloud-side IAM/role, network segmentation và log/audit. Label giúp đặt **công việc lên máy đúng loại**, không thay các lớp chính sách đó.

### 10.2. Mô hình rủi ro khi chung một workspace runner

~~~mermaid
flowchart LR
    R1["Repo A: trusted release code"] --> Shared["Workspace runner mang ci.general"]
    R2["Repo B: PR code chưa tin cậy"] --> Shared
    Shared --> Host["Host / cache / network / credential context"]
    Host --> Risk["Rủi ro nếu cô lập kém"]
    Control["Repo scope, segregated runners, IAM, network policy"] --> Host
~~~

Nếu runner có network tới hệ thống production, **không** đặt nó trong pool dùng chung với các PR chưa tin cậy. Việc chạy Linux Docker containers giúp phân tách môi trường build ở một mức nhất định, nhưng không nên coi đó là **bảo đảm cô lập tuyệt đối**. Với shell runners, steps chạy trên host nên ảnh hưởng qua file/process/network càng cần kiểm soát.

### 10.3. Pipeline PR và branch release nên dùng pool khác nhau

Ví dụ sơ đồ trách nhiệm:

| Job | Runner / môi trường | Secret cấp cho step |
| --- | --- | --- |
| Lint/unit test PR | Bitbucket-hosted hoặc self-hosted lab `ci.general`. | Không có production secret. |
| Integration test staging | Runner có nhãn `network.staging` trong mạng test. | Credential staging ngắn hạn nếu cần. |
| Build release artifact | Runner được kiểm soát và đã review code. | Registry push credential giới hạn repo. |
| Deploy production | Runner/step riêng và `deployment: production` theo policy. | Production role ở dịch vụ đích, least privilege/OIDC. |

**Không cung cấp ví dụ tự động deploy production trong bài lab.** Chỉ minh họa định tuyến và nêu cách review khác nhau giữa job.

### 10.4. Rủi ro registration token và credentials

Lệnh khởi tạo runner Bitbucket cung cấp có credential **dùng để đăng ký/xác thực runner**. Không:

- Commit nguyên lệnh có secret vào `README.md` hoặc `bitbucket-pipelines.yml`.
- Dán vào PR, Jira issue, ticket hỗ trợ công khai hoặc Slack nhiều người.
- Ghi registration token vào image/VM template không được bảo vệ.
- Dùng một host runner có key production để chạy mã do contributor chưa tin cậy thay đổi.
- Cho người dùng trực tiếp đăng nhập host runner với quyền cao khi không cần thiết.

Khi credential runner nghi bị lộ, phối hợp **thu hồi/rotate/re-register runner theo tài liệu và quy trình nội bộ**, kiểm tra quyền ở các dịch vụ đích và rà soát log. Chỉ xóa build log không giải quyết được credential đã bị sao chép.

## 11. Kết hợp `runs-on` với pipeline triggers, parallel steps và artifacts

### 11.1. `runs-on` quyết định **ở đâu**, không quyết định **khi nào**

| YAML | Trả lời câu hỏi |
| --- | --- |
| `pipelines.pull-requests` / `pipelines.branches` | Khi nào workflow chạy? |
| `step.runs-on` | Step cần runner có **những nhãn nào**? |
| `step.condition.changesets` | Step có cần chạy với file thay đổi này? |
| `trigger: manual` hoặc `pipelines.custom` | Ai/quy trình nào khởi chạy? |
| `deployment: staging` | Step thuộc môi trường deployment nào? |
| `size` trên Docker runtime | Phân bổ tài nguyên theo chế độ hỗ trợ; **không biến nhãn thành máy mạnh hơn**. |

Nếu pipeline **không được trigger**, `runs-on` không có cơ hội chọn runner. Nếu step bị `SKIPPED` do condition, đó **không** có nghĩa runner bị offline. Phải đọc log và trạng thái step đúng chỗ.

### 11.2. Định tuyến song song đa nền tảng

Ví dụ pipeline **dành cho lab có đủ Linux Docker và Windows runners**:

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    multi-platform-check:
      - parallel:
          steps:
            - step:
                name: Linux Docker check
                runs-on:
                  - self.hosted
                  - linux
                  - training.ci
                script:
                  - echo "Linux CI"
                  - test -s README.md

            - step:
                name: Windows check
                runs-on:
                  - self.hosted
                  - windows
                  - training.win
                script:
                  - >-
                    Write-Host 'Windows CI';
                    if (-not (Test-Path 'README.md')) {
                      throw 'README.md missing'
                    }
~~~

**Hai steps** sẽ yêu cầu **hai loại runner khác nhau**, không phải một step được “OR” giữa Windows/Linux. Cả hai có thể chạy song song nếu đủ runner/concurrency. Trong pipeline đa nền tảng, cần bảo đảm **tools, shell và path** tương ứng mỗi OS.

**Không suy rằng hai steps sẽ luôn chạy đồng thời hoặc bắt đầu đúng thứ tự**: runner có thể đang bận; queue và giới hạn concurrency quyết định thời điểm thực tế.

### 11.3. Truyền dữ liệu giữa steps

Vì steps có thể chạy ở **các host khác nhau**:

- Dùng **artifacts** cho file đầu ra phù hợp được duyệt.
- Dùng cache cho dependency không nhạy cảm và đúng key/arch/runtime.
- Dùng registry/object storage nếu cần chia sẻ artifact lớn qua các giai đoạn hoặc release.
- Không dùng đường dẫn tuyệt đối trên một runner host rồi kỳ vọng step khác đọc được.
- Không đưa secret/credential vào artifacts hoặc shared pipeline output chỉ để chạy qua pool khác.

Đặc biệt kiểm tra kiến trúc CPU/OS: cache chứa binary Linux x86_64 không mặc nhiên thích hợp trên Windows hoặc ARM64. **Một nhãn đúng không sửa được artifact sai kiến trúc**.

## 12. Quan sát runner nào đã nhận step

### 12.1. Trong Pipelines UI

1. Mở repository lab, vào **Pipelines**.
2. Chọn đúng build/run; ghi build number, PR ID (nếu có) và commit SHA kích hoạt.
3. Mở step có `runs-on`; kiểm tra trạng thái **Pending/Queued/Running/Failed/Successful** và log.
4. Đối chiếu runner type/labels trong giao diện **Repository settings → Runners** hoặc **Workspace settings → Workspace runners**, tùy phạm vi đăng ký.
5. Nếu cần xác định host, dùng thông tin runner/host có sẵn cho người quản trị; **không in hostname, IP nội bộ, toàn bộ environment variables hoặc token** vào log công khai để debug.
6. Ghi YAML ở **commit chạy build**; nếu bạn vừa sửa `runs-on` trên branch nhưng đang xem run cũ, kết quả cũ phản ánh YAML cũ.

### 12.2. Thông tin tối thiểu cho một biên bản

~~~text
Workspace / repository: ...
Pipeline run/build number: ...
Trigger (PR / branch / custom): ...
Commit SHA: ...
Step name: ...
Requested labels: ...
Runner scope (repo/workspace): ...
Matching runner(s): ...
Runner Online? ...
Actual platform observed: ...
Result / queue duration: ...
Evidence link (không chứa credential): ...
~~~

### 12.3. Không nhầm “xếp hàng” với “đã chạy thành công”

Một step có thể đang chờ runner, chưa chạy `script` và chưa tạo kết quả test. Khi PR merge check yêu cầu build thành công, trạng thái `Pending`/chưa có build đúng commit **không tương đương `Successful`**. Nếu một run cũ xanh ở commit `A` và PR vừa push `B`, phải kiểm tra kết quả dành cho **B**, không dùng CI cũ để hợp thức hóa merge.

## 13. Bảng xử lý sự cố định tuyến bằng `runs-on`

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Currently no online runner available that matches the required labels` | Sai/mất label, platform khác, runner Offline hoặc không thuộc phạm vi repo. | Kiểm tra toàn bộ nhãn và trạng thái ở Runners UI. |
| Linux Shell runner đang Online nhưng không nhận step | YAML thiếu `linux.shell`, scheduler mặc định Linux Docker. | Khai báo `self.hosted` + `linux.shell` + custom labels. |
| Windows runner không nhận step | YAML dùng `linux` hoặc thiếu `windows`. | Chỉ định đúng `windows`, kiểm tra runner type. |
| ARM runner không nhận step | YAML dùng `linux` thay `linux.arm64` hoặc custom label sai. | Dùng nhãn ARM phù hợp, kiểm tra image có ARM manifest. |
| Một runner mang `ci.general` nhưng step vẫn fail | Còn yêu cầu `team.payments` hoặc `network.internal` mà runner không có. | So **tập giao** của mọi nhãn, không chỉ một nhãn. |
| Step đòi cả `linux` và `windows` | Nhầm AND thành OR. | Tách thành hai steps độc lập. |
| Step bất ngờ chạy trên Atlassian-hosted | Thiếu `runs-on` trên chính step đang chạy. | Thêm `runs-on` ở đúng cấp `step`, kiểm tra YAML thực tế. |
| Step đi tới Linux Docker không mong muốn | Có nhiều runners cùng đủ nhãn. | Thu hẹp bằng capability label thật, không dựa vào tên/ưu tiên host. |
| Runner có đủ nhãn nhưng đang chờ | Matching runners bận hoặc concurrency limit. | Quan sát queue/capacity; scale đúng pool hoặc tối ưu workload. |
| Runner trong UI Offline | Host/agent dừng, token/network/proxy lỗi hoặc phiên bản runtime. | Kiểm tra host, runner process, network và logs theo quyền. |
| Có runner Online nhưng repo không dùng được | Runner được đăng ký cho repo khác; scope không phù hợp. | Dùng repository runner đúng repo hoặc workspace runner phù hợp. |
| `The Docker feature is not supported on this self-hosted runner's platform` | Dùng các đặc tính Docker với shell runner hoặc chọn sai platform. | Đổi sang Linux Docker runner/step phù hợp; không chỉ sửa string YAML. |
| Windows PowerShell step báo `command not found` | Copy lệnh Bash sang PowerShell. | Dùng cmdlets PowerShell và cú pháp biến `$env:...`. |
| Linux Docker image chạy lỗi trên ARM64 | Image không có architecture tương thích. | Chọn image ARM64/multi-arch đã kiểm chứng. |
| Script cài package trên Linux Shell gây lỗi job sau | Host shared giữa steps. | Dùng host chuyên dụng, hạn chế thay system-wide, reset môi trường. |
| Deploy từ PR không tin cậy chạy vào runner production | Label `env.prod` được xem là permission. | Tách pool/runner/network và kiểm soát deployment/IAM. |
| Sau khi đổi label vẫn thấy run cũ | Run trước sử dụng YAML/runner state tại thời điểm khác. | Tạo một run mới trên commit/config hiện tại, giữ evidence SHA. |
| Không có runner đủ label sau rename | YAML/đăng ký chưa đồng bộ; nhãn giới hạn ký tự. | Cập nhật cấu hình có kiểm soát, kiểm tra spelling exact. |
| Pool có nhiều máy mà build vẫn chậm | CPU/RAM/IO bottleneck, queue, shared workspace hoặc pipeline quá nặng. | Đo runner capacity, tool caches và queue; không tăng số nhãn. |
| Step có `runs-on` nhưng bị skipped | `condition`/manual trigger hoặc bước trước fail. | Xem pipeline step state; routing chưa được thực hiện. |
| Hai bước cùng ghi vào một thư mục host | Shell runner shared state hoặc scripts dùng path chung. | Cô lập working directory/permissions, tránh phụ thuộc state host. |
| Token đăng ký runner bị lộ trong tài liệu | Startup command được copy nguyên từ UI. | Thu hồi theo quy trình và thay thông tin, loại khỏi tài liệu/log. |

Nguồn: [Atlassian — No online runner matching required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/) và [Troubleshooting self-hosted runner configuration](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-build-error-with-respect-to-self-hosted-runners-configuration/).

## 14. Bài thực hành: định tuyến step tới đúng runner lab

**Bối cảnh:** Một repo private lab tên giả định `training-team/runner-lab` có nhánh `main` và `README.md` không rỗng. Người học có quyền xem Runners/Pipelines và tạo branch/PR theo chính sách. Người vận hành CI có thể đã cung cấp:

~~~text
Runner L1: Linux Docker, repository-scoped
  labels = self.hosted, linux, training.ci

Runner L2: Linux Docker, repository-scoped
  labels = self.hosted, linux, training.docs

Runner W1 (tùy chọn): Windows, repository-scoped
  labels = self.hosted, windows, training.win
~~~

Nếu **chưa có runner lab Online**, có thể thực hiện **phân tích YAML và bảng expected result** rồi ghi `NOT RUN — no authorized runner`. Không tự đăng ký runner vào host của người khác hoặc tạo token thật chỉ để làm bài.

### 14.1. Phần A — Kiểm kê nhãn

1. Mở **Repository settings → Pipelines → Runners** và/hoặc workspace runners nếu có quyền.
2. Ghi platform và toàn bộ labels của L1/L2/W1 từ UI.
3. Xác nhận tên platform/capability chính xác; không đoán từ hostname.
4. Ghi runner status Online/Offline và owner.
5. Xác định step nào nên chạy trên Atlassian-hosted, L1, L2 hoặc W1.

### 14.2. Phần B — Chuẩn bị YAML hai step

Trong branch lab, tạo `bitbucket-pipelines.yml` (hoặc sửa file lab có sẵn) theo mẫu:

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    routing-lab:
      - step:
          name: Hosted smoke
          script:
            - test -s README.md
            - echo "Hosted check complete"

      - step:
          name: Linux Docker lab checks
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - test -s README.md
            - echo "Runner selection worked"
            - uname -m
~~~

1. Review YAML trong PR lab; xác nhận chỉ step thứ hai có `runs-on`.
2. Khi được phép, chạy **Pipelines → Run pipeline → routing-lab** trên branch lab.
3. Quan sát hosted step và L1 step; ghi run ID, commit, result và log metadata an toàn.
4. Nếu runner bận, quan sát queue; không hủy hoặc thay label khi chưa biết nguyên nhân.
5. Nếu không có runner phù hợp, ghi lỗi và so nhãn thực tế.

### 14.3. Phần C — Thử logic AND trên giấy trước, rồi ở lab nếu có quyền

Từ danh sách L1/L2 ở đầu bài lab, hãy dự đoán:

| `runs-on` | Expected runner | Expected result |
| --- | --- | --- |
| `[self.hosted, linux, training.ci]` | L1. | Chạy được nếu L1 Online/không bận, script hợp lệ. |
| `[self.hosted, linux, training.docs]` | L2. | Chạy được nếu L2 Online/không bận. |
| `[self.hosted, linux, training.ci, training.docs]` | Không có. | Không có runner phù hợp, **không** chọn L1 rồi L2. |
| `[self.hosted, windows, training.win]` | W1 nếu được cài. | Chạy được với **PowerShell**, không dùng Bash. |
| `[self.hosted, linux.shell, training.ci]` | Không có theo giả định. | Sai platform: L1 là Linux Docker. |

Để kiểm tra tình huống **không có runner**, chỉ áp dụng trên **custom lab pipeline** nếu người hướng dẫn cho phép tạo một run dự kiến fail. Nếu lab cần tiết kiệm tài nguyên hoặc có required checks, **không chạy thử lỗi**, ghi `EXPECTED ONLY` và giải thích.

### 14.4. Phần D — Thêm định tuyến Windows hoặc ARM (tùy chọn)

1. Nếu có Windows runner `W1` được phép dùng, thêm step như phần 7.3.
2. Không chạy lệnh Linux `uname` trong Windows step.
3. Nếu có Linux Docker ARM runner, dùng `self.hosted` + `linux.arm64` + custom label thực tế; xác minh image có ARM.
4. Đối chiếu OS/CPU và queue; ghi **NOT RUN** với nền tảng không có runner.

### 14.5. Phần E — Đánh giá bảo mật

1. Kiểm tra repo lab không chứa production secrets; không in env/token.
2. Xác định liệu một PR từ repo khác/fork có thể gửi code tới runner hay không; không thử chạy code không tin cậy trên host có quyền cao.
3. Trình bày vì sao label `env.prod` không phải permission.
4. Đề xuất biện pháp tách pool **CI lab** và **deployment**.
5. Kiểm tra branch restrictions/merge checks còn được tôn trọng; không lấy status `Successful` của commit cũ làm bằng chứng cho source mới.

### 14.6. Mẫu báo cáo

~~~text
Workspace / Repository: ...
Branch / PR / source commit: ...
Runner scope: Repository / Workspace / Unknown
Runner names, types, labels (không ghi token): ...
Expected selected runner by step: ...
YAML step names and runs-on: ...
Pipeline run/build number: ...
Actual platform / runner: ...
Runner Online / Queue / Offline: ...
Smoke test: PASS / FAIL / NOT RUN
AND-label mismatch check: PASS / EXPECTED ONLY / NOT RUN
Windows/ARM optional: PASS / FAIL / NOT RUN
Secret, PR/fork and network boundary reviewed: ...
Merge checks/build status: ...
Root cause if routing failed: ...
Owner / action / next verification: ...
~~~

### 14.7. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Đúng nhãn** | Biết platform labels và quy tắc đặt custom labels. |
| **Đúng cấp YAML** | `runs-on` được khai báo trong step; hosted step không cần self-hosted label. |
| **Đúng logic** | AND-match tất cả labels, không hiểu nhầm OR/fallback. |
| **Đúng loại runtime** | Phân biệt Linux Docker, Linux Shell, ARM, Windows và macOS. |
| **Đúng phạm vi** | Hiểu repository runner khác workspace runner. |
| **Đúng chẩn đoán** | Tách lỗi no matching runner, offline, queue/busy, wrong shell. |
| **Đúng bảo mật** | Không coi labels là access-control hoặc cấp secret rộng. |
| **Đúng bằng chứng** | Ghi build ID, SHA, actual/expected; không tuyên bố đã chạy khi NOT RUN. |

## 15. Quy trình thiết kế routing cho một nhóm thực tế

Trước khi tạo thêm labels, lập bảng:

| Câu hỏi | Quyết định cần ghi |
| --- | --- |
| Step cần chạy trên platform nào? | Linux Docker x86_64, ARM64, Linux Shell, Windows hay macOS? |
| Tại sao không dùng Atlassian-hosted? | Toolchain, network, OS, tài nguyên, chính sách hay dữ liệu? |
| Repository hay workspace runner? | Phạm vi chia sẻ, owner và trust level. |
| Những năng lực nào phải đồng thời có? | Tập nhãn AND nhỏ nhất nhưng đủ chính xác. |
| Có bao nhiêu runners giống nhau? | High availability, queue time, concurrency. |
| Step có thể chạy PR chưa tin cậy không? | Sandbox, network segmentation, secrets/no-secrets. |
| Có cần deployment permission không? | Thiết lập riêng ở môi trường đích, không coi `env.prod` là gate. |
| Có phần mềm/kiến trúc đặc thù? | Image/toolchain/OS/driver và smoke check thực tế. |
| Các steps chia sẻ dữ liệu thế nào? | Artifacts/cache/registry phù hợp; không dựa trên state host. |
| Khi runner offline? | Owner, cảnh báo, capacity dự phòng, cách retry trên cùng SHA. |
| Khi đổi custom label? | Review YAML ở các repos dùng runner, kế hoạch chuyển đổi. |
| Runner version thay đổi? | Smoke tests, changelog và rollback theo môi trường. |

**Gợi ý thực tế:** Bắt đầu với **một nhãn platform + một custom capability** cho mỗi pool, sau đó chỉ thêm labels khi có nhu cầu định tuyến cụ thể. Quá nhiều nhãn làm cấu hình khó khớp và tăng số lỗi “không có runner phù hợp”.

## 16. Checklist vận hành và review YAML trước khi merge

- [ ] `runs-on` nằm ở **step** đúng, không bị đặt sai mức indent.
- [ ] Có `self.hosted` và **platform label đúng** cho mọi self-hosted step.
- [ ] Tất cả custom labels đều tồn tại trên ít nhất một runner hợp lệ và **Online**.
- [ ] Không dùng hai platform labels như điều kiện OR.
- [ ] Runner thuộc đúng repository hoặc workspace có thể phục vụ repo.
- [ ] Nếu step chạy trong container, Docker image hỗ trợ OS/architecture.
- [ ] Nếu step chạy trực tiếp trên shell, host có dependencies và không có scripts gây thay đổi system-wide ngoài chủ đích.
- [ ] `runs-on` không được dùng như sự thay thế cho deployment ACL, branch restrictions hoặc review.
- [ ] PR không tin cậy không được chạy với production secret/runner đặc quyền.
- [ ] Có đủ capacity/concurrency để các bước bắt buộc không kẹt queue kéo dài.
- [ ] Đã kiểm tra logs và build status trên **commit SHA hiện tại** của PR.
- [ ] Không chia sẻ secret trong artifacts, cache, hostname dumps hoặc registration commands.
- [ ] Có owner runner, quy trình cập nhật runtime và xử lý khi Offline.
- [ ] Đã chạy smoke test hoặc ghi rõ `NOT RUN` và lý do.

## 17. Ghi nhớ

- **`runs-on` là bộ chọn runner cho từng step**, không phải pipeline trigger hay cơ chế cấp quyền.
- Bộ nhãn yêu cầu được so theo **AND**: runner phải có **tất cả** labels; không có OR/fallback theo thứ tự.
- Dùng `self.hosted` cộng **platform label chuẩn**: `linux`, `linux.shell`, `linux.arm64`, `windows` hoặc `macos`. Nếu bỏ platform label, có thể mặc định tìm Linux Docker và không chọn đúng shell/Windows/macOS.
- Custom labels giúp mô tả pool/capability, nhưng phải theo cú pháp chữ thường/số/dấu chấm và nhãn có thật.
- Runner có thể đăng ký ở **repository** hoặc **workspace**; cùng custom label không bảo đảm hai runner có cùng quyền hay network.
- **Step không có `runs-on`** thường chạy trên hạ tầng Atlassian; pipeline có thể trộn hosted và self-hosted steps.
- Nếu **không có online runner khớp**, step có thể fail; nếu **runner phù hợp đang bận**, step có thể queue. Hai lỗi cần xử lý khác nhau.
- Linux Docker khác **Linux Shell/Windows/macOS Shell** về image, runtime, toolchain, shared host state và các tính năng được hỗ trợ.
- **Runner label không phải security boundary**: môi trường production phải được bảo vệ bằng quyền, IAM/role, network isolation, secrets handling và review/merge checks.
- Để xác minh định tuyến, ghi **runner type/labels, run ID, source SHA, queue và logs**. Không suy runner đã chạy chỉ từ tên nhãn trong YAML.

## Tài liệu tham khảo chính thức

- [Atlassian — Runners (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/)
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Atlassian — Step options: runs-on](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/)
- [Atlassian — Set up and use runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/)
- [Atlassian — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Atlassian — Set up runners for Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Atlassian — Set up runners for macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Atlassian — Bitbucket runners comparison](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Atlassian — No online runner matches the required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/)
- [Atlassian — Self-hosted runner configuration error](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-build-error-with-respect-to-self-hosted-runners-configuration/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
