# Thử lỗi thiếu phụ thuộc, thiếu quyền hoặc cạn hạn mức trong môi trường cô lập

Một chương trình có thể chạy bình thường trong môi trường phát triển nhưng thất bại khi thiếu một thư viện, không có quyền truy cập file hoặc chạm giới hạn tài nguyên. Ba tình huống này đôi khi tạo ra cùng một biểu hiện bên ngoài: request thất bại, worker dừng hoặc process không khởi động. Muốn chẩn đoán đúng, cần tạo từng lỗi một cách có kiểm soát, quan sát bằng chứng ở đúng lớp runtime và khôi phục môi trường sau mỗi lần thử.

Bài thực hành này dựng ba tình huống độc lập:

1. **Thiếu phụ thuộc:** ứng dụng không tìm thấy hoặc không nạp được một dependency cần thiết.
2. **Thiếu quyền:** process có identity hợp lệ nhưng không được phép thực hiện một thao tác trên resource.
3. **Cạn hạn mức:** ứng dụng đã dùng hết quota hoặc concurrency capacity được cấp, nên yêu cầu tiếp theo phải chờ hoặc bị từ chối.

Mục tiêu không phải làm hỏng máy hoặc gây quá tải thật. Các lỗi được tạo trong workspace dùng một lần, mock dependency, test identity/ACL và quota giả lập có giới hạn. Người học sẽ so sánh trạng thái trước/sau, đọc error domain, log, trace và metric, sau đó khôi phục trạng thái ban đầu.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các bài lab có thể triển khai bằng bất kỳ ngôn ngữ hoặc công cụ nào; trọng tâm là hành vi của process, loader, OS permission, resource manager và supervisor.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Phân biệt dependency missing, dependency incompatible và lỗi quyền khi nạp dependency.
- Phân biệt file không tồn tại với file tồn tại nhưng caller không được phép truy cập.
- Giải thích identity của process, owner, ACL và effective permission.
- Phân biệt quota exhausted, concurrency limit, queue full và resource leak.
- Đọc thông tin lỗi cùng process identity, resolved path, resource name và operation.
- Dùng metric để xác định pool/quota đang bão hòa.
- Kiểm tra hành vi chờ, timeout, reject và backpressure.
- Khôi phục dependency, permission và quota về trạng thái baseline.
- Viết báo cáo sự cố có bằng chứng và giả thuyết nguyên nhân.

## 2. Phạm vi và nguyên tắc an toàn của lab

Thực hiện trong môi trường dùng một lần: thư mục lab riêng, container thử nghiệm không có mount nhạy cảm hoặc VM dùng cho học tập. Không chạy các bước gây lỗi trên production, máy dùng chung hoặc process có dữ liệu thật.

Các giới hạn bắt buộc:

- Dùng dependency giả hoặc bản sao trong thư mục lab; không gỡ package hệ thống.
- Dùng tài khoản thử nghiệm không có quyền quản trị; không thay ACL của thư mục hệ thống.
- Chỉ đổi quyền trên thư mục lab đã tạo riêng và ghi lại trạng thái ban đầu.
- Dùng quota giả lập hoặc giới hạn logic nhỏ; không làm cạn RAM, disk, file descriptor hay connection của host.
- Không dùng secret thật, endpoint production hoặc dữ liệu cá nhân.
- Giữ network ở chế độ offline/mock nếu bài không cần giao tiếp mạng.
- Đặt timeout cho mọi bước chờ và có lệnh/đường đi khôi phục rõ ràng.
- Dừng lab nếu đường dẫn hoặc identity không đúng với môi trường thử nghiệm.

Nếu không thể tạo một test identity hoặc ACL riêng an toàn, dùng mock permission provider. Mục tiêu là quan sát semantics AccessDenied, không phải thử vượt quyền trên máy thật.

## 3. Mô hình workspace thử nghiệm

Dùng một workspace riêng với cấu trúc khái niệm:

~~~text
runtime-fault-lab/
  app/
    launcher
    application-config/
  dependencies/
    available/
    empty/
  data/
    input/
  output/
    allowed/
    restricted/
  reports/
  fixtures/
    dependency-manifest
    permission-policy
    quota-policy
  evidence/
~~~

Ý nghĩa:

- app/: chương trình mẫu và cấu hình lab.
- dependencies/available/: dependency giả lập có sẵn.
- dependencies/empty/: vị trí cố ý không có dependency.
- data/: input không nhạy cảm.
- output/allowed/: nơi test identity được phép ghi.
- output/restricted/: nơi test identity không được phép ghi.
- fixtures/: cấu hình fault injection và quota giả.
- evidence/: log, metric snapshot và ghi chú từng lần chạy.

Đường dẫn thực tế tùy OS. Không dùng một thư mục chung như thư mục home hoặc thư mục cài phần mềm làm workspace lab.

## 4. Chuẩn bị baseline trước khi gây lỗi

Chạy ứng dụng với dependency hiện diện, quyền hợp lệ và quota còn trống. Ghi lại:

- Build/artifact identity và runtime version.
- OS, architecture và process identity.
- Command/configuration đã redact.
- Dependency path và version được resolve.
- Thư mục làm việc và effective output path.
- Kết quả một operation thành công.
- Exit code hoặc operation status.
- Thời gian xử lý và số resource đang sử dụng.
- Log/trace correlation ID.

Baseline cần chứng minh chương trình hoạt động trước khi bật fault injection. Nếu baseline đã lỗi, không tiếp tục các bài fault; hãy sửa lab setup trước.

Ví dụ kết quả baseline:

~~~text
run_id: baseline-01
dependency: renderer 2.4 (lab-local)
process_identity: lab-worker
output: allowed/report.txt
permission: write allowed
quota: active=0, max_active=2
operation: completed
result: success
~~~

Các giá trị chỉ là ví dụ. Trong báo cáo thật, ghi đúng dữ liệu mà lab của bạn quan sát được.

## 5. Mẫu ghi nhận cho mỗi lần thử

Mỗi fault nên có một bản ghi gồm:

| Trường | Nội dung |
| --- | --- |
| Scenario | dependency-missing / permission-denied / quota-exhausted |
| Run ID | ID riêng cho lần chạy |
| Fault injected | Cơ chế gây lỗi và giá trị đã đổi |
| Expected result | Kết quả dự kiến |
| Observed result | Kết quả thực tế |
| Error domain/code | Loader, filesystem, authorization, quota hoặc application |
| Process identity | User/service identity và process/container |
| Resource | Dependency/path/quota được tác động |
| Evidence | Log, trace, metric hoặc status |
| Recovery | Cách đưa lab về baseline |
| Recovery verified | Kết quả kiểm tra sau khôi phục |

Không ghi secret hoặc toàn bộ environment vào evidence. Chỉ lưu các key cần thiết đã redact.

~~~mermaid
flowchart TD
    B["Run baseline"] --> F{"Choose one isolated fault"}
    F --> D["Dependency unavailable"]
    F --> P["Permission denied"]
    F --> Q["Quota exhausted"]
    D --> E["Collect evidence"]
    P --> E
    Q --> E
    E --> R["Restore lab state"]
    R --> V["Run baseline again"]
~~~

## 6. Lab A — Thiếu dependency

### 6.1. Mục tiêu

Tạo một lần khởi chạy mà ứng dụng cần dependency renderer nhưng resolver không tìm thấy package/module trong các vị trí được phép tìm kiếm.

Lab này giúp phân biệt:

- Dependency chưa được cài hoặc chưa được đóng gói.
- Resolver đang tìm sai thư mục.
- Dependency có mặt nhưng sai version.
- Dependency có mặt nhưng không tương thích ABI/architecture.
- Dependency bị từ chối do permission hoặc integrity policy.

Các nguyên nhân khác nhau có thể có thông báo gần giống nhau, vì vậy cần thu thập resolved path và rejection reason.

### 6.2. Chuẩn bị manifest và dependency giả

Dùng manifest trong workspace lab:

~~~text
application: sample-report
required_dependency:
  name: renderer
  version: ">= 2.4, < 3.0"
  architecture: current-process
  required: true
search_paths:
  - ./dependencies/available
~~~

Đặt một fixture dependency giả có metadata phù hợp trong dependencies/available/. Đây có thể chỉ là manifest/module stub nếu bài không cần thực thi native code.

Xác minh baseline resolver báo:

~~~text
dependency: renderer
resolved_path: runtime-fault-lab/dependencies/available/renderer
version: 2.4
compatibility: accepted
~~~

Không tải thư viện ngẫu nhiên từ Internet để làm fixture. Dùng stub do lab kiểm soát hoặc module mẫu đã được xác minh.

### 6.3. Gây lỗi missing dependency

Tạo fault bằng một trong các cách an toàn:

- Thay search path trong fixture để trỏ tới dependencies/empty/.
- Chọn profile dependency=missing trong test harness.
- Dùng một app-local package fixture khác không chứa renderer.

Không rename hoặc xóa thư viện hệ thống. Không sửa PATH/loader path toàn máy. Chỉ thay cấu hình trong workspace lab.

Khởi chạy cùng một operation như baseline và ghi lại resolver output.

### 6.4. Kết quả mong đợi

Một kết quả điển hình:

~~~text
run_id: dependency-missing-01
phase: dependency-resolution
dependency: renderer
required_version: >= 2.4, < 3.0
search_path: dependencies/empty
result: not-found
error: DEPENDENCY_NOT_FOUND
operation: not-started
~~~

Nếu dependency là bắt buộc, ứng dụng nên fail startup hoặc từ chối operation theo contract. Nó không nên âm thầm chọn một thư viện không liên quan chỉ vì tên gần giống.

### 6.5. Phân biệt not-found, incompatible và load failure

| Tình huống | Bằng chứng cần thấy | Hướng điều tra |
| --- | --- | --- |
| Not found | Không có candidate trong search path | Package layout, resolver path, deployment artifact |
| Version incompatible | Candidate có mặt nhưng version ngoài range | Manifest, lock/version policy |
| Architecture mismatch | Candidate có architecture khác process | Binary metadata, target platform |
| ABI/symbol mismatch | Module tìm thấy nhưng load/link thất bại | ABI, exported symbols, dependency chain |
| Permission denied | Candidate tồn tại nhưng process không đọc được | Identity, ACL, mount policy |
| Integrity rejected | Hash/signature/provenance không hợp lệ | Artifact source, signing policy |

Không gộp tất cả thành “thiếu thư viện”. Việc resolver tìm thấy file không có nghĩa loader có thể nạp file đó thành công.

### 6.6. Kiểm tra bằng chứng

Thu thập các thông tin sau:

- Dependency name và version requirement.
- Search path thực tế sau khi resolve relative path.
- Candidate đã kiểm tra và lý do bị từ chối.
- Architecture/ABI nếu có candidate.
- Process identity và quyền đọc file.
- Startup phase hoặc operation phase thất bại.
- Exit code/status và error domain.

Nếu log chỉ ghi module load failed, cần bật diagnostics phù hợp trong lab để xác định loader đang thất bại ở bước nào. Không bật verbose tracing toàn host khi không cần.

### 6.7. Khôi phục Lab A

1. Trả cấu hình search path về dependencies/available/.
2. Xác minh fixture renderer đúng version và integrity.
3. Chạy lại operation baseline.
4. Xác nhận resolver chọn đúng đường dẫn.
5. Xác nhận operation thành công.
6. Lưu hai lần chạy trước/sau vào evidence.

Khôi phục được xác nhận khi kết quả trở lại baseline, không chỉ khi thông báo lỗi biến mất.

## 7. Bài tập A mở rộng — Dependency có mặt nhưng không thể nạp

Sau khi hoàn thành missing dependency, đổi fixture sang một tình huống khác:

- Candidate có mặt nhưng version thấp hơn yêu cầu.
- Candidate đúng version nhưng sai architecture.
- Candidate không có symbol/ABI mà ứng dụng yêu cầu.
- Candidate bị integrity policy từ chối.

Với mỗi trường hợp, ghi lại điểm khác nhau trong resolver/loader diagnostics. Không dùng một binary hệ thống thật để cố tình gây crash; metadata fixture hoặc loader mock là đủ để thực hành phân loại.

Câu hỏi cần trả lời:

1. Resolver có tìm thấy candidate không?
2. Candidate bị loại ở bước version, architecture, ABI hay integrity?
3. Process đã bắt đầu thực thi module chưa?
4. Lỗi xảy ra ở startup hay lúc lazy-load?
5. Có thể fallback sang implementation khác không, và fallback đó có được policy cho phép không?

## 8. Lab B — Thiếu quyền truy cập

### 8.1. Mục tiêu

Tạo một thao tác file hợp lệ về mặt cú pháp nhưng bị OS access control từ chối vì process identity không có quyền cần thiết.

Phải phân biệt:

- File/directory không tồn tại.
- Path resolve tới một object khác dự kiến.
- Process không có quyền đọc/ghi/traverse.
- Resource bị sandbox, mount hoặc policy khác chặn.
- File đang bị lock hoặc share mode không cho phép thao tác.

