# Giới hạn quyền process và working directory

Một process chạy thay mặt ứng dụng có thể đọc file, ghi dữ liệu, mở kết nối mạng, tạo process con và gọi chương trình hệ thống trong phạm vi quyền của identity đang chạy. Nếu process xử lý dữ liệu không tin cậy mà dùng tài khoản quá đặc quyền hoặc làm việc trong thư mục không được kiểm soát, một lỗi injection, lỗi parser hay file độc hại có thể lan rộng thành truy cập trái phép trên máy chủ.

Giới hạn quyền process và working directory là lớp bảo vệ ở hệ điều hành cho các luồng xử lý shell, upload, chuyển đổi tài liệu, giải nén, quét file, tạo báo cáo và tác vụ nền. Ứng dụng cần chạy bằng identity riêng có quyền tối thiểu, dùng thư mục làm việc được cấu hình rõ ràng, tách vùng chỉ đọc khỏi vùng ghi và giới hạn tài nguyên. Các kiểm soát này giảm tác động khi một lệnh hoặc thư viện xử lý dữ liệu không tin cậy bị khai thác.

## 1. Vì sao quyền của process quan trọng?

Process kế thừa danh tính và quyền truy cập từ cách nó được khởi chạy. Trên Linux/Unix, quyền thường phụ thuộc UID, GID, supplementary groups, capabilities và chính sách MAC như SELinux/AppArmor. Trên Windows, quyền phụ thuộc tài khoản dịch vụ, access token, group membership, ACL và các cơ chế cô lập như restricted token hoặc Job Object.

Nếu ứng dụng web chạy bằng `root`, `LocalSystem` hoặc tài khoản quản trị, mọi lỗi thực thi lệnh, xử lý file hay thư viện native có thể có phạm vi ảnh hưởng rất lớn. Một worker chỉ cần đọc file upload và ghi kết quả chuyển đổi không nên có quyền đọc secret của dịch vụ khác, sửa mã ứng dụng hoặc quản trị hệ điều hành.

Nguyên tắc least privilege:

- Chạy mỗi service hoặc nhóm workload bằng một identity riêng khi có thể.
- Chỉ cấp quyền đọc/ghi/thực thi trên những thư mục và tài nguyên cần cho nhiệm vụ.
- Không cấp quyền quản trị, quyền ghi vào thư mục mã ứng dụng hoặc quyền truy cập secret không liên quan.
- Tách quyền của web/API process, worker xử lý file, scheduler và tác vụ quản trị.
- Hạn chế quyền mạng, thiết bị, socket, database và khả năng tạo process con theo nhu cầu thực tế.
- Rà soát group membership, ACL, capabilities và quyền được thừa kế sau mỗi thay đổi triển khai.

Validation input và tránh shell injection vẫn là kiểm soát bắt buộc. Least privilege là lớp giảm tác động nếu một lớp khác thất bại; nó không biến lệnh ghép chuỗi thành an toàn.

## 2. Dùng identity riêng, không chạy service bằng tài khoản đặc quyền

Với worker xử lý tài liệu, có thể tạo tài khoản hệ điều hành riêng như `document-worker`. Tài khoản này chỉ cần quyền đọc file đầu vào trong vùng staging, ghi file kết quả vào thư mục job và gọi đúng executable đã được triển khai.

Tránh dùng chung tài khoản có quyền rộng cho nhiều service. Nếu API server và worker cùng chạy dưới một identity, một lỗi trong worker có thể thừa hưởng quyền của API server, bao gồm đọc cấu hình hoặc credential mà worker không cần.

Trên Linux:

- Chọn UID/GID không đăng nhập tương tác và không thuộc các group đặc quyền.
- Không thêm worker vào `sudo`, `docker`, `disk` hoặc group hệ thống chỉ để giải quyết tiện lợi vận hành.
- Nếu không cần capability đặc biệt, chạy với capability rỗng; nếu cần, chỉ cấp capability cụ thể.
- Không chạy binary setuid hoặc dùng `sudo` với tham số có nguồn từ request.

Trên Windows:

- Dùng virtual service account, service SID, gMSA hoặc tài khoản dịch vụ riêng theo mô hình triển khai.
- Cấp NTFS ACL cho đúng thư mục cần đọc/ghi; tránh quyền Modify/Full Control trên toàn bộ ổ đĩa.
- Không chạy service bằng `LocalSystem` hoặc tài khoản Administrator nếu chức năng không cần quyền đó.
- Cân nhắc restricted service token, AppContainer hoặc Windows Job Object khi phù hợp với loại workload.

