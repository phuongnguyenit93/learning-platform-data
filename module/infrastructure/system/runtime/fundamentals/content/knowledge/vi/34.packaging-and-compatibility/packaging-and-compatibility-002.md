# Gói kèm runtime và sử dụng runtime được cài đặt riêng

Khi phân phối một phần mềm, nhà phát hành phải quyết định runtime cần thiết sẽ đi cùng ứng dụng hay được cung cấp sẵn bởi môi trường triển khai. Hai mô hình thường gặp là **gói kèm runtime (bundled/self-contained runtime)** và **sử dụng runtime được cài đặt riêng (shared/system-installed runtime)**.

Với mô hình gói kèm, artifact triển khai chứa runtime riêng mà ứng dụng cần, thường nằm trong thư mục cài đặt hoặc image của ứng dụng. Với mô hình cài đặt riêng, ứng dụng dựa vào runtime do hệ điều hành, nền tảng, quản trị viên hoặc một bộ cài đặt độc lập cung cấp. Ứng dụng phải tìm thấy runtime phù hợp và kiểm tra khả năng tương thích trước khi khởi chạy.

Không có mô hình nào luôn tốt hơn. Gói kèm giúp kiểm soát phiên bản và giảm phụ thuộc vào cấu hình máy đích, nhưng làm artifact lớn hơn và chuyển trách nhiệm cập nhật runtime về phía nhà phát hành ứng dụng. Runtime dùng chung tiết kiệm dung lượng, cho phép quản trị viên vá một bản runtime cho nhiều ứng dụng, nhưng tạo ra phụ thuộc vào trạng thái và chính sách của máy triển khai.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Khái niệm bao gồm các thành phần thực thi, thư viện nền, loader, dịch vụ hỗ trợ và cấu hình mà chương trình cần; không giới hạn ở runtime của một ngôn ngữ lập trình.

## 1. Runtime được phân phối gồm những gì?

Runtime là tập thành phần giúp chương trình được nạp, thực thi và tương tác với môi trường. Tùy hệ thống, runtime có thể gồm:

- Executable hoặc host process hỗ trợ thực thi.
- Shared libraries hoặc module nền.
- Garbage collector, scheduler hoặc memory manager nếu nền tảng sử dụng.
- JIT/AOT support và code loader.
- Runtime services như thread, exception, I/O, networking hoặc diagnostics.
- Native system libraries mà runtime cần.
- Configuration, certificates hoặc metadata đi kèm.
- Công cụ khởi chạy, launcher và bootstrapper.

Không phải mọi dependency đều nên hoặc có thể đóng gói. Kernel, driver, firmware, system call interface và một số OS framework thường do môi trường cung cấp. Vì vậy, “gói kèm runtime” không đồng nghĩa ứng dụng mang theo toàn bộ hệ điều hành.

## 2. Hai mô hình triển khai chính

**Bundled runtime** đặt một bản runtime riêng trong artifact hoặc thư mục ứng dụng. Launcher của ứng dụng được cấu hình để sử dụng bản đó.

**Shared/system-installed runtime** yêu cầu runtime được cài đặt ở một vị trí chung trên máy hoặc được quản lý bởi nền tảng. Ứng dụng phát hiện và chọn một bản đáp ứng contract của nó.

~~~mermaid
flowchart TD
    A["Application launch"]
    A --> B{"Runtime packaging model"}
    B --> C["Bundled / app-local runtime"]
    B --> D["Shared / system-installed runtime"]
    C --> E["Resolve runtime inside app package"]
    D --> F["Discover installed runtime"]
    E --> G["Check compatibility"]
    F --> G
    G --> H["Start application"]
~~~

Trong cả hai mô hình, ứng dụng vẫn cần kiểm tra OS, architecture, ABI, version và các dependency bên ngoài. Khác biệt chính là ai cung cấp runtime và nơi runtime được tìm thấy.

## 3. Gói kèm runtime (bundled runtime)

Một gói bundled thường chứa ứng dụng cùng runtime riêng trong một thư mục hoặc image. Ví dụ cấu trúc khái niệm:

~~~text
Product/
  launcher
  app/
    application files
    configuration/
  runtime/
    runtime host
    libraries/
    modules/
  dependencies/
    native libraries/
~~~

Launcher xác định runtime nằm trong package và khởi chạy bằng đường dẫn cụ thể. Runtime có thể được đóng gói cùng installer, archive, application bundle hoặc container image.

Ưu điểm:

- Nhà phát hành kiểm soát phiên bản runtime đã kiểm thử.
- Không phụ thuộc máy đích đã cài đúng runtime hay chưa.
- Có thể dùng cấu hình và module riêng cho ứng dụng.
- Dễ tái tạo môi trường hơn nếu các dependency liên quan cũng được khóa.
- Có thể triển khai nhiều ứng dụng với runtime khác nhau trên cùng máy.

Đánh đổi:

- Artifact lớn hơn và có thể chứa bản runtime trùng lặp.
- Nhà phát hành phải theo dõi và phát hành bản vá runtime.
- Nhiều ứng dụng có thể dùng các bản runtime khác nhau, tăng chi phí vận hành.
- Cần quản lý update, rollback và cleanup runtime cùng ứng dụng.

## 4. Runtime được cài đặt riêng (shared/system-installed runtime)

Ở mô hình này, runtime được cài đặt độc lập với ứng dụng. Nó có thể được cung cấp bởi OS package manager, installer của nền tảng, bộ cài đặt runtime riêng hoặc đội vận hành.

Ví dụ cấu trúc khái niệm:

~~~text
Machine/
  shared-runtimes/
    runtime-version-A/
    runtime-version-B/
  applications/
    product-one/
    product-two/
~~~

Ứng dụng khởi động thông qua runtime đã cài hoặc tìm runtime qua registry, well-known path, service manager, loader configuration hay API discovery của nền tảng.

Ưu điểm:

- Nhiều ứng dụng có thể chia sẻ cùng runtime.
- Giảm dung lượng mỗi gói ứng dụng.
- Quản trị viên có thể vá runtime tập trung.
- Runtime có thể được quản lý theo chính sách máy hoặc tổ chức.
- Có thể tận dụng runtime đã được cài và kiểm tra sẵn.

Đánh đổi:

- Ứng dụng phụ thuộc vào runtime hiện diện và tương thích trên máy.
- Một bản nâng cấp dùng chung có thể ảnh hưởng nhiều ứng dụng.
- Máy có thể chứa nhiều runtime version và discovery có thể chọn nhầm.
- Cần quy định ai cài, ai cập nhật và ai chịu trách nhiệm hỗ trợ runtime.
- Cùng một ứng dụng có thể hoạt động khác nhau giữa các máy do runtime inventory khác nhau.

## 5. Mô hình lai và runtime app-local

Không phải triển khai nào cũng hoàn toàn bundled hoặc hoàn toàn shared.

Các mô hình lai thường gặp:

- Ứng dụng đóng gói runtime host nhưng dùng system libraries của OS.
- Ứng dụng mang runtime private, nhưng dùng driver hoặc framework do OS cung cấp.
- Ứng dụng dùng shared runtime mặc định, nhưng có thể chọn app-local runtime khi cần.
- Một container image chứa runtime user-space riêng nhưng chia sẻ kernel host.
- Installer cài runtime vào thư mục riêng có version, không đăng ký thành runtime toàn hệ thống.
- Ứng dụng mang một số module nền nhưng dùng runtime service chung.

Cần mô tả rõ thành phần nào được đóng gói và thành phần nào là prerequisite của môi trường. Từ “self-contained” thường có nghĩa tự chứa trong phạm vi đã công bố, không có nghĩa không phụ thuộc OS, kernel, CPU hoặc device driver.

## 6. Ai chịu trách nhiệm cung cấp và cập nhật runtime?

Trách nhiệm vận hành khác nhau giữa hai mô hình.

