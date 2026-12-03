# Tài khoản thực thi, quyền và tài nguyên được kế thừa

## 1. Vì sao danh tính thực thi và tài nguyên kế thừa quan trọng?

Một chương trình không chạy trong khoảng trống. Khi hệ điều hành tạo process hoặc runtime khởi động một worker, chương trình chạy dưới một **danh tính thực thi (execution identity)** và nhận một tập quyền cùng tài nguyên ban đầu. Danh tính đó quyết định chương trình có thể đọc tệp nào, mở cổng mạng nào, truy cập thiết bị nào và thực hiện thao tác quản trị nào.

Process con còn có thể nhận lại một phần trạng thái từ process cha: environment variables, working directory, file descriptor hoặc handle, quyền truy cập đã được cấp, resource limits, signal state và một số thuộc tính thực thi khác. Những tài nguyên này không chỉ là dữ liệu tiện ích; chúng có thể mang theo **authority** — khả năng thực hiện hành động mà process con không thể tự tạo lại bằng quyền hiện tại.

Nếu một service chạy bằng tài khoản quá mạnh, hoặc vô tình truyền file descriptor, token hay biến môi trường nhạy cảm cho child process, lỗi trong child có thể ảnh hưởng tới nhiều tài nguyên hơn dự kiến. Ngược lại, nếu process thiếu nhóm, quyền hoặc handle cần thiết, nó có thể khởi động được nhưng thất bại khi thực hiện công việc.

Bài thuộc chương **Cấu hình môi trường** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Nội dung tập trung vào process, service, worker và child process trên các hệ điều hành; ví dụ POSIX/Linux và Windows được tách biệt vì mô hình credentials, handles và process creation không hoàn toàn giống nhau.

Sau bài này, người học có thể:

- Phân biệt danh tính người dùng của ứng dụng với danh tính process ở hệ điều hành.
- Hiểu user/group identity, effective credentials, token, privilege và capability.
- Giải thích vì sao quyền thực tế phụ thuộc cả identity lẫn tài nguyên được mở hoặc kế thừa.
- Nhận diện environment, working directory, file descriptor, handle và resource limit được truyền sang child.
- Phân biệt hành vi fork, exec và các API tạo process trên Windows.
- Thiết kế privilege separation và least privilege.
- Hạn chế rò rỉ handle, secret và quyền ngoài ý muốn.
- Kiểm tra danh tính và trạng thái thực thi khi chẩn đoán sự cố.

## 2. Execution identity là gì?

**Execution identity** là danh tính mà hệ điều hành dùng để đánh giá quyền của một process hoặc thread khi nó truy cập tài nguyên. Tùy nền tảng, identity có thể gồm user ID, group membership, security identifier, access token, credentials hoặc các thuộc tính bảo mật liên quan.

Không nên nhầm execution identity với:

- **Application user:** người đăng nhập vào ứng dụng, ví dụ khách hàng có tài khoản trong hệ thống.
- **Service identity:** tài khoản hoặc principal mà service dùng để chạy trên host.
- **Process identity:** danh tính hệ điều hành gắn với process đang thực thi.
- **Thread identity/impersonation context:** danh tính hoặc token có thể được áp dụng cho một thread trong một số mô hình.

Một web server có thể phục vụ hàng nghìn application user nhưng tất cả request vẫn được xử lý bởi worker process chạy dưới cùng một service identity. Nếu ứng dụng cần truy cập tài nguyên thay mặt người dùng, nó phải dùng cơ chế delegation/impersonation được kiểm soát; không thể suy ra quyền OS từ user ID trong database ứng dụng.

## 3. Identity, authentication và authorization

Ba khái niệm có liên quan nhưng khác nhau:

- **Identity:** principal nào đang thực hiện hành động?
- **Authentication:** bằng cách nào xác minh principal đó?
- **Authorization:** principal đã xác thực được phép làm gì trên tài nguyên cụ thể?

Process identity thường được thiết lập khi service manager, shell hoặc API tạo process. Hệ điều hành sau đó dùng credentials/token và security policy để kiểm tra thao tác.

Một process có identity hợp lệ vẫn có thể bị từ chối truy cập do ACL, mandatory access control, sandbox, capability hoặc policy khác. Ngược lại, process có thể truy cập một tài nguyên thông qua handle đã được mở và kế thừa, dù nếu tự mở lại tài nguyên đó thì quyền hiện tại không cho phép.

## 4. Identity và quyền là hai phần của quyết định truy cập

Quyết định truy cập thường phụ thuộc vào nhiều yếu tố:

1. Danh tính principal và group membership.
2. Quyền hoặc capability được gắn với process/thread.
3. ACL hoặc policy của tài nguyên.
4. Security context của thao tác.
5. Handle/descriptor đã được cấp quyền từ trước.
6. Ràng buộc bổ sung như namespace, sandbox, integrity level hoặc mandatory policy.

