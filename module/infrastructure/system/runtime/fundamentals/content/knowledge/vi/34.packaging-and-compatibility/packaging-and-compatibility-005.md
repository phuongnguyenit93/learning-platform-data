# Tệp cấu hình, dữ liệu và quyền cần thiết khi phân phối

Một phần mềm có thể chạy tốt trên máy phát triển nhưng thất bại sau khi được cài đặt ở máy khác. Nguyên nhân thường không nằm ở logic chương trình mà ở những thành phần đi kèm khi phân phối: thiếu file cấu hình, đặt dữ liệu vào thư mục không phù hợp, thiếu thư viện phụ thuộc, quyền đọc/ghi không đúng hoặc process chạy dưới một tài khoản khác với giả định ban đầu.

Khi đóng gói và phân phối, cần xác định rõ **file nào thuộc về chương trình**, **file nào là cấu hình**, **file nào là dữ liệu cần giữ**, và **thành phần nào được phép đọc hoặc ghi từng vùng**. Những nhóm này có vòng đời khác nhau. File thực thi thường được cập nhật theo phiên bản phần mềm; cấu hình có thể do quản trị viên điều chỉnh; dữ liệu người dùng cần tồn tại qua nâng cấp; log và cache có thể được xoay vòng hoặc tạo lại; secret cần được cấp qua cơ chế bảo mật riêng.

Một gói phân phối tốt mô tả được các file cần cài, vị trí của chúng, dependency, tài khoản chạy, quyền tối thiểu và cách nâng cấp/gỡ bỏ. Runtime cần sử dụng các vị trí ổn định, không dựa vào thư mục làm việc tình cờ hoặc quyền administrator/root để hoạt động bình thường.

Bài học thuộc chương **Đóng gói và tương thích** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là tổ chức file cấu hình, dữ liệu, dependency và quyền truy cập để phần mềm có thể được cài đặt, vận hành, nâng cấp và gỡ bỏ an toàn trên môi trường khác nhau.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt program files, configuration, user data, state, cache, log, temporary files và secrets.
2. Thiết kế layout thư mục cài đặt và thư mục dữ liệu phù hợp với vòng đời từng loại file.
3. Xác định file cần đóng gói, file cần tạo lúc cài đặt và file được tạo khi runtime hoạt động.
4. Mô tả quyền đọc, ghi, thực thi và quyền truy cập thư mục trên các hệ điều hành.
5. Áp dụng least privilege cho installer, service account và process runtime.
6. Thiết kế cấu hình mặc định, file mẫu, override và secret provisioning.
7. Quản lý schema, migration, backup và tương thích dữ liệu qua các phiên bản.
8. Xử lý path resolution, working directory, symbolic link và temporary directory.
9. Mô tả dependency, runtime prerequisite, architecture và ABI cần khai báo trong package.
10. Thiết kế upgrade, rollback, uninstall và retention policy.
11. Kiểm thử gói cài trong môi trường sạch với quyền hạn thực tế.
12. Chẩn đoán lỗi phân phối do thiếu file, sai quyền, sai đường dẫn hoặc dependency.

## 1. Các nhóm file có vòng đời khác nhau

Một package có thể chứa nhiều file nhưng không phải file nào cũng nên được xử lý giống nhau. Trước khi chọn vị trí, cần phân loại theo mục đích và vòng đời.

### 1.1. Program files

Program files là thành phần cần để cài đặt và thực thi phần mềm:
- Executable hoặc service binary.
- Shared library và module runtime.
- Plugin mặc định.
- Resource bất biến như template, schema hoặc bảng dữ liệu đi kèm.
- Runtime support files.
- File manifest, version và metadata.
- Script hoặc helper được package cung cấp.

Những file này thường được quản lý bởi package manager hoặc installer. Người dùng vận hành thường chỉ cần đọc và thực thi; chỉ installer/update process cần ghi vào vùng cài đặt.

### 1.2. Configuration files

Configuration files mô tả cách phần mềm hoạt động trong một môi trường:
- Endpoint và port.
- Timeout, retry và concurrency limit.
- Feature flag hoặc policy.
- Đường dẫn resource.
- Locale/timezone policy.
- Log level.
- Cấu hình TLS hoặc identity reference.

Cấu hình có thể gồm default do nhà phát triển cung cấp và override do người triển khai quản lý. Không nên coi file cấu hình do package cài đặt là dữ liệu runtime tùy ý có thể ghi lại trong mỗi lần khởi động.

### 1.3. User data và application data

Đây là dữ liệu cần tồn tại qua lần chạy và thường qua cả nâng cấp:
- Tài liệu người dùng.
- Database hoặc embedded store.
- Nội dung tải lên.
- Job đã lưu.
- Index có giá trị nghiệp vụ.
- Dữ liệu tài khoản hoặc workspace.
- File do người dùng tạo.

Vòng đời của dữ liệu thường dài hơn vòng đời một phiên bản executable. Gỡ phần mềm không mặc nhiên đồng nghĩa được phép xóa dữ liệu.

### 1.4. Runtime state

Runtime state là dữ liệu phục vụ hoạt động hiện tại hoặc khả năng tiếp tục:
- PID file hoặc lock file.
- Unix domain socket hoặc named pipe endpoint.
- Lease, checkpoint và recovery marker.
- Queue nội bộ hoặc spool.
- Session state.
- File điều phối worker.
- State tạm cần giữ giữa lần restart.

Một số state có thể xóa sau khi process dừng sạch; một số cần giữ để phục hồi sau crash. Cần định nghĩa rõ thay vì xóa toàn bộ thư mục state theo thói quen.

### 1.5. Cache, log, temporary và secret