| Công việc | Bundled runtime | Shared runtime |
| --- | --- | --- |
| Chọn version | Nhà phát hành ứng dụng | Nhà phát hành và/hoặc quản trị viên |
| Cài đặt | Installer/deployment của ứng dụng | Installer hoặc package manager riêng |
| Patch security | Thường do nhà phát hành ứng dụng cập nhật package | Có thể do OS/platform administrator |
| Kiểm tra compatibility | Nhà phát hành kiểm thử runtime đi kèm | Ứng dụng phải tương thích với runtime được hỗ trợ |
| Rollback | Rollback package/image ứng dụng | Có thể cần giữ và chọn lại runtime version |
| Inventory | Theo artifact/release của ứng dụng | Theo inventory runtime toàn máy |
| Nhiều ứng dụng | Mỗi ứng dụng có thể mang bản riêng | Nhiều ứng dụng có thể chia sẻ bản cài |

Dù runtime được cài riêng, ứng dụng vẫn cần thông báo phiên bản tối thiểu/tối đa và các điều kiện tương thích. Dù runtime được bundled, nhà phát hành vẫn phải theo dõi bản vá bảo mật của runtime và phát hành artifact cập nhật.

## 7. Runtime discovery và lựa chọn bản runtime

Khi khởi chạy, ứng dụng hoặc launcher phải xác định runtime nào sẽ được dùng.

Với bundled runtime, discovery thường ưu tiên đường dẫn đã biết bên trong package. Với shared runtime, discovery có thể dựa trên:

- Runtime registry hoặc metadata của installer.
- Well-known installation directory.
- OS service/API discovery.
- Environment variable được tài liệu hóa.
- Launcher configuration.
- Version inventory và compatibility metadata.
- Architecture/ABI của process và runtime.

Thứ tự tìm kiếm cần ổn định và có thể quan sát. Không nên chọn runtime chỉ vì nó xuất hiện đầu tiên trong PATH hoặc một search path rộng nếu điều đó có thể nạp nhầm phiên bản.

Launcher nên ghi lại runtime path, version, architecture và lý do lựa chọn ở mức diagnostics phù hợp.

## 8. Version requirement và compatibility contract

Ứng dụng cần mô tả runtime mà nó yêu cầu. Contract có thể gồm:

- Runtime family hoặc implementation.
- Minimum version.
- Maximum version nếu có giới hạn.
- Patch/security level tối thiểu.
- Supported OS và architecture.
- ABI/API level.
- Feature hoặc capability cần thiết.
- Runtime configuration cần thiết.
- Những version đã được kiểm thử.

Một range quá rộng có thể cho phép runtime mới có thay đổi hành vi. Một range quá hẹp có thể khiến ứng dụng từ chối bản vá tương thích. Chính sách nên phân biệt compatibility guarantee của nhà cung cấp với những version thực tế đã được ứng dụng xác minh.

Không nên chỉ so sánh version string theo thứ tự từ điển. Cần dùng version scheme và compatibility metadata đúng với runtime đó.

## 9. Pinning, roll-forward và roll-back

Ba chính sách thường gặp:

- **Pinning:** chọn một runtime version cụ thể hoặc một tập version đã được xác định.
- **Roll-forward:** cho phép dùng bản runtime mới hơn trong một phạm vi tương thích.
- **Roll-back:** quay lại bản runtime hoặc artifact trước đó khi bản mới gây regression.

Pinning tăng tính tái lập nhưng có thể khiến ứng dụng bỏ lỡ security patch nếu không có quy trình nâng version. Roll-forward giúp nhận bản vá hoặc feature mới nhanh hơn nhưng cần kiểm thử compatibility. Roll-back cần giữ artifact/runtime cũ và bảo đảm dữ liệu, config hoặc format state tương thích khi quay lại.

Một policy tốt có thể pin major/minor, cho phép patch update trong phạm vi đã hỗ trợ, và yêu cầu kiểm thử trước khi roll-forward qua thay đổi lớn. Đây chỉ là ví dụ; semantics phải theo runtime và cam kết của nhà cung cấp.

## 10. Side-by-side runtime và xung đột phiên bản

Side-by-side installation cho phép nhiều phiên bản runtime cùng tồn tại trên một máy. Mỗi ứng dụng chọn phiên bản phù hợp thay vì bắt buộc toàn máy chỉ có một bản.