Lab này không yêu cầu nâng quyền hay vượt ACL. Ta cố ý chạy dưới một test identity có quyền hạn chế.

### 8.2. Chuẩn bị identity và thư mục thử nghiệm

Tạo hoặc chọn một identity dùng riêng cho lab, ví dụ lab-worker. Identity này không thuộc nhóm administrator/root và không được dùng ngoài workspace thử nghiệm.

Chuẩn bị hai thư mục:

- output/allowed/: cho phép lab-worker tạo file.
- output/restricted/: không cấp quyền ghi cho lab-worker.

Giữ một tài khoản quản lý lab riêng để tạo cấu trúc và khôi phục ACL. Ghi lại owner, ACL/effective permissions và đường dẫn canonical trước khi thử.

Nếu không có quyền tạo identity riêng, dùng permission-policy mock trong test harness. Không đổi quyền thư mục thật đang được ứng dụng khác sử dụng.

### 8.3. Positive control

Trước khi gây lỗi, chạy dưới lab-worker và ghi vào output/allowed/.

Kết quả mong đợi:

~~~text
identity: lab-worker
operation: create output/allowed/report.txt
authorization: allowed
filesystem_result: success
~~~

Positive control chứng minh process có thể thực hiện thao tác tương tự ở một resource được cấp quyền. Nếu cả allowed và restricted đều thất bại, có thể vấn đề nằm ở path, identity, mount hoặc cấu hình lab chứ chưa chắc là ACL của restricted directory.

### 8.4. Gây lỗi permission denied

Giữ nguyên executable, input, command và identity. Chỉ đổi target từ output/allowed/ sang output/restricted/.

Chạy thao tác ghi một file nhỏ, duy nhất trong workspace lab. Không dùng recursive permission change và không sửa quyền của parent/system directory.

Kết quả mong đợi:

~~~text
identity: lab-worker
operation: create output/restricted/report.txt
authorization: denied
error: ACCESS_DENIED
write_result: failed
~~~

Trên OS thực tế, lỗi có thể được biểu diễn thành EACCES, EPERM, access denied hoặc error code tương ứng. Không giả định mọi nền tảng dùng cùng mã.

### 8.5. Phân tích effective permission

Khi gặp lỗi, kiểm tra:

- Process thực sự chạy dưới identity nào?
- Có group membership hoặc token/privilege nào?
- Đường dẫn canonical sau khi resolve là gì?
- Quyền traverse trên từng directory có đủ không?
- Quyền tạo file/ghi file có được cấp không?
- ACL có deny rule hoặc inheritance nào?
- Có mount read-only hoặc sandbox policy không?
- Resource có bị policy của service manager/container chặn không?

Quyền đọc directory và quyền traverse không giống quyền ghi file. Một process có thể đọc tên file nhưng không đọc nội dung; có thể đọc file nhưng không tạo file mới trong directory.

### 8.6. Phân biệt permission denied với file not found

Một số hệ thống có thể che giấu sự tồn tại của resource bằng cách trả lỗi tương tự “not found” khi caller không được phép biết resource đó. Ngoài ra, path tương đối hoặc symlink có thể làm process truy cập sai nơi.

Vì vậy, không kết luận chỉ từ error string. So sánh:

- Canonical path.
- Identity và access token.
- Positive control trên allowed directory.
- ACL/effective access từ tài khoản quản lý lab.
- File/directory metadata trong phạm vi được phép.
- Mount/sandbox policy và audit event.

Không dùng tài khoản có quyền cao để “thử lại cho chạy được” rồi coi đó là cách sửa. Mục tiêu là cấp đúng quyền tối thiểu cho identity thực sự cần thao tác.

### 8.7. Khôi phục Lab B

1. Dừng process thử nghiệm.
2. Xác nhận không còn file handle của bài lab.
3. Dùng tài khoản quản lý lab khôi phục ACL/permission đã ghi trước đó.
4. Xóa file fixture được tạo trong thư mục lab nếu không cần giữ evidence.
5. Chạy positive control trên allowed/.
6. Nếu cần, chạy test policy để xác nhận restricted/ vẫn bị từ chối.
7. Xóa test identity khi không còn bài lab nào dùng tới.

Không xóa thư mục hoặc reset ACL bằng lệnh rộng trên path chưa xác minh. Chỉ cleanup đúng workspace lab.