~~~mermaid
flowchart TD
    A["Process thực hiện thao tác"]
    B["Execution identity"]
    C["Privileges / capabilities"]
    D["ACL / policy của tài nguyên"]
    E["Handle / descriptor đang có"]
    F["Sandbox / namespace / context"]
    G{"Access check"}
    H["Cho phép"]
    I["Từ chối"]
    A --> G
    B --> G
    C --> G
    D --> G
    E --> G
    F --> G
    G --> H
    G --> I
~~~

Sơ đồ là mô hình khái niệm. Hệ điều hành có thể kiểm tra các yếu tố theo thứ tự và cơ chế khác nhau; một số thao tác qua handle đã mở không cần thực hiện lại toàn bộ bước tra cứu tên và kiểm tra quyền như khi mở mới.

## 5. User và group identity trên POSIX

Trong mô hình POSIX, process có user ID và group ID. Trên Unix-like systems, các khái niệm thường gặp gồm:

- **Real UID/GID:** danh tính gốc gắn với process, thường liên quan tới người đã khởi chạy nó.
- **Effective UID/GID:** credentials thường được dùng trong nhiều phép kiểm tra quyền.
- **Saved set-user-ID/set-group-ID:** giá trị hỗ trợ một số chương trình chuyển đổi giữa privilege context đã lưu và context hiện tại.
- **Supplementary groups:** các group bổ sung mà process là thành viên.

Tên và semantics chính xác của từng API phụ thuộc POSIX và hệ điều hành. Linux còn có một số credential field riêng cho mục đích nội bộ hoặc kiểm tra filesystem.

### 5.1. Vì sao effective identity quan trọng?

Một chương trình có thể có real UID của người gọi nhưng effective UID khác do cách chương trình được khởi chạy hoặc cấu hình đặc biệt. Trong nhiều phép kiểm tra quyền filesystem, effective credentials có vai trò quyết định.

Không nên chỉ xem một giá trị UID rồi kết luận toàn bộ quyền của process. Cần kiểm tra cả real/effective/saved IDs, supplementary groups, capabilities và policy liên quan.

### 5.2. Supplementary groups

Một user có thể thuộc nhiều group. Process nhận supplementary group list khi được khởi tạo theo cấu hình hệ thống hoặc được thay đổi bởi thao tác có đủ quyền. Group membership có thể quyết định quyền đọc/ghi thư mục, thiết bị hoặc socket.

Nếu service cần truy cập một tài nguyên thông qua group, cần xác nhận group thực sự có trong credentials của process, không chỉ có trong cấu hình tài khoản trên máy.

## 6. Access token trên Windows

Windows dùng **access token** để mô tả security context của process hoặc thread. Token có thể chứa:

- User SID.
- Group SIDs và trạng thái enabled/deny-only.
- Privileges được cấp cho token.
- Restricted SIDs hoặc thông tin hạn chế.
- Integrity level và các thuộc tính bảo mật khác.
- Thông tin liên quan tới impersonation trong trường hợp thread dùng token riêng.

Khi process mở tài nguyên, Windows kiểm tra token với security descriptor/ACL của object. Thread có thể impersonate một client trong một số mô hình server, khiến thao tác của thread được kiểm tra theo token impersonation thay vì chỉ token chính của process.

Không nên coi access token chỉ là tên tài khoản. Hai process chạy cùng user có thể có token khác nhau về privileges, group state, integrity level hoặc restriction.

## 7. Privilege, capability và quyền trên tài nguyên

**Privilege** thường chỉ quyền thực hiện một loại thao tác đặc biệt. **Capability** là một mô hình biểu diễn quyền theo từng năng lực, giúp process chỉ có những quyền cụ thể cần thiết.

Ví dụ về năng lực:

- Bind vào một loại network port đặc biệt.
- Thay đổi thuộc tính hệ thống.
- Truy cập thiết bị.
- Quản lý process khác.
- Đọc một tập tệp hoặc thư mục.

Một process có quyền đọc tệp A không có nghĩa nó có quyền đọc tệp B. Quyền trên một tài nguyên cụ thể thường còn phụ thuộc ACL, ownership, namespace và policy của hệ thống.

### 7.1. Linux capabilities

Linux chia một số quyền từng gắn với root thành các capability nhỏ hơn. Process có thể mang các tập capability như permitted, effective, inheritable, bounding và ambient theo semantics của kernel.

Capability giúp giảm nhu cầu chạy toàn bộ service dưới UID 0. Tuy vậy, cấp capability vẫn cần thận trọng: một capability mạnh có thể cho phép thay đổi trạng thái hệ thống hoặc vượt qua một số kiểm tra thông thường.

### 7.2. Windows privileges

Windows token có thể chứa các privilege như quyền backup, debug hoặc quản lý một số tài nguyên hệ thống. Privilege có thể được bật/tắt theo quy tắc token và API. Việc một tài khoản là administrator không có nghĩa mọi thread đều thực hiện mọi thao tác mà không cần xét token, UAC, integrity level và ACL.

## 8. Least privilege

**Least privilege (quyền tối thiểu)** là nguyên tắc cấp cho process đúng những quyền cần thiết để thực hiện nhiệm vụ, trong đúng thời gian cần thiết.