Lợi ích:

- Ứng dụng cũ tiếp tục dùng runtime đã kiểm thử.
- Ứng dụng mới có thể dùng runtime mới.
- Có thể thử nghiệm nâng cấp theo từng ứng dụng.
- Giảm xung đột khi các ứng dụng có lịch release khác nhau.

Rủi ro:

- Dung lượng đĩa và chi phí patch tăng.
- Runtime cũ có thể tồn tại lâu và trở thành rủi ro bảo mật.
- Discovery có thể chọn nhầm version.
- Các thư viện native dùng chung có thể xung đột dù runtime host khác nhau.
- Vận hành khó hơn nếu không có inventory và lifecycle policy.

Cần biết runtime nào được ứng dụng nào sử dụng, không chỉ biết máy có những version nào được cài.

## 11. Shared runtime và tác động dây chuyền

Một bản runtime dùng chung tạo ra lợi ích cập nhật tập trung, nhưng cũng tạo blast radius lớn hơn.

Nếu runtime được nâng cấp và thay đổi behavior, nhiều ứng dụng cùng dùng nó có thể bị ảnh hưởng. Nếu bản runtime bị lỗi hoặc bị gỡ nhầm, nhiều ứng dụng có thể không khởi động được.

Các biện pháp giảm rủi ro:

- Dùng side-by-side version khi nền tảng hỗ trợ.
- Không thay thế runtime đang được dùng mà không có compatibility policy.
- Kiểm kê consumer trước khi gỡ bản cũ.
- Test ứng dụng đại diện trước khi rollout toàn máy/fleet.
- Dùng staged rollout và rollback.
- Theo dõi lỗi startup, crash và runtime diagnostics sau update.

Không nên xem runtime dùng chung là một thành phần có thể thay đổi mà không cần phối hợp với ứng dụng tiêu thụ.

## 12. Security patching và servicing

Runtime có thể chứa parser, loader, network stack, cryptographic support, memory manager hoặc các thành phần có lỗ hổng bảo mật. Việc vá runtime là một phần của security maintenance.

Với bundled runtime, nhà phát hành ứng dụng cần:

- Theo dõi advisory và bản vá từ nhà cung cấp runtime.
- Xác định release ứng dụng nào đang mang bản runtime dễ tổn thương.
- Tạo package mới và kiểm thử.
- Phân phối bản cập nhật tới mọi kênh hỗ trợ.
- Có deadline và policy cho runtime hết hỗ trợ.

Với shared runtime, quản trị viên có thể vá một bản dùng chung, nhưng phải biết ứng dụng nào phụ thuộc vào nó và phạm vi tương thích. Không nên trì hoãn patch vô thời hạn vì một ứng dụng chưa được kiểm thử; cần policy exception có owner và thời hạn.

## 13. Dung lượng, memory footprint và startup cost

Bundled runtime thường tăng kích thước artifact và dung lượng cài đặt. Shared runtime có thể giảm tổng dung lượng nếu nhiều ứng dụng dùng chung một bản.

Tuy nhiên, dung lượng đĩa không phải chi phí duy nhất:

- Runtime riêng có thể tăng memory footprint của mỗi process.
- Runtime dùng chung trên disk không nhất thiết chia sẻ heap hoặc process memory.
- Runtime initialization có thể ảnh hưởng cold-start.
- Cache và module loading có thể tạo chi phí khác nhau.
- Nhiều version cùng tồn tại làm tăng disk usage và patch workload.
- Runtime bundled có thể cho phép tối ưu module set và bỏ thành phần không cần.

Không nên giả định shared runtime đồng nghĩa nhiều process chia sẻ cùng memory. Điều đó phụ thuộc kiến trúc process, OS page sharing, file mapping và runtime implementation.

## 14. Compatibility với OS, architecture và ABI

Runtime package phải phù hợp với máy đích:

- OS family và version.
- CPU architecture, bitness và instruction set.
- ABI và calling convention.
- Native system libraries.
- Kernel feature hoặc system API.
- Filesystem và loader behavior.
- Security policy và permission.
- Device/driver support nếu runtime cần.