## 9. Bài tập B mở rộng — Permission ở nhiều lớp

Một thao tác có thể bị chặn ở nhiều lớp:

- OS filesystem ACL.
- Container mount read-only.
- User namespace hoặc identity mapping.
- Runtime sandbox.
- Application-level authorization.
- Mandatory access control policy.

Hãy tạo một test case cho mỗi lớp bằng mock hoặc cấu hình lab riêng, rồi ghi lớp nào đưa ra quyết định deny. Không tắt SELinux/AppArmor, không chạy container privileged và không bỏ qua policy của host để làm bài tập.

Câu hỏi:

1. Request đã tới filesystem API chưa?
2. Application authorization có cho phép không?
3. OS có nhận syscall và từ chối không?
4. Denial đến từ ACL, mount hay sandbox?
5. Log/audit nào có thể xác nhận nguồn quyết định?
6. Quyền tối thiểu nào đủ để operation hợp lệ?

## 10. Lab C — Cạn quota hoặc concurrency limit

### 10.1. Mục tiêu

Tạo một workload có số resource slot hữu hạn. Khi mọi slot đang được sử dụng, request tiếp theo phải tuân theo policy: chờ, timeout hoặc reject.

Dùng quota giả lập trong test harness, ví dụ:

~~~text
resource: report-worker-slots
max_active: 2
max_waiters: 1
acquire_timeout: 2 seconds
~~~

Không cố ý làm cạn RAM, disk, socket hoặc file descriptor thật của host. Quota logic nhỏ đủ để quan sát hành vi của resource manager.

### 10.2. Chạy baseline dưới giới hạn

Với max_active=2, khởi chạy hai operation có thời gian giữ lease ngắn và hữu hạn. Ghi:

- Active count.
- Available slots.
- Waiter count.
- Acquire wait duration.
- Operation completion count.
- Release count.

Kết quả dự kiến khi hai operation đang chạy:

~~~text
active: 2
available: 0
waiters: 0
quota_state: at_capacity
~~~

Sau khi hai operation hoàn tất và release lease, trạng thái cần trở lại active=0, available=2.

### 10.3. Gây lỗi quota exhausted

Giữ hai lease trong thời gian test có giới hạn rồi gửi operation thứ ba.

Nếu policy là reject khi hết capacity, kết quả mong đợi:

~~~text
request: operation-03
acquire: rejected
error: RESOURCE_EXHAUSTED
active: 2
available: 0
waiters: 0
~~~

Nếu policy cho phép một waiter, operation thứ ba có thể chờ trong queue hữu hạn. Nếu waiter timeout trước khi có slot, kết quả phải là acquire timeout chứ không phải dependency missing hoặc permission denied.

### 10.4. Phân biệt quota, queue full và timeout

| Trạng thái | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| Quota exhausted | Không còn slot/capacity để cấp ngay | Active/used chạm max |
| Queue full | Không nhận thêm waiter | Pending count chạm max waiters |
| Acquire timeout | Đã chờ quá deadline | Wait duration vượt timeout |
| Resource leak | Lease không được release đúng lúc | Active count không giảm sau completion |
| Backend unavailable | Không tạo được resource mới từ owner | Create/connect error, không chỉ là max active |
| Policy denied | Caller không được phép dùng quota/resource | Identity, tenant policy hoặc authorization result |

Các lỗi có thể cùng xuất hiện trong một sự cố. Ví dụ backend chậm làm lease giữ lâu, dẫn đến quota exhausted. Khi đó quota exhaustion là biểu hiện gần, còn nguyên nhân sâu hơn có thể là downstream latency hoặc leak.

### 10.5. Quan sát backpressure

Nếu queue có giới hạn, request mới cần bị chờ hoặc từ chối theo policy. Theo dõi:

- Offered request rate.
- Accepted/completed/rejected rate.
- Active resources.
- Pending waiters.
- Queue wait duration.
- Acquire timeout count.
- Lease duration.
- Resource create/release count.

Nếu offered rate cao hơn completed rate trong thời gian dài, queue có thể tăng tới giới hạn. Bounded queue giúp giới hạn memory và latency; reject sớm có thể tốt hơn giữ vô hạn request không còn deadline hữu ích.

### 10.6. Kiểm tra release và phục hồi quota

Sau khi giải phóng hai lease, gửi lại operation thứ ba. Nó phải được cấp slot nếu quota đã trở về capacity.

Kiểm tra các đường lỗi:

- Operation thành công rồi release.
- Operation ném lỗi nhưng vẫn release trong cleanup/finally path.
- Operation bị cancel trước khi bắt đầu.
- Acquire timeout không để lại lease.
- Double release không làm tăng available count vượt max.
- Shutdown không để waiter chờ vô hạn.

Nếu active vẫn ở mức 2 sau khi operation đã hoàn tất, kiểm tra lease ownership và release path trước khi tăng quota.

## 11. Pseudocode cho fault injection có kiểm soát

Một test harness có thể biểu diễn ba lỗi bằng provider giả:

~~~text
run_scenario(profile):
    dependency_provider = profile.dependency_provider
    permission_provider = profile.permission_provider
    quota_provider = profile.quota_provider

    result = start_operation(
        dependency_provider,
        permission_provider,
        quota_provider
    )

    record(result.status, result.error_domain, result.evidence)
    assert_environment_isolated()
    return result
~~~

Cấu hình scenario:

~~~text
scenario A:
  dependency_provider = MissingDependency("renderer")

scenario B:
  permission_provider = DenyWrite("output/restricted")

scenario C:
  quota_provider = FixedQuota(max_active=2, max_waiters=1)
~~~

Fault injection nên nằm ở adapter/test seam. Không thêm nhánh test mode không được kiểm soát vào production code và không để fixture giả được bật ngoài môi trường thử nghiệm.

## 12. Ma trận fault và expected evidence

| Fault | Expected error domain | Evidence chính | Hành động khôi phục |
| --- | --- | --- | --- |
| Dependency không tìm thấy | Resolver/loader | Search path, candidate list, version requirement | Khôi phục fixture/path |
| Dependency sai version | Compatibility | Candidate version và required range | Chọn fixture đúng version |
| Dependency không đọc được | OS access control | Path, identity, read permission | Cấp quyền đọc tối thiểu |
| File write bị từ chối | Filesystem/authorization | Canonical path, identity, ACL | Khôi phục ACL lab |
| Quota chạm max | Resource manager | Active/used/max | Release lease hoặc giảm load |
| Wait queue đầy | Admission control | Pending/max waiters | Backpressure/reject |
| Acquire timeout | Deadline | Wait duration, deadline, queue state | Điều chỉnh tải/policy |
| Lease leak | Resource lifecycle | Lease age, acquire/release mismatch | Sửa cleanup/release path |

Không phân loại theo một chuỗi lỗi duy nhất. Kết hợp error domain với state và metric của đúng thành phần.

## 13. Quan sát chung: log, metric và trace

Mỗi lần fault nên tạo đủ tín hiệu để nối nguyên nhân với kết quả.

**Log/event:**

- Run ID và scenario.
- Process identity.
- Operation và resource.
- Error domain/code.
- Resolved path hoặc quota name.
- Phase và timestamp.
- Recovery action.

**Metrics:**

- Dependency resolution/load failures.
- Permission denied count theo operation class.
- Resource active/available/pending.
- Acquire wait/timeout/reject.
- Resource lease duration.
- Operation success/failure rate.

**Trace:**

- Span resolve/load dependency.
- Span authorization/file operation.
- Span acquire resource/queue wait.
- Error event và correlation ID.

Không tạo label metric có cardinality vô hạn như request ID hoặc full path do user gửi. Chi tiết mỗi lần thử phù hợp với log/trace có access control.

## 14. Xác định lỗi đầu tiên và lỗi dây chuyền

Một fault ban đầu có thể tạo ra nhiều biểu hiện sau đó:

- Dependency missing làm startup fail; supervisor restart liên tục; log tăng nhanh.
- Permission denied làm file output không được ghi; queue retry; worker giữ lease lâu hơn.
- Quota exhausted làm request chờ; timeout tăng; client retry; offered load tiếp tục tăng.
- Downstream chậm làm lease duration tăng; pool cạn; các request không liên quan cũng bị chặn.

Cần xác định thứ tự thời gian:

1. Sự kiện nào xảy ra đầu tiên?
2. Thành phần nào ghi nhận lỗi đầu tiên?
3. State/metric nào thay đổi ngay sau đó?
4. Retry hoặc restart có làm tình hình xấu hơn không?
5. Có lỗi thứ cấp che mất lỗi gốc không?

Một log RESOURCE_EXHAUSTED không chứng minh quota được cấu hình quá thấp; có thể dependency phía sau chậm khiến slot không được release.