Một service chỉ cần đọc cấu hình và ghi log không nên chạy với quyền quản trị toàn máy. Một worker xử lý dữ liệu không tin cậy không nên có quyền đọc secret database nếu nó không cần. Một process nhận dữ liệu không tin cậy không nên giữ quyền ghi vào thư mục chứa executable hoặc cấu hình hệ thống.

Các cách áp dụng:

- Dùng service account riêng cho từng workload.
- Tách worker có quyền cao khỏi worker xử lý dữ liệu không tin cậy.
- Chỉ cấp capability/privilege cần thiết.
- Dùng ACL giới hạn đường dẫn và object.
- Mở tài nguyên cần thiết ở giai đoạn bootstrap rồi giảm privilege nếu thiết kế cho phép.
- Giới hạn handle/descriptor được truyền sang child.
- Thu hồi quyền hoặc đóng tài nguyên khi không còn cần.

Least privilege không chỉ là chọn user ít quyền; nó còn là giới hạn các authority đã được mở hoặc kế thừa.

## 9. Privilege separation và giảm quyền sau bootstrap

Một chương trình đôi khi cần quyền cao trong giai đoạn khởi tạo để thực hiện một số thao tác, sau đó chỉ cần quyền thấp hơn cho công việc chính.

Mô hình khái niệm:

1. Khởi động trong security context được kiểm soát.
2. Mở hoặc nhận những tài nguyên đặc quyền cần thiết.
3. Chuẩn bị dữ liệu và cấu trúc nội bộ.
4. Giảm quyền hoặc chuyển sang worker ít quyền.
5. Chỉ cung cấp các handle/capability cần cho worker.

~~~mermaid
flowchart TD
    A["Privileged bootstrap"]
    B["Acquire required resources"]
    C["Drop / restrict privileges"]
    D["Start restricted worker"]
    E["Serve limited operations"]
    A --> B --> C --> D --> E
~~~

Đây là mô hình thiết kế, không phải công thức gọi API áp dụng nguyên xi cho mọi OS. Trình tự thay đổi UID/GID, supplementary groups, capabilities hoặc token có thể khác nhau. Nếu giảm quyền quá sớm, chương trình có thể không mở được tài nguyên; nếu giảm quyền không đầy đủ, quyền cao có thể còn tồn tại qua saved IDs, capabilities, inherited handles hoặc token.

## 10. Giảm quyền trên POSIX

Một chương trình POSIX cần chuyển sang user/group ít quyền hơn phải xét thứ tự và toàn bộ credential state:

- Thiết lập supplementary groups phù hợp trước khi bỏ quyền cần thiết để thay đổi chúng.
- Thiết lập group identity theo policy.
- Thiết lập user identity và xử lý saved IDs theo yêu cầu.
- Kiểm tra mọi lời gọi thay đổi credentials có thành công.
- Xử lý capability còn sót lại nếu nền tảng sử dụng capability.
- Xác nhận process không còn đường quay lại privilege cũ ngoài ý muốn.

Các API như `setgroups`, `setresgid` và `setresuid` có semantics riêng; quyền gọi chúng phụ thuộc credentials và policy hiện tại. Không nên sao chép một chuỗi lệnh từ ví dụ rồi dùng cho mọi hệ thống mà không kiểm tra tài liệu nền tảng.

Một cách đơn giản và an toàn hơn thường là để service manager khởi chạy process ngay dưới service identity ít quyền cần thiết, thay vì tự khởi động privileged rồi tự hạ quyền.

## 11. Impersonation và delegation

Một service có thể cần truy cập tài nguyên thay mặt client. Khi đó có hai mô hình:

- **Service identity:** service dùng quyền của chính nó để truy cập tài nguyên.
- **Impersonation/delegation:** một thread hoặc operation tạm dùng security context của client theo cơ chế được hệ điều hành hỗ trợ.

Impersonation cần có scope rõ ràng:

1. Bắt đầu impersonation.
2. Thực hiện thao tác cần quyền client.
3. Kết thúc impersonation và khôi phục identity trước đó.

Nếu quên revert, các thao tác tiếp theo có thể vô tình chạy dưới quyền client. Trong môi trường thread pool, không được để impersonation context rò rỉ sang request khác.

Delegation qua nhiều hop còn cần cấu hình xác thực và policy riêng; có token của client không đồng nghĩa có thể tự động dùng nó ở máy khác.

## 12. Tài nguyên được kế thừa là gì?

Khi tạo child process hoặc khởi động một runtime mới, một số trạng thái từ parent/caller có thể được truyền sang child. Tùy nền tảng và API, những thứ có thể được kế thừa hoặc cấu hình gồm:

- Environment variables.
- Working directory.
- User/group credentials hoặc access token.
- File descriptors hoặc OS handles được đánh dấu cho phép kế thừa.
- Standard input/output/error.
- Resource limits và một số thuộc tính process.
- Signal mask/disposition trong mô hình POSIX.
- Namespace, cgroup hoặc sandbox context theo cơ chế tạo process.

Không phải mọi thuộc tính đều được kế thừa theo cùng cách. Có thuộc tính được copy, có thuộc tính được chia sẻ qua một object kernel, có thuộc tính được caller truyền rõ ràng, và có thuộc tính được hệ thống tạo mới theo mặc định.