Tài khoản dịch vụ phải có vòng đời quản lý rõ ràng: owner, quyền, secret, rotation, log và quy trình thu hồi. Không nhúng mật khẩu tài khoản dịch vụ vào script hoặc file cấu hình có thể đọc bởi người dùng ứng dụng.

## 3. Working directory là một phần của ranh giới tin cậy

Working directory (CWD) là thư mục hiện hành mà process dùng để diễn giải đường dẫn tương đối. Nó ảnh hưởng đến thao tác mở file, tạo file, nạp cấu hình, tìm module, ghi log và chạy chương trình con.

Nếu không chỉ định CWD, process có thể kế thừa thư mục từ service manager, shell khởi chạy hoặc thư mục của một request/job trước đó. Hành vi này dễ thay đổi giữa môi trường local, staging và production.

Các rủi ro khi CWD không được kiểm soát:

- Chương trình đọc nhầm file cấu hình hoặc file dữ liệu từ thư mục không dự kiến.
- Output được ghi vào thư mục mã nguồn, thư mục public hoặc vị trí có thể bị tải trực tiếp.
- Một file do người dùng tạo có tên trùng với file mà chương trình tìm tương đối, gây shadowing hoặc nạp nhầm nội dung.
- Tác vụ giải nén hoặc chuyển đổi ghi file ra ngoài vùng làm việc.
- Process con kế thừa CWD không phù hợp và dùng đường dẫn tương đối ngoài ý muốn.

Đặt CWD rõ ràng trong cấu hình service và trong mỗi lần tạo process con. Dùng đường dẫn tuyệt đối cho executable và những file cấu hình quan trọng. Không dùng thư mục upload hoặc thư mục do người dùng ghi được làm CWD của process đặc quyền.

## 4. Tách thư mục code, input, temporary và output

Một bố cục điển hình tách các vùng theo quyền:

~~~text
/srv/app/
  bin/                 # executable và code; runtime không được ghi
  config/              # cấu hình; chỉ identity quản trị được sửa
  staging/             # file đầu vào đã tiếp nhận; quyền đọc giới hạn
  jobs/
    <job-id>/          # thư mục riêng cho từng job, không dùng chung
  output/              # kết quả đã kiểm tra, quyền đọc theo ứng dụng
  logs/                # log do hệ thống quản lý
~~~

Mục tiêu của cách tách:

- Code và cấu hình không bị ghi đè bởi process xử lý dữ liệu.
- File đầu vào không được thực thi hoặc phục vụ trực tiếp từ web root.
- Mỗi job có thư mục riêng, tránh job này đọc/ghi file của job khác.
- Temporary data có thể được dọn sau khi hoàn tất hoặc hết hạn.
- Output chỉ được chuyển sang vùng công bố sau khi kiểm tra nội dung và quyền.

Thư mục cha cần có owner và permission phù hợp. Ví dụ trên Linux, vùng job có thể thuộc identity worker với quyền truy cập chỉ cho owner; thư mục cấu hình thuộc tài khoản triển khai và chỉ cho worker quyền đọc nếu cần. Trên Windows, dùng ACL tương đương thay vì dựa vào tên thư mục.

Không đặt vùng ghi tạm trong thư mục chứa executable hoặc thư mục web public. Nếu cần tải output, dùng endpoint có authorization để stream file từ vùng lưu trữ riêng.

## 5. Tạo working directory riêng cho từng job

Không dùng một thư mục chung có quyền ghi cho tất cả request nếu các job có thể chạy đồng thời hoặc có mức tin cậy khác nhau. Tạo thư mục ngẫu nhiên, giới hạn quyền truy cập và dọn dẹp sau khi job kết thúc.

Ví dụ Node.js trên hệ thống POSIX:

~~~js
import { mkdtemp, chmod, rm } from 'node:fs/promises';
import { join } from 'node:path';

const jobsRoot = '/srv/app/jobs';
const jobDir = await mkdtemp(join(jobsRoot, 'job-'));

try {
  await chmod(jobDir, 0o700);
  // Đặt input/output của đúng job trong jobDir.
  await runJob({ cwd: jobDir });
} finally {
  await rm(jobDir, { recursive: true, force: true });
}
~~~

`jobsRoot` phải là thư mục cố định do quản trị viên tạo và có quyền phù hợp; không lấy nó từ request. `mkdtemp` tạo tên thư mục duy nhất, còn quyền thực tế cần được xác minh theo runtime/OS. Dọn dẹp chỉ thực hiện trên đường dẫn job đã tạo và xác nhận thuộc jobs root; không xây đường dẫn xóa từ input người dùng.