Một runtime version có thể hỗ trợ cùng API nhưng không tương thích binary với architecture hoặc ABI khác. Package manager cần chọn đúng artifact cho target. Nếu ứng dụng bundled runtime nhưng native dependency bên ngoài không tương thích, startup vẫn có thể thất bại.

Cần kiểm tra toàn bộ compatibility chain: application → runtime → native library → OS/kernel → hardware.

## 15. Runtime và native system dependencies

Bundling runtime không tự đóng gói mọi shared library mà runtime cần. Một số native dependency có thể được cung cấp bởi OS hoặc phải cài thêm.

Cần xác định:

- Shared library nào được bundled.
- Library nào được resolve từ system path.
- ABI/version tối thiểu của system library.
- Có fallback hoặc compatibility layer không.
- Có được phép đặt private copy của system library không.
- Cách xử lý xung đột symbol và duplicate library.
- Ai chịu trách nhiệm patch native dependency.

Trộn private system library với shared system library mà không kiểm soát có thể gây symbol/version conflict. Không nên copy tùy tiện thư viện lõi của OS vào application directory nếu nền tảng không hỗ trợ cách đó.

## 16. Installer, archive và package layout

Runtime có thể được phân phối qua:

- Installer có bước kiểm tra prerequisite.
- Archive tự giải nén.
- Application bundle.
- OS package.
- Container image.
- Image/template cho VM.
- Managed deployment package.

Installer cần quyết định runtime đã có chưa, có đúng version không, có cần cài side-by-side không và có quyền cài system-wide không.

Với bundled package, layout cần ổn định và launcher phải resolve runtime theo vị trí của package. Với shared runtime, installer cần phát hiện prerequisite và cung cấp thông báo rõ nếu thiếu hoặc không tương thích.

Không nên để installer âm thầm tải một runtime khác từ nguồn không được xác minh.

## 17. Container image và runtime user-space

Container image thường chứa application và runtime user-space cần thiết. Điều này gần với mô hình bundled trong phạm vi filesystem của image.

Tuy nhiên, container vẫn chia sẻ kernel host và phụ thuộc vào:

- Host OS/kernel compatibility.
- CPU architecture.
- Container runtime.
- Device mapping và driver.
- Mount, secret và environment.
- Network và service bên ngoài.

Một image có thể chứa runtime riêng nhưng không thể mang kernel riêng theo nghĩa container thông thường. Nếu cần kernel guest riêng, VM hoặc một công nghệ isolation khác có thể phù hợp hơn.

Nên pin image bằng digest, ghi base image và runtime version, đồng thời cập nhật/rebuild image khi runtime hoặc OS user-space có bản vá.

## 18. Runtime được cài đặt bởi OS package manager

Khi runtime được quản lý bởi OS package manager, tổ chức có thể dùng policy chung để cài, vá, kiểm kê và gỡ bỏ.

Ưu điểm:

- Tận dụng repository và quy trình ký package của OS.
- Có thể tự động nhận security update.
- Quản lý dependency và file ownership tập trung.
- Dễ kiểm tra inventory ở cấp máy.

Cần chú ý:

- Repository version có thể khác giữa distribution/release.
- Package manager có thể cập nhật theo policy của hệ thống.
- Ứng dụng có thể yêu cầu version mới hơn hoặc cũ hơn.
- Package có thể bị gỡ khi dependency graph thay đổi.
- Runtime system-wide có thể được nhiều ứng dụng dùng chung.

Ứng dụng nên khai báo prerequisite và compatibility range, còn quản trị viên quản lý package theo policy của tổ chức.

## 19. Runtime private theo ứng dụng và quyền truy cập

Một runtime đặt trong thư mục ứng dụng có thể tránh thay đổi runtime toàn máy và cho phép version riêng. Nhưng thư mục runtime phải được bảo vệ khỏi việc sửa đổi trái phép.

Cần xem xét:

- Owner và permission của thư mục cài đặt.
- Ai có quyền thay runtime binary/module.
- Update có xác minh signature/hash không.
- Runtime path có thể bị ghi đè qua environment không.
- Symlink hoặc search path có thể dẫn tới file khác không.
- User thường có thể cài plugin vào thư mục runtime không.
- Runtime update có atomic không.