## 13. Environment variables

Environment là tập biến dạng tên/giá trị mà process nhận lúc khởi động và có thể dùng để cấu hình hành vi:

- Đường dẫn tìm executable hoặc thư viện.
- Locale và encoding.
- Chế độ logging.
- Endpoint hoặc tên service.
- Feature flag và runtime option.
- Proxy, credential hoặc secret nếu ứng dụng được cấu hình như vậy.

Child process thường nhận một environment block được parent truyền hoặc kế thừa theo API. Parent có thể lọc, sửa hoặc thay thế environment trước khi tạo child.

### 13.1. Environment là dữ liệu cấu hình, không phải kho secret an toàn

Environment variables có thể bị lộ qua process inspection, crash dump, diagnostics, child process hoặc công cụ quản trị tùy quyền truy cập của hệ thống. Không nên đặt secret dài hạn vào environment nếu có cơ chế secret store, file permission chặt hoặc credential provider phù hợp hơn.

Nếu bắt buộc truyền secret qua environment, hãy giới hạn người có quyền xem process, tránh dump/log environment, không truyền sang child không cần và giảm lifetime của secret.

### 13.2. Làm sạch environment khi chạy child

Không nên mặc định child cần toàn bộ environment của parent. Một child xử lý dữ liệu không tin cậy có thể không cần các biến như `LD_PRELOAD`, `DYLD_*`, `PYTHONPATH`, `NODE_OPTIONS`, proxy credential hoặc token truy cập nội bộ.

Tùy nền tảng, một số biến có thể ảnh hưởng dynamic loader, interpreter hoặc thư viện được nạp. Tạo environment allowlist cho child nhạy cảm giúp giảm injection và cấu hình ngoài ý muốn.

## 14. Working directory

Working directory là thư mục hiện tại mà các đường dẫn tương đối thường được phân giải từ đó. Child có thể bắt đầu ở working directory của parent hoặc thư mục được caller chỉ định, tùy API.

Nếu chương trình dùng relative path để mở cấu hình, log hoặc dữ liệu, thay đổi working directory có thể làm nó đọc/ghi nhầm nơi. Một service manager có thể thiết lập working directory khác với thư mục chứa executable.

Không nên dùng working directory làm cơ chế bảo mật duy nhất. Đường dẫn cần được xác thực, quyền truy cập phải dựa trên ACL/permissions và các thao tác nhạy cảm nên dùng path/handle được xác định rõ.

## 15. File descriptor trên POSIX

Trong POSIX, file descriptor là số nguyên đại diện cho một open file description hoặc tài nguyên I/O khác trong process. Khi `fork` tạo child, child nhận bản sao các descriptor đang mở; các descriptor tương ứng thường tham chiếu cùng open file description ở kernel.

Điều đó có nghĩa:

- Parent và child có thể cùng giữ tham chiếu tới một tệp, pipe hoặc socket.
- Một số trạng thái như file offset có thể được chia sẻ qua open file description.
- Đóng descriptor trong một process không nhất thiết đóng tài nguyên khi process khác vẫn giữ descriptor tham chiếu.
- Nếu child giữ nhầm đầu pipe, parent có thể không nhận EOF khi mong đợi.

### 15.1. Close-on-exec

Descriptor có cờ close-on-exec sẽ tự đóng khi process thực hiện `exec`. Trên POSIX, `FD_CLOEXEC` giúp ngăn descriptor không cần thiết rò rỉ sang chương trình mới.

Nếu tạo descriptor rồi mới đặt cờ trong một chương trình đa luồng, một thread khác có thể `fork/exec` trong khoảng giữa hai thao tác. Các API tạo descriptor với close-on-exec ngay từ đầu giúp tránh race này khi nền tảng hỗ trợ.

### 15.2. Chỉ truyền descriptor cần thiết

Một child không cần quyền đọc database socket thì không nên nhận descriptor đó. Sau `fork`, child nên đóng các descriptor không dùng; khi `exec`, các descriptor không được chủ động giữ nên có close-on-exec.

Descriptor đã mở có thể đại diện cho authority đã được cấp. Child có thể dùng descriptor để thao tác mà không cần mở lại đường dẫn và trải qua đúng cùng một access check như parent.

## 16. Handle inheritance trên Windows

Windows dùng handle để tham chiếu kernel object như file, process, event, pipe hoặc token. Handle có thể được đánh dấu inheritable; API tạo process có thể cho phép hoặc giới hạn handle được truyền sang child.

Với `CreateProcess`, việc kế thừa handle phụ thuộc cờ và cấu hình truyền vào. Các API mở rộng như `STARTUPINFOEX` cùng handle list cho phép chỉ định rõ những handle được phép kế thừa, giảm nguy cơ child nhận quá nhiều quyền.

Standard input/output/error cũng có thể được cấu hình thành handle cụ thể. Nếu redirect stdout/stderr qua pipe, parent phải đóng đầu không dùng và drain dữ liệu đúng cách để tránh child bị block khi pipe đầy.