Nếu job cần giữ output, chuyển file đã kiểm tra sang storage đích bằng thao tác có kiểm soát trước khi dọn working directory. Có thể đặt quota và thời gian sống tối đa cho thư mục job để tránh tích tụ file tạm.

## 6. CWD không thay thế kiểm tra đường dẫn

Đặt CWD vào thư mục an toàn không ngăn được mọi path traversal. Đường dẫn tuyệt đối như `/etc/...` hoặc `C:\...` vẫn có thể trỏ ra ngoài CWD nếu process có quyền; `..` có thể đi lên thư mục cha; symbolic link hoặc reparse point có thể dẫn sang vị trí khác.

Khi nhận tên file hoặc relative path từ người dùng:

- Ưu tiên sinh tên file nội bộ ngẫu nhiên và lưu tên gốc riêng như metadata.
- Chỉ chấp nhận một tập ký tự/format tên cần thiết; từ chối separator và control character nếu field chỉ là filename.
- Resolve đường dẫn dự kiến dưới một base directory cố định và xác minh kết quả vẫn nằm trong vùng cho phép.
- Không theo symbolic link/reparse point ngoài chính sách; dùng API mở file an toàn phù hợp nền tảng khi có nguy cơ race.
- Dùng thao tác tạo file độc quyền để tránh ghi đè file đã tồn tại.
- Giữ quyền filesystem tối thiểu để ngay cả khi kiểm tra path có lỗi, process cũng không thể ghi vào vùng nhạy cảm.

Ví dụ kiểm tra containment cơ bản trong Node.js:

~~~js
import path from 'node:path';

function resolveUnder(baseDir, relativeName) {
  if (typeof relativeName !== 'string' || path.isAbsolute(relativeName)) {
    throw new Error('Expected a relative path');
  }

  const base = path.resolve(baseDir);
  const target = path.resolve(base, relativeName);
  const relative = path.relative(base, target);

  if (relative === '' || relative === '..' ||
      relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative)) {
    throw new Error('Path escapes the allowed directory');
  }

  return target;
}
~~~

Đây là kiểm tra containment ở mức đường dẫn đã chuẩn hóa, không giải quyết hoàn toàn symbolic link, reparse point hoặc race giữa lúc kiểm tra và lúc mở file. Với file không tin cậy, kết hợp tên do server sinh, thư mục riêng, quyền OS và API mở file chống symlink phù hợp nền tảng. Không coi `path.resolve` là sandbox.

## 7. Khởi chạy process con với CWD và môi trường cố định

Khi gọi chương trình hệ thống, dùng API nhận executable và argument array riêng; tránh tạo một command string để shell phân tích. Chỉ định executable bằng đường dẫn tuyệt đối, `shell: false`, CWD cố định và environment allowlist.

Ví dụ Node.js:

~~~js
import { spawn } from 'node:child_process';

const child = spawn(
  '/usr/local/libexec/document-worker',
  ['--input', inputPath, '--output', outputPath],
  {
    cwd: jobDir,
    shell: false,
    env: {
      PATH: '/usr/bin:/bin',
      LANG: 'C.UTF-8',
      HOME: '/var/empty/document-worker',
      TMPDIR: jobDir
    },
    stdio: ['ignore', 'pipe', 'pipe']
  }
);
~~~

`inputPath`, `outputPath` và `jobDir` phải được tạo/kiểm tra từ server-side job state, không ghép tùy ý từ request. `PATH`, `HOME`, `TMPDIR` và locale được đặt tường minh để giảm ảnh hưởng từ môi trường kế thừa. Tùy công cụ, có thể cần thêm biến môi trường cố định; chỉ thêm biến thật sự cần.

Trên POSIX, Node.js `spawn` hỗ trợ `uid` và `gid` trong options ở những môi trường phù hợp, nhưng việc đổi identity có thể cần quyền của process cha. Ưu tiên khởi chạy service ngay từ đầu bằng tài khoản không đặc quyền qua service manager; nếu cần worker có identity khác, dùng supervisor hoặc cơ chế hệ điều hành được quản lý rõ ràng. Trên Windows, cấu hình service/task identity và ACL thay vì dựa vào `uid`/`gid` của POSIX.

Không truyền `PATH`, `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS`, `HOME` hoặc biến điều khiển runtime từ request. Environment kế thừa có thể thay đổi executable được tìm thấy, module được nạp, thư viện native hoặc file cấu hình.