**Cache** chứa dữ liệu có thể tái tạo: compiled artifact cache, download cache, parsed metadata cache, query result cache, thumbnail hoặc derived index. Runtime phải chịu được cache trống hoặc cache lỗi; cache không nên là nơi lưu dữ liệu duy nhất có giá trị nghiệp vụ.

**Log và diagnostic output** gồm application log, audit event, trace, crash dump và profiling output. Log cần retention, rotation, quota và quyền truy cập phù hợp. Crash dump có thể chứa secret hoặc dữ liệu người dùng, nên không mặc định cho mọi tài khoản đọc.

**Temporary files** chỉ cần trong một thao tác hoặc khoảng thời gian ngắn: file export trung gian, buffer spill, download chưa hoàn tất hoặc file staging trước atomic rename. Temp file nên nằm trong thư mục riêng của process, có tên khó đoán và quyền hạn chế; cần cleanup khi thao tác thất bại và dọn file còn sót sau crash.

**Secrets** gồm password, API token, private key, client secret và database credential. Secret không nên được đóng gói như giá trị dùng chung trong binary hoặc sample config. Nó cần được cấp từ secret manager, OS credential store, protected file hoặc cơ chế provisioning phù hợp.

### 1.6. Bảng phân loại và vòng đời

| Nhóm | Ví dụ | Ai thường ghi? | Giữ qua upgrade? |
| --- | --- | --- | --- |
| Program files | Binary, library, resource bất biến | Installer/update | Thay theo version |
| Default config | Sample, default policy | Package/installer | Cập nhật có kiểm soát |
| Local config | Override do operator quản lý | Admin/deployment | Có |
| User data | Document, database | Application/user | Có, cần bảo vệ |
| Runtime state | Checkpoint, lock, socket | Process/service | Tùy loại state |
| Cache | Derived data | Process/service | Thường có thể tạo lại |
| Log | Operational/audit record | Process/log agent | Theo retention |
| Temporary | File trung gian | Process | Không cần giữ lâu |
| Secret | Credential, private key | Secret provisioning | Theo vòng đời secret |

## 2. Layout cài đặt và vị trí dữ liệu

Vị trí file nên phản ánh quyền sở hữu và vòng đời. Đặt mọi thứ cạnh executable có vẻ tiện khi phát triển, nhưng thường không phù hợp với cài đặt dùng chung, read-only installation hoặc nhiều user/process.

### 2.1. Các vùng logic

Một layout khái niệm có thể gồm:

```text
application/
    bin/                 # executable and launch helpers
    lib/                 # private shared libraries
    share/               # immutable resources and schemas
    defaults/            # packaged default configuration

system-config/
    application/         # administrator-managed configuration

user-data/
    application/         # persistent user/application data

runtime-state/
    application/         # sockets, pid, checkpoints, transient state

cache/
    application/         # regenerable data

logs/
    application/         # operational logs

temporary/
    application/         # short-lived files
```

Đây là cách phân nhóm logic, không phải đường dẫn chuẩn bắt buộc. Hệ điều hành và packaging ecosystem có quy ước vị trí riêng.

### 2.2. Install, config, data và state directory

**Install directory** thường chứa executable, library và resource thuộc phiên bản phần mềm. Với cài đặt hệ thống, vùng này thường do administrator hoặc package manager sở hữu và process runtime không cần quyền ghi. Nếu ứng dụng tự cập nhật, updater nên là thành phần riêng có quyền phù hợp.

**Configuration directory** chứa system-wide config do quản trị viên điều chỉnh hoặc per-user config trong profile. Có thể phân tách defaults, local override, environment overlay và secret reference. Upgrade không nên ghi đè local config bằng default mới.

**Data directory** chứa dữ liệu có giá trị cần giữ. Nó nên có quyền ghi cho identity chạy ứng dụng, nằm ngoài install directory, có backup/restore policy, quota, schema/version và migration strategy.

**State/runtime directory** chứa socket, PID, checkpoint hoặc state vận hành. Không đặt socket/PID file vào data directory lâu dài nếu chúng chỉ có ý nghĩa trong một lần chạy. Không xóa state cần phục hồi chỉ vì tên thư mục có chữ runtime.

**Cache và temp directory** nên tách khỏi user data để có thể dọn cache mà không ảnh hưởng dữ liệu gốc, áp dụng quota riêng và giới hạn quyền truy cập.

### 2.3. Quy ước hệ điều hành

Hệ điều hành có quy ước vị trí khác nhau:
- Hệ Unix-like thường phân biệt vùng executable, system configuration, variable data, cache và temporary directory.
- Windows thường có vùng Program Files, ProgramData, user profile, LocalAppData và Temp với ACL riêng.
- macOS có application bundle, user Library, application support và container/sandbox location tùy loại ứng dụng.

Runtime nên dùng OS API hoặc application directory service để lấy vị trí phù hợp. Tránh hard-code đường dẫn chỉ đúng trên máy phát triển.

### 2.4. Per-user và system-wide install

Một ứng dụng có thể được cài cho một user, cho mọi user, như service/system daemon, trong container hoặc immutable image, hoặc trong thư mục portable do user chọn. Mỗi mode có identity, vị trí config/data và quyền khác nhau. Package cần khai báo mode được hỗ trợ và cách xác định path theo mode.

## 3. Path resolution và working directory

Một lỗi phổ biến là chương trình giả định file nằm trong current working directory. Khi chạy từ terminal, service manager, shortcut hoặc container, working directory có thể khác.

### 3.1. Không dựa vào current working directory

Current working directory là thuộc tính của process và có thể do launcher hoặc caller quyết định. Nó không nhất thiết là thư mục chứa executable.