Không nên bật kế thừa mọi handle chỉ vì một child cần một pipe. Hãy truyền đúng tập handle tối thiểu.

## 17. Handle/descriptor là capability thực tế

Một handle hoặc descriptor đang mở có thể cho phép truy cập tài nguyên ngay cả khi process không có quyền mở lại tài nguyên đó bằng tên. Nó giống một capability: ai giữ handle có thể thực hiện các thao tác được handle cho phép.

Ví dụ:

- Parent mở file chỉ đọc rồi truyền descriptor cho child.
- Broker mở socket đặc quyền rồi truyền handle cho worker ít quyền.
- Service mở log file rồi cho helper process ghi qua pipe.

Mô hình này hữu ích cho privilege separation, nhưng cũng nguy hiểm nếu truyền quá rộng. Khi truyền handle, cần xác định quyền read/write, khả năng duplicate, lifetime và bên chịu trách nhiệm đóng.

## 18. Standard streams và pipe lifecycle

Ba standard streams thường gặp:

- stdin: đầu vào chuẩn.
- stdout: đầu ra chuẩn.
- stderr: đầu ra lỗi.

Shell hoặc process launcher có thể redirect chúng tới terminal, file hoặc pipe. Child thường nhận các stream đã được cấu hình.

Nếu parent đọc stdout nhưng không đọc stderr, child ghi nhiều vào stderr có thể block khi pipe đầy. Nếu parent quên đóng đầu ghi của pipe, reader có thể không bao giờ thấy EOF. Nếu child kế thừa pipe không cần thiết, vòng đời pipe có thể kéo dài hơn dự kiến.

Thiết kế process pipeline cần đóng các đầu descriptor/handle không sử dụng ở cả parent và child.

## 19. Resource limits

Process có thể kế thừa hoặc chịu giới hạn tài nguyên từ parent, service manager, container hoặc hệ điều hành:

- Số file descriptor/handle.
- Dung lượng bộ nhớ hoặc address space.
- Số process/thread.
- CPU time hoặc CPU quota.
- Kích thước file.
- Giới hạn core dump.
- I/O bandwidth hoặc priority theo policy.

Trên POSIX, `rlimit` có thể cung cấp soft limit và hard limit cho một số tài nguyên; child thường kế thừa các giới hạn theo quy tắc hệ thống. Trong Linux container, cgroup có thể áp dụng quota/limit bổ sung mà không thể suy ra chỉ từ `ulimit`.

Windows có các cơ chế khác như Job Objects và process/thread quotas theo cấu hình. Không nên giả định cùng một API hoặc cùng cách kế thừa trên mọi nền tảng.

## 20. Umask và quyền tạo file

Trên POSIX, `umask` là mặt nạ loại bỏ một số permission bit khi process tạo file hoặc directory. Child thường kế thừa umask qua `fork`, và trạng thái này tiếp tục trong cùng process qua `exec`.

Ví dụ, nếu chương trình tạo file với mode dự kiến `0666` nhưng umask loại bỏ quyền ghi của group và others, mode thực tế sẽ bị giảm tương ứng.

Không nên đặt umask quá rộng cho service tạo file chứa dữ liệu nhạy cảm. Cũng cần lưu ý umask là trạng thái process, nên thay đổi nó trong một chương trình đa luồng có thể ảnh hưởng thao tác tạo file của thread khác.

## 21. Signal state và process attributes trên POSIX

Trong mô hình POSIX, child tạo bằng `fork` kế thừa signal mask và disposition theo quy tắc của hệ thống. Khi `exec`, signal mask được giữ; các signal handler đã cài thường được đặt lại về default, trong khi disposition ignore có quy tắc duy trì riêng theo chuẩn.

Một số thuộc tính khác như process group/session, current directory, root directory, umask và resource limits cũng có quy tắc kế thừa hoặc duy trì riêng.

Nếu child được tạo để chạy một chương trình khác, parent cần chuẩn bị signal state và descriptor trước `exec`. Một signal bị block ngoài ý muốn có thể khiến chương trình con không nhận được tín hiệu điều khiển như mong đợi.

## 22. Fork và exec trên POSIX

Hai thao tác có vai trò khác nhau:

- `fork` tạo process con dựa trên process hiện tại; child nhận trạng thái process theo quy tắc hệ thống, gồm memory view ban đầu, credentials và descriptor.
- `exec` thay thế image đang chạy bằng chương trình mới trong cùng process; nhiều thuộc tính process như credentials, working directory và descriptor không close-on-exec được duy trì theo quy tắc nền tảng.

~~~mermaid
flowchart TD
    A["Parent process"]
    B["fork()"]
    C["Child process: inherited state"]
    D["Prepare descriptors / signals"]
    E["exec()"]
    F["New program image"]
    A --> B --> C --> D --> E --> F
~~~

`exec` không tạo một process ID mới theo nghĩa thông thường; nó thay thế image của process hiện tại. Điều này quan trọng khi phân tích identity, resource inheritance và log process lifecycle.

### 22.1. Fork trong chương trình đa luồng