## 8. Giới hạn quyền ghi và umask

Process thường không cần quyền ghi ở mọi nơi nó có quyền đọc. Hãy chỉ cấp write permission cho vùng job, output hoặc cache cụ thể. Code, binary, thư viện, cấu hình và secret nên ở vùng chỉ đọc đối với runtime.

Trên POSIX, `umask` giới hạn quyền mặc định khi tạo file/directory. Một service có thể đặt umask chặt như `077` để file mới chỉ cho owner truy cập theo mode yêu cầu, sau đó cấu hình group access có chủ đích nếu cần. `umask` không sửa quyền của file đã tồn tại và không thay thế chmod/ACL.

Ví dụ cấu hình systemd cho worker chuyên biệt:

~~~ini
[Service]
User=document-worker
Group=document-worker
WorkingDirectory=/srv/app/jobs
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/srv/app/jobs /srv/app/output
CapabilityBoundingSet=
~~~

Đây là ví dụ hardening cần điều chỉnh theo service thực tế. Các thư mục phải tồn tại và có owner/permission phù hợp; `ReadWritePaths` chỉ mở vùng ghi cần thiết khi `ProtectSystem=strict` được bật. `CapabilityBoundingSet=` rỗng loại bỏ Linux capabilities; nếu ứng dụng cần capability cụ thể, cấp đúng capability đó thay vì bỏ toàn bộ kiểm soát. Kiểm thử service sau khi bật sandbox vì một số ứng dụng cần đọc socket, thư viện hoặc thư mục runtime bổ sung.

## 9. Giới hạn khả năng của process và process con

Một process bị khai thác có thể tạo thêm process, mở nhiều file, tiêu thụ CPU/bộ nhớ hoặc giữ kết nối lâu. Giới hạn quyền filesystem chưa đủ để ngăn cạn tài nguyên.

Cân nhắc giới hạn:

- CPU time hoặc CPU quota.
- Memory và swap.
- Số process/thread và số file descriptor/handle.
- Thời gian chạy của job và thời gian chờ I/O.
- Kích thước file input/output và tổng dung lượng thư mục job.
- Số job đồng thời trên mỗi user/tenant.
- Network egress và quyền truy cập socket.

Trên Linux, cgroups/systemd có thể giới hạn CPU, memory, task và I/O; seccomp có thể giảm tập system call; SELinux/AppArmor có thể giới hạn truy cập tài nguyên theo policy. Trên Windows, Job Object có thể đặt giới hạn process, memory và thời gian CPU; ACL và token restriction giới hạn tài nguyên được truy cập.

Timeout ở ứng dụng cần kết thúc cả process group/job tree khi công cụ tạo subprocess. Chỉ dừng process cha có thể để process con tiếp tục chạy. Dùng cơ chế supervisor phù hợp nền tảng và xác nhận trạng thái kết thúc trước khi dọn thư mục job.

## 10. Container và sandbox là lớp bổ sung

Container có thể giúp tách filesystem, process namespace, network và resource limits, nhưng không tự động bảo đảm an toàn. Không chạy container bằng root nếu không cần; drop capabilities, dùng read-only root filesystem, mount đúng thư mục job, giới hạn CPU/memory/PIDs và đặt network policy.

Tránh mount Docker socket, host filesystem rộng hoặc secret của host vào worker không tin cậy. Container chia sẻ kernel với host; với workload có rủi ro cao hoặc cần ranh giới mạnh hơn, cân nhắc sandbox/VM hoặc dịch vụ xử lý tách biệt.

Working directory bên trong container vẫn cần được đặt rõ ràng. Một container có CWD an toàn nhưng được mount `/host` read-write rộng vẫn có quyền ghi vào host theo mount và UID mapping.

## 11. Quy trình vận hành file và job an toàn

Một pipeline xử lý file có thể theo các bước:

1. API xác thực người gửi và kiểm tra quyền upload.
2. File được ghi vào staging với tên do server sinh, không nằm trong web root.
3. Worker chuyên biệt nhận job ID, xác minh ownership và đọc đúng file staging.
4. Worker chạy trong identity riêng, CWD riêng, filesystem write scope và resource quota giới hạn.
5. Output được ghi vào thư mục job riêng, sau đó kiểm tra định dạng, kích thước và kết quả.
6. Service có quyền công bố chuyển output đã kiểm tra sang storage đích.
7. Dọn input/output tạm theo retention policy và ghi audit event cần thiết.