Thay vì mở đường dẫn tương đối như config/settings.json theo một gốc không rõ, runtime nên xác định config directory theo policy rồi resolve path từ đó.

### 3.2. Các loại path cần phân biệt

- Install path: vị trí binary/resource được cài.
- Config path: vị trí cấu hình.
- Data path: vị trí dữ liệu bền vững.
- State path: vị trí state vận hành.
- Cache path: vị trí dữ liệu tái tạo.
- Temp path: vị trí file ngắn hạn.
- User home/profile path: vùng riêng của user.
- External resource path: vị trí do operator hoặc người dùng cấu hình.

Không nên dùng một base path cho tất cả nhóm.

### 3.3. Path precedence và relative path

Path có thể được xác định từ explicit command-line option, environment variable, OS application directory service, system configuration, per-user profile hoặc application default. Precedence cần được tài liệu hóa và ghi trong diagnostics.

Absolute path không phụ thuộc working directory nhưng có thể không portable giữa máy. Relative path cần base directory rõ ràng. Khi lưu path vào config, cần xác định nó được resolve tương đối với config file, install directory, user home hay working directory.

### 3.4. Symbolic link và path traversal

Khi ứng dụng nhận path từ config hoặc user input, cần xem xét:
- Symbolic link có trỏ ra ngoài vùng được phép không?
- Có thể thay symlink giữa lúc validate và lúc mở file không?
- Path có chứa parent traversal hoặc separator bất thường không?
- Case sensitivity khác nhau giữa filesystem không?
- Junction/reparse point có làm đổi đích không?
- File có được mở với flag ngăn follow symlink khi cần không?

Kiểm tra chuỗi path trước khi mở không luôn đủ vì filesystem có thể thay đổi giữa check và use. Với thao tác nhạy cảm, dùng API mở file an toàn theo directory handle và kiểm tra object thực tế sau khi mở.

### 3.5. Encoding và giới hạn path

Tên file có thể có encoding, normalization và giới hạn độ dài khác nhau. Không nên giả định mọi path là ASCII hoặc mọi hệ thống so sánh tên file giống nhau. Runtime cần dùng API path native và xử lý lỗi encoding rõ ràng.

## 4. Quyền filesystem: read, write, execute và traverse

Quyền truy cập quyết định process có thể thực hiện thao tác nào trên file hoặc thư mục. Quyền cần được thiết kế theo role, không chỉ theo tên file.

### 4.1. Quyền file và quyền directory

Với file, quyền thường gồm:
- Read: đọc nội dung.
- Write: thay đổi nội dung.
- Execute: thực thi file nếu nền tảng hỗ trợ semantics này.

Với directory, quyền có thể gồm:
- List/read entries.
- Create/delete/rename entries.
- Traverse/search để truy cập file con khi biết tên.

Trên Unix-like, execute bit trên directory thường cho phép traverse/search. Trên Windows, ACL có quyền list folder, traverse, create, delete và inheritance chi tiết hơn.

### 4.2. Quyền tối thiểu theo nhóm file

| Nhóm | Runtime identity | Admin/installer |
| --- | --- | --- |
| Executable và library | Read/execute | Install/update |
| Immutable resources | Read | Write khi cài/update |
| System config | Read | Read/write |
| User config | Read, đôi khi write theo policy | Theo quyền sở hữu user |
| User/application data | Read/write cần thiết | Theo policy backup/admin |
| State/runtime | Read/write trong scope service | Quản lý service |
| Cache | Read/write | Có thể dọn |
| Log | Append/write theo cơ chế log | Rotate/archive |
| Temp | Create/read/write trong thư mục riêng | Cleanup theo policy |
| Secret | Chỉ read khi cần | Provision/rotate |

Không nên cấp quyền ghi toàn bộ install directory cho process chỉ vì nó cần ghi log hoặc cache. Hãy chuyển những file đó sang vùng có quyền ghi riêng.

### 4.3. File mode, ACL và ownership

Unix-like thường dùng owner, group và mode bits như read/write/execute. Windows thường dùng Access Control Lists (ACL) với principal, allow/deny và inheritance. Hai mô hình không ánh xạ hoàn toàn một-một.

Cần xác định owner/group của install files, config, data, state, logs và secret files. Service thường chạy bằng service account riêng. Installer có thể tạo thư mục và đặt owner trước khi service khởi động.

Tránh để file do root/admin tạo ra nhưng service không thể đọc/ghi, hoặc để service sở hữu file cài đặt có thể thay đổi executable.

### 4.4. Umask và permission inheritance

Trên Unix-like, umask có thể làm giảm quyền của file mới so với mode mà ứng dụng yêu cầu. Trên Windows, ACL inheritance từ thư mục cha có thể ảnh hưởng quyền file con. Do đó quyền tạo file thực tế có thể khác với ý định trong code.

Ứng dụng nên kiểm tra kết quả khi cần bảo đảm secret hoặc state nhạy cảm được tạo với quyền giới hạn.

### 4.5. Quyền execute không chỉ là bit file

Trên một số hệ thống, thực thi còn phụ thuộc mount option, code signing, application control policy, sandbox entitlement hoặc executable memory policy. File có execute bit không bảo đảm OS sẽ cho chạy.

## 5. Least privilege cho installer và runtime

**Least privilege** là chỉ cấp quyền tối thiểu cần cho từng thành phần và từng thao tác.

### 5.1. Installer và runtime có vai trò khác nhau

Installer có thể cần quyền cao để tạo thư mục hệ thống, cài binary/library, đăng ký service, tạo service account, thiết lập ACL/owner hoặc cài certificate theo policy.

Process runtime thường chỉ cần đọc executable/resource/config, ghi application data, state, cache và log trong vùng riêng, và mở network/device/IPC resource được cấp.