Sau `fork` từ process đa luồng, child chỉ có thread gọi `fork` tồn tại trong child. Lock có thể đang ở trạng thái bị giữ bởi thread khác không còn tồn tại. Vì vậy, child thường chỉ nên gọi các thao tác an toàn được quy định trước khi `exec` hoặc dùng mô hình spawn phù hợp của nền tảng.

Không nên tiếp tục chạy tùy ý runtime phức tạp trong child sau `fork` nếu chưa xử lý các ràng buộc async-signal-safe và trạng thái lock.

## 23. Tạo process trên Windows

Windows thường tạo process mới qua các API như `CreateProcess`, `CreateProcessAsUser` hoặc `CreateProcessWithTokenW`, tùy identity và security context cần dùng.

Caller có thể xác định:

- Executable và command line.
- Environment block.
- Working directory.
- Standard handles.
- Danh sách handle kế thừa.
- Token hoặc user context theo API và quyền caller.

Khác với mô hình `fork` rồi `exec` truyền thống, `CreateProcess` tạo process mới với process image riêng ngay từ đầu. Child không tự động nhận mọi handle của parent; kế thừa phải được cấu hình rõ theo API.

## 24. Service manager và service identity

Service thường được khởi chạy bởi một supervisor/service manager. Thành phần quản lý có thể thiết lập:

- User/group hoặc service account.
- Environment variables.
- Working directory.
- Standard streams/log destination.
- Resource limits và CPU/memory controls.
- Namespace, sandbox hoặc security policy.
- Restart policy và dependency order.

Ví dụ, một service có thể chạy dưới tài khoản riêng chỉ được đọc thư mục cấu hình và ghi thư mục dữ liệu. Worker xử lý file không tin cậy có thể được tách thành process khác với quyền hạn chế hơn.

Không nên dựa vào cấu hình trong shell profile của người quản trị để suy ra environment của service. Service manager có thể tạo environment riêng và không đọc các file cấu hình shell thông thường.

## 25. Container và namespace

Container thường dùng các cơ chế kernel để cô lập một số góc nhìn và tài nguyên:

- User namespace ánh xạ UID/GID trong container sang ID trên host.
- Mount namespace cung cấp filesystem view riêng.
- PID namespace cung cấp process ID view riêng.
- Network namespace tách network stack/interface.
- Cgroup giới hạn và thống kê tài nguyên.
- Capability và seccomp giới hạn một số thao tác kernel.

UID 0 bên trong container không nhất thiết tương đương root không giới hạn trên host nếu user namespace và policy được cấu hình đúng. Tuy nhiên, container không tự động là ranh giới bảo mật tuyệt đối; quyền capability, mount, device, kernel attack surface và cấu hình runtime vẫn quan trọng.

## 26. Environment và tài nguyên được kế thừa có thể làm tăng quyền

Một child chạy dưới user ít quyền hơn parent vẫn có thể nhận tài nguyên mà parent đã mở với quyền cao hơn. Ví dụ, parent mở một file nhạy cảm rồi truyền descriptor cho child. Child không cần quyền mở file theo pathname nhưng vẫn có thể đọc qua descriptor.

Tương tự:

- Handle token có thể cho phép thao tác theo security context cụ thể.
- Socket đã bind có thể được dùng tiếp bởi worker.
- Directory handle có thể cho phép thao tác tương đối trong directory.
- Secret trong environment có thể được đọc bởi child.
- Dynamic loader variable có thể làm child nạp mã không mong muốn.

Vì vậy, privilege drop phải đi cùng việc rà soát handle, descriptor, environment, working directory và các resource đã được mở. Giảm UID đơn thuần không thu hồi mọi authority đã trao.

## 27. Child process security checklist

Trước khi tạo child, caller nên quyết định rõ:

1. Child cần chạy dưới identity nào?
2. Có cần group hoặc privilege bổ sung không?
3. Environment nào được allowlist?
4. Working directory nào được đặt?
5. Standard streams được nối tới đâu?
6. Handle/descriptor nào cần kế thừa?
7. Handle nào phải close-on-exec hoặc non-inheritable?
8. Resource limits nào áp dụng?
9. Signal state và process group/session cần ra sao?
10. Child có cần sandbox, namespace hoặc job/container policy không?
11. Secret nào child thực sự cần?
12. Parent sẽ giám sát, timeout và thu hồi child như thế nào?

Không nên truyền toàn bộ trạng thái parent theo mặc định nếu child chỉ cần một phần nhỏ.

## 28. Ví dụ: parent tạo worker ít quyền

Giả sử một service nhận upload và dùng worker riêng để giải mã/kiểm tra file. Service chính có quyền nhận kết nối và ghi metadata; worker chỉ cần đọc một file tạm và trả kết quả.

Một thiết kế có thể:

1. Service xác thực request và tạo file tạm với permission hạn chế.
2. Mở file ở chế độ chỉ đọc và tạo pipe để nhận kết quả.
3. Tạo worker dưới service identity ít quyền hơn hoặc trong sandbox.
4. Chỉ truyền file handle/descriptor đã mở và pipe cần thiết.
5. Cung cấp environment tối thiểu, không truyền database credential.
6. Worker xử lý file và trả kết quả qua pipe.
7. Parent kiểm tra kết quả, đóng handle và xóa file tạm theo policy.