## 15. Thử nghiệm kết hợp hai fault

Sau khi ba bài lab độc lập đã đạt, có thể bật hai fault cùng lúc trong harness:

- Missing dependency + permission denied khi đọc thư mục dependency.
- Permission denied + quota exhausted khi worker không ghi được output nhưng vẫn giữ lease.
- Dependency latency + quota exhausted khi resource bị giữ lâu.

Chỉ kết hợp bằng fixture/mock có giới hạn. Không làm cạn resource thật.

Mục tiêu là xác định fault nào là nguyên nhân gốc, fault nào là hệ quả và liệu hệ thống có trả đúng error domain hay không. Ghi thứ tự event và correlation ID để không nhầm hai request khác nhau.

## 16. Recovery: đưa môi trường về trạng thái biết trước

Recovery cần là một phần của bài thực hành, không phải bước phụ sau cùng.

Checklist khôi phục:

1. Tắt fault injection profile.
2. Dừng process/task của lần thử.
3. Release mọi lease giả còn outstanding.
4. Khôi phục dependency search path và fixture version.
5. Khôi phục ACL/permission theo snapshot ban đầu.
6. Xóa waiter hoặc queue state của lần thử.
7. Xác nhận không còn process con hoặc file handle lab.
8. Xác nhận quota active/pending trở về 0.
9. Chạy baseline lại.
10. Lưu evidence trước/sau và đánh dấu scenario đã reset.

Không xóa evidence cần cho báo cáo. Nếu ACL hoặc dependency fixture không thể khôi phục đúng, dừng lab và xử lý workspace dùng một lần trước khi tiếp tục.

## 17. Kiểm tra không có side effect ngoài workspace

Sau mỗi scenario, xác nhận:

- Không có system package nào bị gỡ/cài.
- Không có service production nào bị restart.
- Không có ACL ngoài workspace bị thay đổi.
- Không có environment variable toàn máy bị sửa.
- Không có mount hoặc network policy host bị thay đổi.
- Không có secret được ghi vào evidence.
- Không còn process hoặc child process thử nghiệm.
- Không còn lease hoặc waiter trong quota simulator.

Nếu lab chạy trong container, kiểm tra volume mount và quyền của container. Nếu chạy trong VM, kiểm tra thao tác chỉ ảnh hưởng disk/identity của VM thử nghiệm.

## 18. Bài tập chẩn đoán không xem trước fault

Người hướng dẫn hoặc test harness chọn ngẫu nhiên một trong ba fault, nhưng không thông báo trước cho người học.

Người học chỉ nhận:

- Một operation thất bại.
- Một run ID.
- Log/metric/trace đã giới hạn.
- Quyền đọc workspace lab.

Nhiệm vụ:

1. Xác định error domain.
2. Nêu hai giả thuyết cạnh tranh.
3. Chọn phép kiểm tra phân biệt hai giả thuyết.
4. Thu thập evidence.
5. Kết luận nguyên nhân gần và nguyên nhân gốc nếu xác định được.
6. Đề xuất recovery tối thiểu.
7. Chạy lại operation để xác minh.

Bài đạt khi kết luận dựa trên evidence và không cấp quyền hoặc tăng quota một cách tùy tiện.

## 19. Câu hỏi tự kiểm tra

1. Dependency resolver báo not-found. Cần kiểm tra search path nào trước?
2. Dependency file tồn tại nhưng load thất bại. Những nguyên nhân nào ngoài missing dependency cần xem xét?
3. Process ghi file bị access denied. Vì sao cần kiểm tra identity thay vì chỉ nhìn user đang đăng nhập trên terminal?
4. Allowed directory ghi được nhưng restricted directory không ghi được. Điều này chứng minh điều gì và chưa chứng minh điều gì?
5. Quota active chạm max nhưng pending queue vẫn có chỗ. Request mới nên chờ hay reject theo policy nào?
6. Active count không giảm sau khi operation hoàn tất. Cần kiểm tra acquire/release và ownership ra sao?
7. Vì sao tăng quota có thể làm downstream quá tải hơn?
8. Một lỗi quota có thể là hệ quả của dependency latency như thế nào?
9. Khi nào nên dùng mock provider thay vì thay ACL hoặc resource limit thật?
10. Bằng chứng nào xác nhận lab đã trở về baseline?

## 20. Tiêu chí đánh giá