Nếu thư mục runtime writable bởi user không tin cậy trong khi ứng dụng chạy với quyền cao, attacker có thể thay module được load và thực thi code với quyền của process.

## 20. Update runtime an toàn

Update runtime có thể làm thay đổi binary, module, configuration hoặc data format. Không nên ghi đè từng file đang được process sử dụng nếu điều đó tạo trạng thái nửa cũ nửa mới.

Một quy trình an toàn có thể là:

1. Tải artifact từ nguồn đã xác minh.
2. Kiểm tra signature, checksum và metadata.
3. Giải nén vào thư mục version mới.
4. Kiểm tra compatibility và cấu trúc package.
5. Chạy validation/smoke test.
6. Chuyển launcher hoặc active-version pointer atomically.
7. Khởi động instance mới và kiểm tra health.
8. Giữ bản cũ trong thời gian rollback cho phép.
9. Dọn bản cũ khi không còn consumer.

~~~mermaid
flowchart TD
    A["Download runtime package"]
    A --> V["Verify signature / hash"]
    V --> I["Install side-by-side"]
    I --> T["Compatibility and smoke test"]
    T --> S["Switch active runtime"]
    S --> H["Health check"]
    H -->|"Pass"| R["Retain previous for rollback"]
    H -->|"Fail"| B["Switch back to previous"]
~~~

Đối với shared runtime, update có thể cần phối hợp với mọi ứng dụng đang sử dụng. Với bundled runtime, update thường đi cùng release ứng dụng hoặc một cơ chế patch riêng.

## 21. Rollback và dữ liệu runtime

Rollback runtime không phải lúc nào cũng đơn giản. Runtime mới có thể đã:

- Chuyển đổi cache hoặc metadata.
- Ghi state theo format mới.
- Cập nhật database schema.
- Thay đổi serialization.
- Tạo file hoặc registry entry không tương thích bản cũ.
- Thay đổi behavior của module/plugin.

Trước khi rollback, cần xác định runtime update có thay đổi persistent state không. Nếu có, cần migration hai chiều hoặc restore snapshot phù hợp. Tốt nhất là tách update runtime khỏi migration dữ liệu không thể đảo ngược khi kiến trúc cho phép.

Rollback cũng cần kiểm tra dependency native và configuration có còn tương thích với runtime cũ hay không.

## 22. Reproducibility và runtime inventory

Để tái tạo một môi trường, cần ghi lại không chỉ version ứng dụng mà cả runtime thực tế:

- Runtime family, implementation và version.
- Runtime path hoặc package identity.
- Artifact hash/signature/build ID.
- OS, architecture và ABI.
- Native dependencies và version.
- Launcher/configuration và discovery policy.
- Environment flags có ảnh hưởng tới runtime selection.
- Container image digest hoặc VM image identity.
- Patch level và nguồn phân phối.

Bundled runtime giúp gắn runtime với application artifact, nhưng vẫn cần inventory native/system dependency. Shared runtime cần inventory ở cấp host và ánh xạ ứng dụng nào sử dụng phiên bản nào.

Không nên chỉ lưu chuỗi “runtime 5.x” nếu cần điều tra chính xác binary đã chạy.

## 23. Diagnostics khi runtime không được tìm thấy hoặc không tương thích

Khi khởi động thất bại, thông báo nên phân biệt:

- Runtime không được cài đặt.
- Không tìm thấy runtime ở search path.
- Có runtime nhưng version thấp hơn yêu cầu.
- Version mới không nằm trong compatibility range.
- Sai architecture hoặc bitness.
- Thiếu native library hoặc symbol.
- ABI không tương thích.
- Runtime bị hỏng hoặc signature không hợp lệ.
- Permission không cho phép đọc/chạy runtime.
- Cấu hình discovery trỏ tới runtime khác dự kiến.

Diagnostics nên ghi runtime candidate, path, version, architecture, rejection reason và policy đã dùng. Không nên chỉ trả “runtime not found” nếu thực tế là runtime được tìm thấy nhưng bị từ chối vì ABI hoặc security policy.