Worker không cần quyền đọc thư mục cấu hình, mở socket tùy ý hoặc truy cập database. Việc truyền một handle cụ thể giới hạn authority tốt hơn cấp quyền rộng trên toàn thư mục.

## 29. Rủi ro environment injection và loader configuration

Một số environment variable có thể thay đổi cách process nạp thư viện, chạy interpreter hoặc chọn executable. Nếu child chạy với quyền cao mà kế thừa environment do user không tin cậy kiểm soát, attacker có thể tìm cách ảnh hưởng code được nạp hoặc lệnh được chạy.

Các biện pháp:

- Dùng executable path tuyệt đối khi phù hợp.
- Tạo environment allowlist.
- Loại bỏ biến loader/interpreter không cần thiết.
- Không ghép command line từ input không tin cậy.
- Dùng API tạo process với argument list thay vì shell string nếu có.
- Kiểm tra quyền trên executable và thư mục chứa nó.
- Áp dụng secure execution mode theo nền tảng.

Đây là vấn đề cấu hình và authority của process; chỉ escape chuỗi lệnh không giải quyết được rủi ro environment hoặc executable search path.

## 30. Quyền truy cập thay đổi theo thời gian

Identity và quyền có thể thay đổi trong vòng đời process:

- Privilege được bật/tắt hoặc thu hồi.
- Thread impersonate rồi revert.
- Credentials được giảm sau bootstrap.
- Handle được duplicate, truyền hoặc đóng.
- Token được thay thế hoặc bị giới hạn.
- Process được chuyển vào namespace/job/container policy.

Vì vậy, một lần kiểm tra quyền lúc startup không bảo đảm thao tác sau đó vẫn được phép. Access check có thể xảy ra tại thời điểm mở resource hoặc tại mỗi thao tác tùy loại object/API.

Không nên cache kết luận authorization quá lâu nếu policy hoặc identity có thể thay đổi. Với handle đã mở, quyền trên handle có thể tiếp tục có hiệu lực theo access mask được cấp dù ACL của tên tài nguyên thay đổi; semantics cụ thể tùy OS và object.

## 31. Chẩn đoán execution identity và inherited resources

Khi service hoặc child không truy cập được tài nguyên, hãy kiểm tra:

| Nhóm | Câu hỏi |
| --- | --- |
| Identity | Process đang chạy dưới user/service account nào? |
| Credentials | Real/effective UID/GID, supplementary groups hoặc access token có gì? |
| Privilege | Capability/privilege nào đang enabled? |
| ACL | Tài nguyên cho principal hoặc group nào truy cập? |
| Environment | Child nhận biến nào, có biến nhạy cảm hoặc biến loader không? |
| Working directory | Relative path được phân giải từ đâu? |
| Descriptor/handle | Child đang giữ những descriptor/handle nào? |
| Inheritance flags | Có descriptor/handle ngoài ý muốn được kế thừa không? |
| Limits | RLIMIT, cgroup, Job Object hoặc quota nào đang áp dụng? |
| Namespace | UID/GID, filesystem hoặc network view có bị ánh xạ không? |
| Signal/process state | Mask, process group/session và signal disposition có đúng không? |
| Service manager | Environment và identity thực tế có khớp cấu hình mong muốn không? |

### 31.1. Công cụ quan sát ví dụ

Trên Linux/POSIX, có thể dùng các công cụ/API như:

~~~sh
id
umask
ulimit -a
cat /proc/self/status
ls -l /proc/self/fd
~~~

Các lệnh này cho góc nhìn khác nhau; `/proc` là giao diện Linux, không phải POSIX portable. API như `getuid`, `geteuid`, `getgid`, `getegid` và `getgroups` có thể dùng trong chương trình theo nền tảng.

Trên Windows, `whoami /all` có thể hiển thị user, group và privilege của security context hiện tại. Chương trình có thể dùng các API token như `OpenProcessToken`, `GetTokenInformation` và API kiểm tra handle/process phù hợp để điều tra sâu hơn.

Không nên chỉ kiểm tra tài khoản cấu hình trong service manager; hãy kiểm tra process đang chạy thực tế sau khi khởi động.

## 32. Những nhầm lẫn thường gặp

**“Application user chính là process identity.”** Không. Nhiều application user có thể dùng chung một service process identity.

**“Chạy dưới user thường là không có quyền đặc biệt.”** Không. Process vẫn có thể giữ capability, privilege hoặc handle đã mở với quyền cao.

**“Giảm UID là thu hồi toàn bộ quyền.”** Không. Cần xét saved IDs, supplementary groups, capabilities, token và tài nguyên đã mở.

**“Child chỉ kế thừa environment.”** Không. Nó có thể nhận working directory, descriptor/handle, credentials, limits và trạng thái khác theo nền tảng.

**“File descriptor chỉ là một số nguyên.”** Không. Nó tham chiếu tới tài nguyên kernel và có thể mang authority cùng trạng thái dùng chung.