Không nên chạy service bằng quyền administrator/root chỉ vì installer cần quyền đó.

### 5.2. Service account riêng

Service account giúp giới hạn file và resource mà service có thể truy cập. Tài khoản này nên:
- Không dùng cho đăng nhập tương tác nếu không cần.
- Không có quyền admin/root.
- Có quyền đọc install/config cần thiết.
- Có quyền ghi đúng data/state/log directories.
- Không sở hữu executable hoặc thư viện cài đặt.
- Có credential và rotation policy riêng.

### 5.3. Phân tách privilege

Một hệ thống có thể dùng installer privileged, main service unprivileged, helper nhỏ có quyền đặc biệt, process parser chạy sandbox hoặc updater riêng có quyền ghi install path.

Nếu helper cần quyền cao, giao diện của nó nên nhỏ, validate input và chỉ thực hiện các thao tác cụ thể.

### 5.4. Không dùng chmod rộng để chữa lỗi

Khi service không thể đọc file, cấp quyền rộng cho mọi user ghi vào cả thư mục thường che giấu nguyên nhân và mở thêm attack surface. Cần xác định process identity, owner, group, ACL inheritance và path thực tế trước khi sửa.

### 5.5. Quyền runtime trên tài nguyên khác

Ngoài filesystem, package/deployment có thể cần khai báo network port hoặc outbound endpoint, device access, IPC endpoint, shared memory, OS capability, sandbox entitlement, certificate trust, process limit và resource quota.

Chỉ yêu cầu quyền thực sự cần. Tránh xin quyền toàn hệ thống khi chỉ cần một resource cụ thể.

## 6. Cấu hình mặc định, local override và secret

Gói phần mềm nên cung cấp cấu hình khởi đầu có thể sử dụng, nhưng không nên ghi đè quyết định vận hành hoặc đóng gói secret thật.

### 6.1. Default và sample config

Default config mô tả hành vi an toàn và hợp lý khi không có override: timeout có giới hạn, log level phù hợp, worker/queue size trong khả năng mặc định, feature chỉ bật khi dependency sẵn sàng và security policy không mở rộng quyền tùy tiện.

Sample config giúp operator biết các khóa có thể cấu hình. Nó nên có mô tả và kiểu rõ, dùng placeholder cho secret, nêu default và đơn vị, phân biệt required/optional, có schema version và được cập nhật cùng package mà không ghi đè local config.

### 6.2. Local config và upgrade

Local config do administrator hoặc deployment quản lý. Installer có thể tạo lần đầu nếu chưa tồn tại. Upgrade nên:
- Giữ local override.
- Cung cấp file mẫu mới riêng nếu cần.
- Báo khóa deprecated/unknown.
- Chạy migration có kiểm soát.
- Không thay secret hoặc endpoint do operator đã cấu hình.

### 6.3. Secret provisioning

Secret nên được cung cấp bằng secret manager, OS credential store, protected file với ACL/mode hạn chế, workload identity hoặc short-lived token, hoặc hardware-backed key store khi phù hợp.

Không ghi secret vào sample config, command line nếu process list có thể lộ, log, crash report hoặc package artifact.

### 6.4. Config permissions và startup behavior

Config chứa endpoint hoặc policy có thể cần read cho service và write cho admin. Config chứa secret có thể cần quyền hẹp hơn nữa. Tách secret khỏi config thông thường giúp áp dụng ACL, rotation và audit riêng.

Nếu config không hợp lệ, runtime nên báo tên key và lý do đủ rõ, không in secret value, không âm thầm fallback sang cấu hình yếu hơn, không ghi đè file gốc bằng giá trị normalize nếu chưa có policy, và giữ trạng thái service chưa readiness.

## 7. Data ownership, schema và migration

Dữ liệu cần có owner, format và chính sách nâng cấp riêng. Package update không nên coi mọi file trong data directory là file có thể thay thế.

### 7.1. Data schema và version

Dữ liệu bền vững có thể phụ thuộc database schema version, file format version, encryption/key version, index version, serialization schema hoặc application feature version.

Runtime cần biết phiên bản dữ liệu hiện tại và những phiên bản mà bản phần mềm đang chạy hỗ trợ.

### 7.2. Migration

Migration có thể thêm field/table, chuyển format, tạo index, rebuild derived data, mã hóa lại hoặc di chuyển dữ liệu giữa thư mục.

Migration cần:
- Kiểm tra precondition.
- Backup hoặc checkpoint phù hợp.
- Có version marker.
- Chịu được interruption nếu có thể.
- Tránh chạy đồng thời trên nhiều instance.
- Ghi log progress không chứa dữ liệu nhạy cảm.
- Có policy rollback hoặc forward-fix.

### 7.3. Atomic file update

Khi ghi config hoặc state quan trọng:
1. Ghi file tạm trong cùng filesystem/directory phù hợp.
2. Flush nội dung theo yêu cầu durability.
3. Validate file mới.
4. Rename/replace atomically nếu nền tảng hỗ trợ.
5. Đồng bộ directory metadata khi cần.
6. Chỉ sau đó mới đánh dấu generation mới active.

Cách này giảm nguy cơ file bị ghi dở khi process crash. Atomic rename và durability guarantee khác nhau theo filesystem/OS, nên cần kiểm tra semantics nền tảng.

### 7.4. Backup, restore và rollback

Backup nên bao gồm data snapshot, schema/version, key reference hoặc quy trình lấy key, config snapshot đã redacted, application version tương thích, checksum và thời điểm backup.