Tránh log secret hoặc environment đầy đủ khi thu thập diagnostics.

## 24. Kiểm thử compatibility matrix

Ứng dụng hỗ trợ nhiều runtime/OS/architecture cần một compatibility matrix rõ ràng.

| Trục kiểm thử | Các trường hợp cần xem xét |
| --- | --- |
| Runtime version | Minimum, current supported, latest patch, next candidate |
| Packaging model | Bundled, shared/system-installed, hybrid |
| OS | Các release được hỗ trợ và patch level |
| Architecture | x86-64, ARM64 hoặc target thực tế |
| ABI | Version/level và native dependency |
| Installation state | Runtime thiếu, một bản, nhiều bản |
| Update state | Fresh install, in-place update, side-by-side, rollback |
| Security | Runtime patched, expired, invalid signature |
| Deployment | Bare host, VM, container, offline installation |

Không nhất thiết kiểm thử mọi tổ hợp Cartesian nếu số lượng quá lớn. Có thể chọn pairwise coverage và ưu tiên tổ hợp rủi ro cao, nhưng phải ghi rõ vùng chưa được kiểm thử.

## 25. Offline, air-gapped và restricted deployment

Môi trường offline hoặc air-gapped không thể luôn tải runtime lúc cài đặt hoặc startup. Với các môi trường này:

- Bundled runtime có thể giảm dependency vào repository bên ngoài.
- Shared runtime có thể được phân phối qua internal package repository.
- Artifact cần signature/hash và provenance.
- Patch phải có quy trình import vào vùng mạng hạn chế.
- Installer cần fail rõ nếu prerequisite thiếu.
- Runtime inventory cần được lưu để audit.
- Rollback artifact phải có sẵn trong kho nội bộ.

Không nên tắt signature verification chỉ vì môi trường offline. Có thể xác minh offline bằng trust key và metadata đã được phân phối an toàn.

## 26. Licensing và điều kiện phân phối

Bundling runtime có thể kéo theo nghĩa vụ license khác với việc yêu cầu người dùng cài runtime riêng.

Cần kiểm tra:

- License có cho phép redistribute không?
- Có yêu cầu giữ copyright/notice không?
- Có nghĩa vụ cung cấp source hoặc relinkable object không?
- Có giới hạn theo mục đích hoặc số lượng triển khai không?
- Runtime có thành phần bên thứ ba với license riêng không?
- Có trademark hoặc attribution requirement không?
- Package có export/compliance restriction liên quan không?

Không nên giả định runtime miễn phí sử dụng thì luôn được phép đóng gói và phân phối lại. Cần kiểm tra license của từng thành phần trong artifact và lưu SBOM/license inventory.

## 27. Tiêu chí chọn bundled hay shared runtime

| Tiêu chí | Nghiêng về bundled | Nghiêng về shared |
| --- | --- | --- |
| Môi trường triển khai đa dạng | Kiểm soát runtime nhất quán | Có fleet chuẩn hóa tốt |
| Tái lập artifact | Muốn runtime gắn với release | Có inventory và provisioning tin cậy |
| Quản lý patch | Nhà phát hành kiểm soát release | Tổ chức có central servicing |
| Dung lượng | Chấp nhận package lớn hơn | Nhiều ứng dụng chia sẻ runtime |
| Version conflict | Cần version riêng theo ứng dụng | Các ứng dụng tương thích cùng version |
| Offline deployment | Có thể mang runtime trong package | Có internal repository đầy đủ |
| Governance | Team ứng dụng chịu trách nhiệm | Platform team quản lý runtime |
| Rollback | Rollback app + runtime cùng artifact | Có side-by-side và version selection |

Một quyết định tốt dựa trên ownership, security patching, compatibility contract, footprint, rollout và khả năng quan sát. Có thể dùng mô hình lai: runtime host bundled, system libraries được quản lý bởi OS, và remote service được quản lý riêng.

## 28. Quy trình thiết kế packaging và runtime selection