**“Close descriptor trong parent là child cũng mất.”** Không nhất thiết. Child có bản descriptor riêng tham chiếu tài nguyên; tài nguyên chỉ đóng khi không còn tham chiếu phù hợp.

**“exec tạo process mới với identity mặc định.”** Không. exec thay thế process image và nhiều thuộc tính process được giữ theo quy tắc hệ thống.

**“Windows tự kế thừa mọi handle.”** Không. Handle inheritance phụ thuộc cờ và cấu hình tạo process.

**“Container root luôn là host root.”** Không. User namespace và policy có thể ánh xạ/giới hạn identity; nhưng container vẫn cần cấu hình an toàn.

**“Service nhận environment giống terminal của admin.”** Không. Service manager có thể cung cấp environment riêng.

**“Đã unregister hoặc đóng resource ở parent thì child không thể dùng nữa.”** Không nếu child đã nhận descriptor/handle tham chiếu độc lập hoặc object kernel còn được giữ.

## 33. Tình huống tự kiểm tra

**Tình huống A — Application user.** Web server chạy dưới service account `websvc` phục vụ người dùng Alice và Bob. Process OS chạy dưới identity nào? **`websvc`**, trừ khi server chủ động impersonate hoặc chuyển security context.

**Tình huống B — Effective identity.** Một chương trình có real UID khác effective UID. Chỉ nhìn real UID có đủ kết luận quyền filesystem không? **Không.** Cần kiểm tra effective credentials, groups và policy liên quan.

**Tình huống C — Privilege drop.** Parent giảm UID nhưng vẫn giữ descriptor tới file bí mật đã mở trước đó. Child nhận descriptor đó có thể đọc file không? **Có thể**, nếu descriptor được truyền và access mode cho phép; giảm UID không tự thu hồi authority của descriptor.

**Tình huống D — Environment.** Child không cần database secret nhưng parent truyền nguyên environment. Rủi ro gì? **Secret có thể bị lộ cho child hoặc tiến trình con tiếp theo; cần allowlist environment.**

**Tình huống E — Close-on-exec.** Một descriptor chỉ dùng nội bộ parent bị để mở qua exec. Hậu quả gì? **Chương trình mới có thể giữ tài nguyên ngoài ý muốn, làm rò rỉ authority hoặc khiến pipe/socket không đóng như dự kiến.**

**Tình huống F — Pipe EOF.** Parent đã đóng đầu ghi nhưng child vẫn giữ một bản đầu ghi không cần thiết. Reader có nhận EOF không? **Không cho tới khi mọi đầu ghi tham chiếu được đóng.**

**Tình huống G — Windows handle.** Parent chỉ muốn truyền một pipe handle nhưng bật kế thừa mọi handle. Rủi ro gì? **Child có thể nhận thêm file, token hoặc resource handle không cần thiết; nên dùng handle list rõ ràng.**

**Tình huống H — Group access.** Tài khoản service vừa được thêm vào group nhưng process đang chạy vẫn bị từ chối. Cần kiểm tra gì? **Supplementary groups thực tế trong credentials của process; process có thể cần được khởi động lại để nhận group list mới.**

**Tình huống I — Service environment.** Lệnh chạy trong terminal tìm thấy thư viện nhưng service không tìm thấy. Có thể do đâu? **Environment và library search path của service khác shell; cần kiểm tra environment thực tế và cấu hình service manager.**

**Tình huống J — Container.** Process có UID 0 bên trong user namespace. Có thể kết luận nó có toàn bộ quyền root trên host không? **Không.** Cần xét UID mapping, capabilities, namespace và policy của host.

**Tình huống K — Fork/exec.** Child sau fork cần chạy chương trình khác. Tại sao phải đóng descriptor không cần trước hoặc đánh dấu close-on-exec? **Để chương trình mới không nhận resource/authority ngoài ý muốn và tránh giữ pipe/socket quá lâu.**

**Tình huống L — Impersonation.** Thread pool worker impersonate client rồi không revert trước khi trả worker về pool. Rủi ro gì? **Request tiếp theo có thể chạy nhầm dưới security context của client trước.**

## 34. Ghi nhớ

Process chạy dưới một execution identity do hệ điều hành thiết lập; quyền thực tế còn phụ thuộc group, privilege/capability, token, ACL, sandbox và những handle/descriptor đã được cấp. Application user không đồng nghĩa process identity. Least privilege cần giới hạn cả credentials lẫn authority được truyền qua tài nguyên đã mở.

Child process có thể nhận environment, working directory, credentials, standard streams, descriptor/handle, resource limits và trạng thái khác theo cơ chế tạo process. fork/exec trên POSIX và process creation trên Windows có semantics riêng; không giả định mọi tài nguyên đều tự động kế thừa hoặc tự động đóng. Hãy truyền đúng environment và handle cần thiết, đóng phần còn lại, kiểm tra identity thực tế sau startup và chờ worker/callback kết thúc trước khi thu hồi tài nguyên. Cấu hình môi trường an toàn là sự kết hợp giữa danh tính, quyền, tài nguyên và vòng đời của chúng.