Code có thể rollback về phiên bản cũ trong khi schema đã được nâng cấp. Nếu schema migration không backward compatible, rollback binary có thể không hoạt động. Cần expand/contract migration, backup trước migration, hỗ trợ nhiều schema version trong giai đoạn chuyển tiếp hoặc forward-only migration với recovery plan.

### 7.5. Multi-instance access

Nếu nhiều process/instance cùng truy cập data, cần xác định file/database lock, transaction và isolation semantics, quyền shared directory, ownership file được tạo, migration leader/coordination và cách tránh hai instance chạy migration đồng thời.

## 8. Dependency và runtime prerequisites trong package

Một gói chạy được cần các dependency mà runtime thực sự sử dụng, không chỉ executable chính.

### 8.1. Dependency categories

- Shared libraries.
- Runtime engine hoặc VM.
- Native system libraries.
- Plugin/module.
- Data files và schemas.
- CA certificates/trust store.
- Locale/timezone data.
- Fonts hoặc codec nếu cần.
- OS service/helper.
- External service/protocol dependency.

### 8.2. Bundled và system dependency

**Bundled dependency** được đóng gói cùng ứng dụng, giúp kiểm soát version nhưng tăng kích thước và trách nhiệm cập nhật.

**System dependency** được cung cấp bởi OS, giảm trùng lặp nhưng cần khai báo version/capability và kiểm thử môi trường.

Không nên copy tùy tiện một shared library hệ thống vào package nếu có thể gây xung đột ABI hoặc bỏ qua security update của OS.

### 8.3. Dependency manifest và target ABI

Manifest có thể ghi package name/version, version range hoặc exact version, architecture/ABI, required/optional, source/repository identity, digest/signature, runtime capability và license/provenance theo policy.

Package cần khai báo CPU architecture, 32/64-bit, OS/ABI, minimum OS/runtime version, instruction set requirement và native dependency compatibility. Binary build cho một ABI không mặc nhiên chạy được trên mọi máy cùng CPU family.

### 8.4. Dynamic library search path

Runtime/loader cần tìm shared library. Search path không kiểm soát có thể khiến chương trình nạp nhầm thư viện từ thư mục do attacker ghi được.

Package nên dùng loader mechanism chuẩn, tránh search current working directory nếu không cần, giới hạn private library path, xác minh nguồn package, không dựa vào environment variable không đáng tin cho service privileged và ghi diagnostics khi dependency thiếu hoặc sai version.

### 8.5. Optional dependency

Nếu một tính năng phụ thuộc module optional, runtime cần xác định capability khi startup, tắt hoặc báo feature unavailable nếu dependency thiếu, không làm toàn process crash vì tính năng không thiết yếu và không giả vờ feature đã hoạt động.

## 9. Package manifest và file ownership

Manifest mô tả file nào được cài, ở đâu, với quyền và owner nào. Nó là hợp đồng giữa build system, installer, package manager và runtime.

### 9.1. Thông tin manifest

Một file entry có thể mô tả relative install path, file type, digest, version, owner/group hoặc install principal, permission intent, mutable/immutable, replace policy, uninstall policy và architecture/OS constraints.

### 9.2. Ví dụ manifest khái niệm

```json
{
  "package": "document-service",
  "version": "4.2.0",
  "target": {
    "os": "supported-os",
    "architecture": "x86_64",
    "abi": "platform-abi"
  },
  "files": [
    {
      "path": "bin/document-service",
      "kind": "executable",
      "mutable": false,
      "permission": "owner-read-execute"
    },
    {
      "path": "share/defaults/service.yaml",
      "kind": "default-config",
      "mutable": false,
      "permission": "admin-write-service-read"
    },
    {
      "path": "config/service.yaml",
      "kind": "local-config",
      "mutable": true,
      "permission": "admin-write-service-read",
      "preserve_on_upgrade": true
    }
  ]
}
```

Đây là ví dụ minh họa, không phải schema chuẩn của package manager cụ thể. Manifest thực tế cần định nghĩa owner, group, ACL, directory creation và file replacement semantics phù hợp nền tảng.

### 9.3. Package-owned và generated files

Package manager cần biết file nào thuộc package để update và uninstall. Nếu ứng dụng tự ghi vào install directory, package manager có thể gặp conflict hoặc xóa nhầm dữ liệu khi upgrade.

Giữ mutable data ngoài file ownership của package giúp update file thực thi độc lập, giữ local config/user data, phát hiện file bị sửa ngoài package và gỡ package mà không xóa dữ liệu cần giữ.

File generated như config ban đầu, database schema, certificate enrollment request, cache directory, service state directory hoặc machine identity cần được đánh dấu riêng và quy định owner, permission, migration và cleanup. Không đưa dữ liệu sinh riêng cho máy vào package dùng chung.

## 10. Installer và quá trình cài đặt

Installer biến package thành một installation hoạt động trên máy đích. Nó cần thực hiện theo thứ tự và xử lý lỗi giữa chừng.

### 10.1. Các bước cài đặt khái quát

1. Xác minh package signature/digest và target compatibility.
2. Kiểm tra prerequisite và dependency.
3. Tạo service account hoặc user/group nếu cần.
4. Tạo install/config/data/state/log directories.
5. Cài program files và libraries.
6. Đặt owner và permissions.
7. Tạo config từ template nếu chưa tồn tại.
8. Khởi tạo schema hoặc data directory nếu policy yêu cầu.
9. Đăng ký service/launcher.
10. Chạy validation/smoke check.
11. Chỉ enable service khi readiness đạt.

### 10.2. Cài đặt có đặc quyền

Installer có thể cần quyền admin/root. Cần xác minh nguồn package, hạn chế script cài đặt, không chạy payload tùy tiện từ thư mục ghi được bởi user không tin cậy, kiểm tra path trước khi tạo/xóa, không đặt secret trong command line/log, ghi rõ thay đổi hệ thống và có rollback khi cài đặt thất bại.