1. Liệt kê thành phần runtime và dependency native mà ứng dụng cần.
2. Phân loại thành phần bundled, app-local, system-provided và external prerequisite.
3. Xác định OS, architecture, ABI và runtime version range.
4. Chọn bundled, shared hoặc hybrid theo ownership và deployment model.
5. Định nghĩa discovery order và cách xác minh runtime candidate.
6. Xác định pinning, roll-forward, side-by-side và rollback policy.
7. Giao trách nhiệm patching, servicing và end-of-support.
8. Thiết kế installer, package layout, signature và provenance.
9. Kiểm soát permission và search path của runtime private.
10. Ghi inventory, SBOM và runtime identity.
11. Kiểm thử fresh install, upgrade, missing runtime, multiple versions và rollback.
12. Đo footprint, startup cost và runtime resource use.
13. Kiểm thử container/VM, offline và restricted deployment nếu hỗ trợ.
14. Theo dõi startup failures, runtime selection và compatibility rejection trong production.

## 29. Những nhầm lẫn cần tránh

**“Gói kèm runtime nghĩa là không phụ thuộc môi trường.”** Không. OS, kernel, architecture, driver và native system dependency vẫn có thể là prerequisite.

**“Shared runtime luôn tiết kiệm memory.”** Không. Nhiều process có thể vẫn có heap/runtime state riêng dù dùng cùng file runtime trên disk.

**“Runtime mới hơn luôn tương thích ngược.”** Không. Cần compatibility contract và kiểm thử theo version range.

**“Bundled runtime tự được vá khi OS update.”** Không. Nếu package mang bản private, nhà phát hành phải cập nhật artifact hoặc cơ chế servicing tương ứng.

**“Shared runtime chỉ cần cài một lần là xong.”** Không. Cần version selection, patch policy và inventory consumer.

**“Cùng runtime version string nghĩa cùng binary.”** Không. Vendor patch, build options, architecture và hash có thể khác.

**“Side-by-side runtime luôn gây xung đột.”** Không. Nó có thể là cách cô lập version hữu ích nếu discovery và cleanup được quản lý.

**“Container mang theo cả kernel.”** Không. Container thông thường chia sẻ kernel host, dù image chứa runtime user-space riêng.

**“Rollback runtime luôn an toàn.”** Không. State hoặc data format có thể đã thay đổi và không tương thích bản cũ.

**“Offline deployment có thể bỏ xác minh signature.”** Không. Nguồn gốc và integrity vẫn cần được xác minh.

**“Runtime miễn phí có thể redistribute tùy ý.”** Không. Điều kiện license và notice vẫn phải được kiểm tra.

## 30. Ghi nhớ

Gói kèm runtime và sử dụng runtime cài riêng là hai cách phân phối execution environment với trade-off khác nhau. Bundled runtime giúp ứng dụng kiểm soát version và giảm prerequisite trên máy đích; shared runtime giúp tập trung servicing và tránh lặp dung lượng, nhưng phụ thuộc vào inventory và policy của môi trường.

Hãy nhớ:

1. **Nói rõ phạm vi bundled:** runtime nào đi cùng, dependency nào vẫn do OS cung cấp.
2. **Kiểm soát discovery:** ghi runtime path, version, architecture và lý do lựa chọn.
3. **Định nghĩa compatibility:** version range, ABI, OS, architecture và capability.
4. **Có policy version:** pinning, roll-forward, side-by-side và rollback.
5. **Giao rõ trách nhiệm patch:** bundled và shared runtime có owner servicing khác nhau.
6. **Bảo vệ runtime private:** permission, signature, hash và loader path phải được kiểm soát.
7. **Tính cả chi phí vận hành:** artifact size, startup, memory, patching và fleet inventory.
8. **Kiểm thử lifecycle:** fresh install, upgrade, missing runtime, multi-version, failure và rollback.
9. **Giữ provenance:** package identity, SBOM, image digest và runtime inventory giúp tái tạo môi trường.

Mô hình phù hợp là mô hình có thể kiểm soát và giải thích được runtime thực tế mà ứng dụng sử dụng, ai chịu trách nhiệm cập nhật nó và điều gì xảy ra khi version không tương thích. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