Tách worker khỏi API server giúp giảm quyền của thành phần xử lý định dạng phức tạp. Nếu worker bị khai thác, attacker vẫn bị giới hạn bởi identity, mount, CWD, network policy và quota của worker.

## 12. Logging và xử lý lỗi

Log nên ghi job ID, executable đã cấu hình, thời gian chạy, exit code, resource limit bị chạm và kết quả xử lý. Không ghi toàn bộ environment, command chứa secret, nội dung file hoặc token. Output từ process con là dữ liệu không tin cậy; khi hiển thị trên dashboard, render như text và giới hạn độ dài.

Không đưa stack trace, đường dẫn secret hoặc chi tiết ACL vào response client. Khi process thất bại, lưu mã lỗi nội bộ và trả thông báo chung có request/job ID. Dọn thư mục tạm theo đường dẫn đã tạo và không dùng đường dẫn từ log/request để xóa file.

Theo dõi các dấu hiệu bất thường như worker cố ghi ngoài job directory, tạo quá nhiều process, mở kết nối mạng không cần thiết, dùng CPU/memory quá mức hoặc liên tục thất bại khi truy cập file. Audit quyền và cấu hình working directory sau thay đổi service account hoặc deployment.

## 13. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Chạy web/worker bằng root hoặc LocalSystem | Một lỗi có thể chiếm quyền rộng trên host | Identity riêng, quyền tối thiểu |
| Dùng chung identity cho nhiều service | Lỗi ở một service truy cập tài nguyên service khác | Tách service account và ACL |
| Không đặt CWD | Hành vi phụ thuộc nơi service manager/shell khởi chạy | Cấu hình WorkingDirectory rõ ràng |
| Dùng thư mục upload làm CWD | File người dùng có thể shadow config/module hoặc ảnh hưởng file tương đối | CWD riêng do server quản lý |
| Ghi output vào code/web root | Có thể ghi đè code hoặc phục vụ file chưa kiểm tra | Tách code, staging, job và output |
| Nghĩ CWD ngăn `../` hoặc absolute path | Path traversal và symlink vẫn có thể thoát thư mục | Kiểm tra containment, chống symlink và giới hạn quyền OS |
| Kế thừa toàn bộ environment | PATH/runtime variables có thể thay đổi executable hoặc module | Environment allowlist |
| Chỉ kill process cha | Process con có thể tiếp tục chạy | Quản lý process group/job tree |
| Coi container là ranh giới tuyệt đối | Mount, capability hoặc socket rộng có thể mở đường về host | Drop quyền, read-only mounts và sandbox phù hợp |

## 14. Checklist triển khai

- [ ] Chạy mỗi service/worker bằng identity riêng và không đặc quyền.
- [ ] Rà soát UID/GID, supplementary groups, Windows token, service SID và ACL.
- [ ] Không cấp quyền quản trị, sudo, capability hoặc quyền truy cập secret không cần thiết.
- [ ] Cấu hình working directory tuyệt đối, tồn tại sẵn và do hệ thống quản lý.
- [ ] Tách code/config read-only khỏi staging, job temp và output writable.
- [ ] Tạo thư mục riêng cho từng job với quyền owner-only hoặc ACL tương đương.
- [ ] Dùng tên file do server sinh; kiểm tra path containment và xử lý symlink/reparse point.
- [ ] Dùng executable tuyệt đối, argument array, `shell: false` và environment allowlist.
- [ ] Giới hạn file, CPU, memory, process count, thời gian chạy và network egress.
- [ ] Đảm bảo timeout kết thúc cả process tree trước khi dọn job directory.
- [ ] Cân nhắc systemd hardening, SELinux/AppArmor, seccomp, Windows Job Object hoặc container sandbox.
- [ ] Không mount host filesystem/socket/secret rộng vào worker.
- [ ] Log job ID và kết quả đã redaction; coi stdout/stderr là dữ liệu không tin cậy.
- [ ] Kiểm thử quyền thực tế bằng identity runtime, không chỉ kiểm tra cấu hình trên giấy.

Giới hạn quyền process và working directory giúp thu hẹp phạm vi tài nguyên mà một lỗi xử lý dữ liệu không tin cậy có thể chạm tới. Hãy chạy workload bằng identity riêng, đặt CWD và thư mục job rõ ràng, giữ code/config ở chế độ chỉ đọc, giới hạn filesystem và tài nguyên, đồng thời quản lý cả process con. Kết hợp các biện pháp hệ điều hành này với input validation, parameterized command execution và kiểm soát file sẽ giảm đáng kể tác động của lỗi injection hoặc parser.