| Năng lực | Chưa đạt | Đạt |
| --- | --- | --- |
| Cô lập lab | Dùng nhầm resource ngoài workspace | Tất cả fault nằm trong workspace/test harness |
| Phân loại dependency | Gộp not-found, version và ABI | Nêu được bước resolver/loader thất bại |
| Phân tích permission | Chỉ thử chạy bằng quyền cao | Xác định process identity, path và effective access |
| Phân tích quota | Chỉ tăng limit | Đọc active, pending, timeout, lease duration |
| Thu thập evidence | Chỉ có một error string | Có log/metric/trace và run ID |
| Root cause | Kết luận từ triệu chứng | Kiểm tra giả thuyết cạnh tranh |
| Recovery | Chỉ tắt test | Khôi phục fixture, ACL, quota và xác minh baseline |
| An toàn | Có side effect ngoài lab | Không thay đổi host/production state |

## 21. Mẫu báo cáo kết quả lab

~~~text
Lab:
Run ID:
Environment:
Application/build:
Runtime/OS:
Process identity:

Fault profile:
Expected behavior:
Observed behavior:

First failing component:
Error domain/code:
Resolved dependency/path/resource:
Relevant metric:
Relevant trace/log:

Root cause:
Contributing factors:
Recovery performed:
Baseline verification:

Unexpected side effects:
Follow-up action:
~~~

Nếu chưa đủ bằng chứng, ghi rõ root cause: undetermined và nêu phép kiểm tra tiếp theo. Không biến giả thuyết thành kết luận.

## 22. Những nhầm lẫn cần tránh

**“Dependency không tìm thấy nghĩa là chưa cài.”** Không. Có thể resolver tìm sai path, version không phù hợp, architecture/ABI sai hoặc loader bị policy từ chối.

**“File tồn tại thì process có thể đọc/ghi.”** Không. Quyền phụ thuộc process identity, ACL, directory traversal, mount và sandbox policy.

**“Chạy bằng administrator/root là cách sửa permission.”** Không. Điều đó che mất lỗi thiết kế quyền và có thể mở rộng blast radius.

**“Quota exhausted nghĩa là quota quá thấp.”** Không. Resource có thể bị giữ lâu, không release, downstream chậm hoặc burst vượt capacity dự kiến.

**“Queue lớn giải quyết hết quota.”** Không. Queue không giới hạn chỉ giữ thêm công việc và làm tăng memory/latency.

**“Một error string đủ xác định root cause.”** Không. Cần kết hợp state, identity, path, version và metric.

**“Có thể test resource exhaustion bằng cách làm đầy máy thật.”** Không. Dùng quota giả hoặc giới hạn nhỏ trong môi trường dùng một lần.

**“Fault injection xong là lab tự trở lại bình thường.”** Không. Cần reset fixture, ACL, lease, queue và process rồi chạy baseline xác minh.

**“Retry luôn giúp phục hồi.”** Không. Retry không sửa được missing dependency, invalid permission hoặc cấu hình quota sai; retry dày còn có thể làm overload nặng hơn.

**“Một fault luôn chỉ tạo một lỗi.”** Không. Một lỗi gốc có thể tạo ra timeout, retry, queue growth và resource exhaustion thứ cấp.

## 23. Ghi nhớ

Ba bài lab mô phỏng ba lớp thất bại khác nhau:

1. **Thiếu dependency:** kiểm tra resolver, search path, version, architecture, ABI và load policy.
2. **Thiếu quyền:** kiểm tra process identity, canonical path, ACL, mount và sandbox policy.
3. **Cạn hạn mức:** kiểm tra active/available/pending, acquire wait, timeout, lease duration và release path.

Trong mọi trường hợp:

- Bắt đầu bằng baseline thành công.
- Chỉ bật một fault tại một thời điểm trước khi thử kết hợp.
- Ghi run ID và error domain.
- Thu thập evidence từ đúng lớp runtime/OS/resource manager.
- Phân biệt lỗi gốc với lỗi dây chuyền.
- Khôi phục trạng thái và chạy lại baseline.
- Giữ mọi thao tác trong workspace hoặc test harness cô lập.

Một bài thực hành tốt không dừng ở việc tạo ra lỗi. Người học phải chứng minh được lỗi phát sinh ở đâu, vì sao nó xảy ra, tín hiệu nào xác nhận kết luận và cách khôi phục mà không mở rộng quyền hoặc gây tác động ngoài dự kiến. Đây là kỹ năng chẩn đoán runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