### 10.3. Cài đặt không có đặc quyền

Một số ứng dụng có thể cài trong user profile mà không cần quyền admin. Khi đó file cài đặt và data thuộc user; service integration có thể bị giới hạn; port/device/system resource có thể không khả dụng; config path và updater path khác system install.

### 10.4. Idempotent và interrupted installer

Chạy installer nhiều lần không nên tạo duplicate service, reset config hoặc xóa data. Installer nên nhận diện installation hiện có, so version và chỉ thay đổi phần cần thiết.

Nếu installer dừng giữa chừng, không để service chạy với file thiếu hoặc config chưa hoàn chỉnh. Cần marker để phát hiện installation pending, cleanup staging hoặc resume an toàn, và giữ data cũ tới khi installation mới sẵn sàng.

## 11. Upgrade, rollback và uninstall

Upgrade và uninstall tác động đến file có vòng đời khác nhau. Package cần định nghĩa rõ chính sách.

### 11.1. Upgrade program files

Một chiến lược an toàn:
1. Stage file phiên bản mới ở vị trí tạm.
2. Xác minh digest và dependency.
3. Dừng hoặc drain service theo yêu cầu.
4. Thay file theo cơ chế atomic/transaction của package manager.
5. Chạy migration cần thiết.
6. Start và kiểm tra readiness.
7. Chỉ cleanup phiên bản cũ sau khi thành công hoặc giữ rollback window.

### 11.2. Preserve local configuration

Upgrade không nên ghi đè local config. Có thể giữ file hiện tại, tạo file sample mới có version, chạy config migration, báo key mới/deprecated, cho operator review diff và không tự động đổi secret hoặc endpoint.

### 11.3. Data migration và rollback

Data migration cần version marker và policy riêng. Nếu migration thất bại, runtime phải biết có thể retry, rollback hay cần restore backup. Không để binary mới đọc dữ liệu đã chuyển dở như thể migration thành công.

Rollback code không luôn đồng nghĩa rollback data. Cần kiểm tra compatibility giữa binary cũ và schema mới, config mới và dependency hiện tại.

### 11.4. Uninstall và orphaned files

Uninstall thường nên dừng service, xóa service registration, xóa program files thuộc package, xóa cache/temp theo policy, giữ user data và local config mặc định hoặc hỏi operator, giữ log/audit theo retention và chỉ xóa data khi có lựa chọn rõ ràng.

File còn lại có thể là user data, config local, state, file không còn thuộc manifest, file không đủ quyền xóa hoặc file đang được process giữ mở. Cần báo cáo file còn lại thay vì xóa đệ quy một thư mục dữ liệu không phân loại.

## 12. Container và immutable deployment

Trong container hoặc image-based deployment, install files thường được xem là bất biến. Dữ liệu cần ghi được đưa vào volume hoặc writable layer có giới hạn.

### 12.1. Read-only root filesystem

Một container có thể chạy với root filesystem read-only. Ứng dụng cần ghi vào explicit writable volume, temporary filesystem, state volume, log stream hoặc socket/IPC mount được cấp.

Nếu ứng dụng cố ghi cạnh executable hoặc trong install directory, nó sẽ thất bại.

### 12.2. Volume mount và non-root container

Volume có thể cung cấp persistent data, config, secret, runtime socket, cache hoặc temporary scratch space. Cần xác định ownership, UID/GID mapping, ACL, mount mode và lifecycle.

Chạy process bằng user không phải root giúp giảm quyền. Image và volume cần chuẩn bị owner/permission phù hợp trước khi process chạy. Không nên giải quyết lỗi bằng cách chạy container privileged hoặc chmod toàn bộ filesystem thành writable.

### 12.3. Image và runtime config tách biệt

Container image chứa program files và defaults. Environment, mounted config và secret được cấp khi deploy. Persistent data nằm trong volume. Điều này giúp cùng một image được chạy ở nhiều môi trường với config khác nhau.

## 13. Package integrity và nguồn gốc file

Phần mềm phân phối có thể bị thay đổi trong quá trình build, upload, mirror hoặc cài đặt. Cần xác minh package và file quan trọng.

### 13.1. Digest và signature

Digest giúp phát hiện nội dung khác với artifact đã biết. Digital signature xác thực nguồn phát hành theo trust chain. Package repository có thể ký metadata hoặc manifest; runtime có thể kiểm tra plugin/module theo policy.

Digest không tự xác nhận ai tạo artifact; chữ ký cần trust root và quy trình key management phù hợp.

### 13.2. Provenance và integrity sau cài đặt

Provenance có thể gồm source revision, build system identity, toolchain/compiler version, dependency versions, artifact digest, signing identity và release channel.

Một số hệ thống xác minh file cài đặt bằng package manager database, file digest inventory, code signing, immutable image digest hoặc runtime module signature check. Cần phân biệt program files bất biến với config/data được phép thay đổi.

## 14. Kiểm thử gói phân phối

Kiểm thử source tree hoặc chạy từ IDE không chứng minh package có đủ file và quyền đúng. Cần test artifact đã đóng gói trong môi trường gần với nơi triển khai.

### 14.1. Clean install

- Cài trên máy hoặc image sạch.
- Không có file còn sót từ lần chạy trước.
- Dependency chỉ có những gì package khai báo.
- Dùng đúng install mode.
- Chạy dưới service account thực tế.
- Xác minh config/data/state directories được tạo đúng.

### 14.2. Permission tests

- Runtime đọc được executable và config cần thiết.
- Runtime không ghi được install directory.
- Runtime ghi được data/state/log được cấp.
- Secret không đọc được bởi user không được phép.
- Directory traversal/ACL inheritance không mở rộng quyền ngoài dự kiến.
- Read-only root filesystem vẫn hoạt động nếu là deployment target.

### 14.3. Upgrade, uninstall và compatibility tests

- Upgrade giữ local config và user data.
- Migration chạy đúng một lần hoặc idempotent.
- Rollback xử lý schema tương thích.
- Uninstall không xóa data mặc định.
- Cleanup cache/temp theo policy.
- Orphaned files được báo cáo.
- Installer interrupted có thể recover.
- Kiểm thử OS version, CPU architecture, ABI/runtime version, package format, dependency versions, install mode và permission model.

### 14.4. Test với quyền thấp và package thực tế

Chạy test bằng user thường hoặc service account. Nếu chỉ test dưới administrator/root, nhiều lỗi path và permission sẽ bị che giấu.

Cài từ package đã build và ký, không chạy trực tiếp từ source tree. Xác minh file manifest đầy đủ, resource được tìm thấy, loader tìm đúng library, config path đúng, data persistence qua restart, log/temp được tạo đúng chỗ và service start/stop/restart thành công.

## 15. Chẩn đoán lỗi phân phối thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chạy được từ terminal nhưng service không start | Working directory hoặc environment khác. | Kiểm tra service identity, effective config và absolute paths. |
| Permission denied khi ghi log | Log path nằm trong install directory hoặc owner sai. | Kiểm tra process identity, ACL/mode và log directory. |
| Không tìm thấy config | Path phụ thuộc current directory hoặc install mode. | Ghi resolved config path và source precedence. |
| File bị reset sau upgrade | Local config bị package thay thế. | Kiểm tra manifest replace policy và config ownership. |
| Dữ liệu mất sau reinstall | Data đặt trong install directory hoặc uninstall policy xóa nhầm. | Kiểm tra data path và lifecycle. |
| Thư viện load sai phiên bản | Search path hoặc dependency manifest không rõ. | Kiểm tra loaded module path, version và ABI. |
| Container crash khi startup | Root filesystem read-only nhưng app ghi vào install path. | Kiểm tra writable mounts và runtime path. |
| Service chạy bằng admin mới hoạt động | Permission/ownership thiết kế sai. | Xác định đúng file cần đọc/ghi và cấp quyền tối thiểu. |
| Upgrade không tương thích database | Schema migration không hỗ trợ đường nâng cấp. | Kiểm tra schema version, backup và migration log. |
| Secret xuất hiện trong log | Config dump không redacted. | Kiểm tra logging, diagnostics và snapshot policy. |
| Uninstall để lại file không rõ nguồn | Generated data/config không thuộc package manifest. | Dùng ownership inventory và cleanup report. |
| Package chạy trên máy build nhưng không máy sạch | Dependency ngầm hoặc file không được đóng gói. | Test clean install và dependency scan. |

## 16. Ví dụ tổng hợp: phân phối một service

Giả sử một service nhận request, xử lý file và lưu trạng thái vào database cục bộ. Gói phân phối cần binary, library, default config và schema. Khi cài đặt, installer tạo service account, config directory, data directory, state/log directory và đặt quyền.

### 16.1. File layout khái niệm

```text
install/
    bin/service
    lib/runtime-library
    share/schema/document-v2.json
    defaults/service.example.yaml

config/
    service.yaml

data/
    service.db
    documents/

state/
    checkpoint
    service.sock

logs/
    service.log

cache/
    parsed-metadata/

tmp/
    request-<unique-id>.part
```

### 16.2. Permission intent

- Runtime identity chỉ đọc install/bin, lib, share và config cần thiết.
- Installer/update identity ghi install/.
- Administrator quản lý config/service.yaml.
- Service account ghi data/, state/, logs/, cache/ và tmp/ trong scope riêng.
- Secret được cấp riêng và chỉ service identity có quyền đọc.
- User không liên quan không được đọc database hoặc secret.
- Không có vùng RWX theo policy W^X của nền tảng.

### 16.3. Upgrade flow

1. Stage binary và library mới.
2. Validate package và dependency.
3. Backup database/config theo policy.
4. Drain request và dừng service.
5. Chạy schema migration.
6. Activate program files mới.
7. Start service và kiểm tra readiness.
8. Giữ rollback point trong thời gian quy định.
9. Chỉ cleanup file cũ sau khi xác nhận thành công.

Thứ tự thực tế phụ thuộc package manager và yêu cầu downtime. Nếu binary mới không đọc được schema cũ, migration và activation phải được thiết kế như một giao dịch triển khai có recovery plan.

### 16.4. Uninstall flow

1. Dừng service.
2. Xóa registration và program files.
3. Xóa cache/temp theo policy.
4. Giữ data và local config mặc định.
5. Lưu log/audit theo retention.
6. Báo rõ các thư mục còn lại và cách xóa nếu operator yêu cầu.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Chỉ cần đóng gói executable." | Runtime còn cần library, config, schema, resource và dependency phù hợp. |
| "Mọi file nên nằm cạnh binary." | Config, data, state, cache và log có vòng đời/quyền khác nhau. |
| "Current working directory luôn là thư mục ứng dụng." | Launcher/service/container có thể đặt working directory khác. |
| "Service không ghi được file thì cấp quyền admin là xong." | Cần đặt file vào đúng data/state/log path và cấp quyền tối thiểu. |
| "Upgrade có thể thay toàn bộ thư mục ứng dụng." | Local config và user data cần được giữ theo lifecycle riêng. |
| "Uninstall phải xóa tất cả để sạch." | Data, config và audit có thể cần giữ; cleanup cần policy rõ. |
| "Sample config có thể chứa credential mẫu dùng chung." | Sample nên dùng placeholder; secret cần provisioning riêng. |
| "chmod rộng giải quyết được permission trên mọi OS." | Windows ACL, directory traversal, mount policy và service identity cần xử lý theo nền tảng. |
| "File mode 0644 là đủ để bảo vệ mọi file." | Quyền cần xét owner, group, ACL, directory, inheritance và secret sensitivity. |
| "Container chạy root sẽ tránh mọi lỗi permission." | Nó tăng quyền và che giấu lỗi; nên chuẩn bị đúng writable mounts cho non-root. |
| "Digest giống nhau chứng minh package đến từ nhà phát hành đáng tin." | Digest kiểm tra nội dung; signature và trust chain xác thực nguồn phát hành. |
| "Package chạy trên máy build là đã tương thích." | Cần clean install, OS/architecture/ABI matrix và test với dependency được khai báo. |
| "Cache và data có thể xóa như nhau." | Cache thường tái tạo được; data có giá trị cần backup và retention. |
| "Runtime có thể tự sửa install files khi cần." | Install files nên do installer/updater quản lý; runtime ghi vào vùng mutable riêng. |

## 18. Bài tập tự kiểm tra

### Bài 1. Phân loại file

Một service có executable, file YAML, database, cache, log và socket.

- File nào thuộc program files?
- File nào cần giữ qua upgrade?
- File nào có thể dọn theo policy?
- Socket nên nằm ở vùng nào?

**Gợi ý:** Executable thuộc install; YAML local config cần giữ; database là user/application data; cache có thể tạo lại; log theo retention; socket thuộc runtime state.

### Bài 2. Thiết kế quyền

Service chạy bằng tài khoản riêng. Nó cần đọc binary/config và ghi database/log.

- Vì sao không nên cho service ghi install directory?
- Những thư mục nào cần quyền write?
- Admin và service account nên có quyền gì với config?

**Gợi ý:** Tách install khỏi mutable data. Service ghi data/log/state/cache; installer ghi install; admin sửa config, service chỉ đọc nếu không có dynamic write requirement.

### Bài 3. Path resolution

Ứng dụng chạy từ IDE được nhưng service manager không tìm thấy config tương đối.

- Vì sao current working directory thay đổi?
- Nên xác định config path theo nguồn nào?
- Diagnostics cần ghi gì?

**Gợi ý:** Working directory do launcher quyết định. Dùng explicit config path hoặc OS config directory policy; ghi resolved path, source và lỗi access.

### Bài 4. Upgrade và local config

Package mới thay default config và thêm hai khóa. Máy production đã có file config được operator sửa.

- Installer nên làm gì?
- Làm sao phát hiện khóa deprecated hoặc mới?
- Vì sao không ghi đè file cũ?

**Gợi ý:** Preserve local config, cung cấp sample mới hoặc migration/diff; validate schema và báo operator. Ghi đè có thể làm mất quyết định vận hành.

### Bài 5. Secret provisioning

Database password cần được dùng bởi service.

- Vì sao không đưa password vào package?
- Những cách provisioning nào phù hợp?
- Snapshot/log nên ghi gì?

**Gợi ý:** Package là artifact dùng chung và có thể bị phân phối rộng. Dùng secret manager, credential store hoặc protected file; ghi reference/version, không ghi plaintext.

### Bài 6. Container read-only

Container chạy với root filesystem read-only nhưng service cố tạo file cạnh executable.

- Đây là vấn đề gì?
- Những mount nào có thể cần writable?
- Vì sao chạy privileged không phải giải pháp mặc định?

**Gợi ý:** App phụ thuộc install path writable. Chuyển state/data/cache/tmp sang volume hoặc tmpfs được cấp; privileged làm tăng quyền quá mức.

### Bài 7. Data migration và rollback

Version mới nâng database schema nhưng sau đó health check thất bại và cần rollback binary.

- Vì sao rollback binary có thể không đủ?
- Cần chuẩn bị gì trước migration?
- Expand/contract giúp gì?

**Gợi ý:** Binary cũ có thể không đọc schema mới. Backup/checkpoint và compatibility plan cần có; expand/contract cho phép nhiều version cùng hoạt động trong giai đoạn chuyển tiếp.

### Bài 8. Clean-install test

Một package chạy tốt trên máy developer nhưng thiếu thư viện trên máy khách.

- Vì sao test source tree không phát hiện?
- Cần kiểm thử theo cách nào?
- Manifest nên mô tả gì?

**Gợi ý:** Máy developer có dependency ngầm. Cài package trên image sạch, kiểm tra loader và runtime; manifest khai báo version/architecture/ABI của dependency.

## Ghi nhớ

- Program files, config, user data, runtime state, cache, log, temp và secret có vòng đời và quyền khác nhau.
- Install directory nên chứa file thuộc package và thường không writable với runtime identity.
- Local config và user data cần được giữ qua upgrade theo policy.
- Path phải được resolve theo install mode và OS API; không dựa vào current working directory tình cờ.
- Quyền file và directory khác nhau; directory traverse/search là điều kiện để truy cập file con.
- Installer có thể cần quyền cao, nhưng service runtime nên chạy bằng identity riêng với least privilege.
- Secret cần được provision riêng, redacted trong log và giới hạn quyền đọc.
- Data schema/migration cần version, backup, interruption handling và rollback strategy.
- Package manifest nên mô tả file, dependency, target ABI, permission intent và replacement/uninstall policy.
- Container read-only cần writable mount rõ cho data/state/cache/temp; không nên chạy privileged để che lỗi path.
- Kiểm thử package phải dùng clean environment và quyền giống deployment thực tế.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
