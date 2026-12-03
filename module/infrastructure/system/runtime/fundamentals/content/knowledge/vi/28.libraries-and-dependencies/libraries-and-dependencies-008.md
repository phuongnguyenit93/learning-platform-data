# Khởi tạo và kết thúc thư viện theo thứ tự phụ thuộc

## 1. Vì sao thứ tự khởi tạo và kết thúc quan trọng?

Một chương trình thường sử dụng nhiều thư viện cùng lúc: thư viện logging, cấu hình, bộ nhớ đệm, kết nối mạng, cơ sở dữ liệu, plugin hoặc thành phần nền tảng. Các thư viện này không độc lập hoàn toàn. Thư viện A có thể cần logger B để ghi lỗi; B lại cần cấu hình C; C có thể cần filesystem hoặc allocator D.

Nếu khởi tạo A trước khi B sẵn sàng, A có thể gọi vào một dịch vụ chưa tồn tại. Nếu kết thúc B trong khi A vẫn đang dùng B, chương trình có thể crash, deadlock hoặc truy cập tài nguyên đã được giải phóng. Do đó, vòng đời thư viện phải tuân theo quan hệ phụ thuộc:

- **Khởi tạo:** thành phần cung cấp dịch vụ được khởi tạo trước thành phần sử dụng nó.
- **Kết thúc:** thành phần sử dụng dịch vụ được dừng trước thành phần cung cấp dịch vụ.

Quy tắc này có vẻ đơn giản nhưng cần xử lý thêm dependency gián tiếp, khởi tạo thất bại giữa chừng, nhiều caller cùng yêu cầu init, shutdown đồng thời, callback bất đồng bộ và plugin được nạp/gỡ động.

Bài thuộc chương **Thư viện và phụ thuộc** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho thư viện tĩnh, thư viện động, plugin, dịch vụ nội bộ, runtime, process và hệ thống nhúng; cơ chế loader hoặc API cụ thể phụ thuộc nền tảng.

Sau bài này, người học có thể:

- Mô hình hóa quan hệ phụ thuộc giữa các thư viện thành đồ thị.
- Xác định thứ tự khởi tạo hợp lệ bằng topological ordering.
- Kết thúc thành phần theo thứ tự ngược với khởi tạo.
- Xử lý dependency gián tiếp, dependency tùy chọn và dependency vòng.
- Thiết kế init/shutdown có trạng thái và xử lý lỗi một phần.
- Quản lý nhiều yêu cầu init bằng reference count hoặc ownership scope.
- Tránh race, deadlock và reentrancy trong quá trình init/shutdown.
- Quản lý vòng đời plugin và thư viện được nạp động.
- Chờ callback, worker và tài nguyên bất đồng bộ kết thúc trước khi unload.

## 2. Quan hệ phụ thuộc giữa các thư viện

Giả sử thư viện A cần gọi API của B. Ta nói **A phụ thuộc B** (A depends on B). B là dependency của A; A là dependent/consumer của B.

Ví dụ:

- HTTP client phụ thuộc TLS provider để tạo kết nối bảo mật.
- Database adapter phụ thuộc connection pool.
- Connection pool phụ thuộc network runtime.
- Các thành phần trên có thể phụ thuộc logging và configuration.

Khi biểu diễn đồ thị, cần thống nhất hướng cạnh. Trong bài này, cạnh A → B có nghĩa **A phụ thuộc B**. Vì vậy, B phải sẵn sàng trước A.

~~~mermaid
flowchart TD
    A["HTTP client"]
    B["TLS provider"]
    C["Network runtime"]
    D["Logging"]
    E["Configuration"]
    A --> B
    B --> C
    A --> D
    B --> D
    C --> E
    D --> E
~~~

Đồ thị giúp nhìn thấy cả dependency trực tiếp lẫn gián tiếp. HTTP client không gọi trực tiếp configuration trong ví dụ, nhưng nó vẫn phụ thuộc gián tiếp vào configuration thông qua network runtime và các thành phần khác.

## 3. Dependency graph thường là DAG

Một **directed acyclic graph (DAG)** là đồ thị có hướng không chứa chu trình. Khi dependency graph là DAG, có thể sắp xếp các node thành một thứ tự tuyến tính sao cho mọi dependency được xử lý trước dependent.

Với quy ước cạnh A → B nghĩa là A cần B, thứ tự khởi tạo sẽ đi từ node không còn dependency chưa khởi tạo ở phía cuối cạnh về phía consumer. Nói cách khác, B được init trước A.

Ví dụ:

~~~text
Application -> HTTP client
HTTP client -> TLS provider
TLS provider -> Network runtime
Network runtime -> Configuration
~~~

Một thứ tự khởi tạo hợp lệ:

~~~text
Configuration
Network runtime
TLS provider
HTTP client
Application
~~~

Nếu có nhiều node không phụ thuộc lẫn nhau, chúng có thể được khởi tạo theo bất kỳ thứ tự nào được phép, hoặc chạy song song nếu init của chúng thread-safe và không có dependency ẩn.

## 4. Topological ordering

**Topological ordering** là một thứ tự tuyến tính của các node trong DAG, bảo đảm mỗi dependency xuất hiện trước dependent. Có thể tính bằng thuật toán Kahn hoặc DFS.

Với quy ước A → B là A phụ thuộc B, thuật toán có thể xây dựng danh sách số dependency còn chưa sẵn sàng của mỗi node:

1. Tìm các node không còn dependency chưa khởi tạo.
2. Khởi tạo các node đó.
3. Đánh dấu chúng sẵn sàng và cập nhật các dependent.
4. Lặp lại cho tới khi tất cả node được xử lý.
5. Nếu còn node chưa xử lý, đồ thị có chu trình hoặc dependency chưa được giải quyết.

~~~mermaid
flowchart TD
    A["Đọc dependency graph"]
    B["Tìm thư viện không còn dependency chưa init"]
    C{"Có node sẵn sàng?"}
    D["Khởi tạo node"]
    E["Đánh dấu ready, cập nhật dependent"]
    F{"Đã xử lý hết?"}
    G["Hoàn tất thứ tự init"]
    H["Phát hiện cycle hoặc dependency lỗi"]
    A --> B --> C
    C -->|"Có"| D --> E --> F
    F -->|"Chưa"| B
    F -->|"Rồi"| G
    C -->|"Không"| H
~~~

Nếu cạnh được biểu diễn theo hướng dependency → dependent thì thuật toán có thể đọc trực tiếp danh sách node đầu vào. Điều quan trọng không phải cách vẽ cạnh mà là quy tắc thứ tự được áp dụng nhất quán.

## 5. Khởi tạo theo thứ tự dependency trước

Khi khởi tạo một thư viện, mọi dependency bắt buộc của nó phải đạt trạng thái sẵn sàng theo hợp đồng. Một trình điều phối vòng đời có thể thực hiện:

~~~text
initialize(module):
    for dependency in module.dependencies:
        initialize(dependency)

    if module.state == Ready:
        return success

    result = module.init()
    if result == success:
        module.state = Ready
        return success

    return failure
~~~

Đây là mã giả minh họa. Triển khai thực tế cần xử lý concurrent callers, cycle detection, lỗi một phần, reference count và trường hợp một dependency đã được init bởi một owner khác.

### 5.1. Dependency trực tiếp và gián tiếp

Nếu A phụ thuộc B và B phụ thuộc C, A cần C sẵn sàng dù A không gọi trực tiếp API của C. Đây là dependency bắc cầu (transitive dependency).

Nếu chỉ khai báo dependency trực tiếp mà không theo dõi dependency bắc cầu, hệ thống có thể vô tình shutdown C khi A vẫn còn sử dụng B, trong khi B vẫn cần C.

Một dependency manager có thể quản lý closure của dependency graph thay vì để từng thư viện tự đoán trạng thái của các thư viện bên dưới.

## 6. Kết thúc theo thứ tự ngược

Nếu A phụ thuộc B, A phải ngừng sử dụng B trước khi B bị kết thúc. Vì vậy, thứ tự shutdown thường là nghịch đảo của thứ tự initialization.

Ví dụ:

| Thứ tự | Khởi tạo | Kết thúc |
| ---: | --- | --- |
| 1 | Configuration | Application |
| 2 | Network runtime | HTTP client |
| 3 | TLS provider | TLS provider |
| 4 | HTTP client | Network runtime |
| 5 | Application | Configuration |

Đây là hai cột tương ứng theo thứ tự thực thi: khởi tạo từ trên xuống; kết thúc theo thứ tự ngược từ dưới lên.

~~~mermaid
flowchart TD
    A["Application"]
    B["HTTP client"]
    C["TLS provider"]
    D["Network runtime"]
    E["Configuration"]
    A --> B --> C --> D --> E
    style A fill:#dbeafe,stroke:#2563eb,color:#111827
    style E fill:#dcfce7,stroke:#16a34a,color:#111827
~~~

Sơ đồ trên biểu diễn chuỗi dependency A cần B, B cần C, C cần D, D cần E. Khi init, đi từ E lên A; khi shutdown, đi từ A xuống E.

### 6.1. Không kết thúc dependency khi consumer còn sống

Nếu HTTP client vẫn có thể tạo request hoặc TLS provider vẫn còn callback đang chạy, network runtime chưa thể được giải phóng an toàn. Shutdown của consumer cần ngừng nhận công việc mới, hoàn tất/hủy công việc đang chạy và xác nhận không còn truy cập dependency.

Chỉ sau đó mới được shutdown dependency.

## 7. Thứ tự ngược không nhất thiết là đảo ngược danh sách bất kỳ

Reverse order chỉ đúng nếu danh sách ban đầu là một topological ordering hợp lệ và mọi quan hệ lifetime đã được mô hình hóa. Nếu một dependency ẩn không được khai báo, đảo danh sách cũng không thể bảo vệ nó.

Ví dụ, A gọi callback của B nhưng metadata dependency không ghi nhận quan hệ này. Hệ thống có thể shutdown B trước A dù A vẫn giữ callback context hoặc handle của B.

Do đó, dependency graph phải bao gồm cả:

- API được gọi trực tiếp.
- Callback và event subscription.
- Worker hoặc task được dependency tạo ra.
- Allocator, logging, scheduler hoặc event loop được sử dụng trong cleanup.
- Tài nguyên mà module giữ tham chiếu sau khi init trả về.

## 8. Trạng thái vòng đời của một thư viện

Không nên biểu diễn toàn bộ vòng đời bằng một boolean initialized. Một mô hình rõ hơn:

- **Uninitialized:** chưa bắt đầu init.
- **Initializing:** đang thực hiện init.
- **Ready:** init thành công và có thể phục vụ request.
- **Failed:** init thất bại.
- **Stopping:** đang từ chối request mới và cleanup.
- **Stopped:** đã kết thúc và không còn hoạt động.

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: init
    Initializing --> Ready: success
    Initializing --> Failed: failure
    Ready --> Stopping: shutdown
    Failed --> Stopping: cleanup partial state
    Stopping --> Stopped: cleanup complete
    Stopped --> [*]
~~~

Một số module cho phép retry init sau Failed hoặc reinitialize sau Stopped; module khác chỉ cho phép một lần init trong toàn bộ process lifetime. Quy tắc đó phải được công bố rõ.

## 9. Init phải xử lý thất bại một phần

Một hàm init có thể thực hiện nhiều bước:

1. Cấp phát context.
2. Đọc cấu hình.
3. Tạo worker thread.
4. Mở socket hoặc file.
5. Đăng ký callback.
6. Công bố service sẵn sàng.

Nếu bước 5 thất bại, các bước 1–4 đã tạo tài nguyên. Không được chỉ trả lỗi rồi bỏ mặc chúng.

~~~text
init_module():
    allocate context
    load configuration
    create worker
    open resource
    register callback

    nếu một bước thất bại:
        unregister callback nếu đã đăng ký
        close resource nếu đã mở
        stop/join worker nếu đã tạo
        free configuration/context
        trả lỗi

    state = Ready
    trả success
~~~

Cleanup phần đã khởi tạo thường đi theo thứ tự ngược của các bước init, vì bước sau có thể phụ thuộc vào tài nguyên của bước trước.

### 9.1. Chỉ công bố Ready sau khi mọi điều kiện đã thỏa

Không nên đặt state Ready quá sớm rồi mới tiếp tục mở socket hoặc đăng ký callback. Thread khác có thể nhìn thấy Ready và gọi API khi module chưa hoàn tất.

Hãy thực hiện init trong trạng thái riêng, sau đó publish Ready bằng cơ chế đồng bộ phù hợp. Các caller chờ init cần thấy đầy đủ trạng thái và dữ liệu đã được thiết lập.

## 10. Init thất bại: rollback hay giữ trạng thái lỗi?

Có hai chính sách phổ biến:

- **Rollback:** cleanup mọi tài nguyên đã tạo và trở về Uninitialized/Failed có thể retry.
- **Sticky failure:** giữ trạng thái Failed và lỗi nguyên nhân; những lần init sau trả lại lỗi đó hoặc yêu cầu restart process.

Rollback phù hợp khi mọi bước có thể đảo ngược an toàn. Sticky failure phù hợp khi init có side effect không thể rollback hoặc module không bảo đảm reinitialize sau lỗi.

Nếu một dependency đã được khởi tạo bởi owner khác, module hiện tại không được tự shutdown dependency đó chỉ vì init của nó thất bại. Chỉ release phần reference/ownership mà chính nó đã nhận.

## 11. Shutdown phải có nhiều pha

Shutdown không nên chỉ là gọi một hàm destructor duy nhất trong khi hệ thống vẫn nhận request. Một trình tự thường gặp:

1. **Quiesce:** chuyển module sang trạng thái không nhận công việc mới.
2. **Drain:** chờ công việc đang chạy hoàn tất trong giới hạn cho phép.
3. **Cancel:** yêu cầu hủy task/timer/I/O còn lại theo chính sách.
4. **Unregister:** tháo callback, event subscription và nguồn notification.
5. **Release:** đóng handle, giải phóng buffer, worker và context.
6. **Publish stopped:** công bố trạng thái Stopped.

~~~mermaid
flowchart TD
    A["Ready"]
    B["Quiesce: ngừng nhận việc mới"]
    C["Drain / wait in-flight work"]
    D["Cancel phần việc còn lại"]
    E["Unregister callback và event"]
    F["Release resource"]
    G["Stopped"]
    A --> B --> C --> D --> E --> F --> G
~~~

Không phải module nào cũng cần đủ mọi pha. Nhưng nếu module có request đang chạy, callback, timer hoặc worker, cần có quy tắc rõ để không giải phóng tài nguyên khi chúng còn được sử dụng.

## 12. Shutdown theo thứ tự dependency

Giả sử ứng dụng có dependency graph:

~~~text
Application -> HTTP client -> TLS provider -> Network runtime
Application -> Logger
Logger -> Configuration
~~~

Một thứ tự init hợp lệ có thể là:

~~~text
Configuration
Network runtime
Logger
TLS provider
HTTP client
Application
~~~

Shutdown phải bảo đảm:

- Application ngừng trước các thư viện mà nó gọi.
- HTTP client dừng trước TLS provider và network runtime.
- TLS provider dừng trước network runtime.
- Logger dừng sau các module còn cần ghi log trong cleanup.
- Configuration chỉ dừng khi mọi consumer đã hoàn tất.

Nếu Logger và TLS provider độc lập sau khi Configuration sẵn sàng, thứ tự giữa chúng có thể khác nhau. Điều quan trọng là mọi cạnh dependency đều được tôn trọng.

## 13. Dependency tùy chọn và dependency bắt buộc

Không phải mọi dependency đều bắt buộc:

- **Required dependency:** thiếu nó thì module không thể hoạt động đúng; init phải thất bại.
- **Optional dependency:** module có thể hoạt động với tính năng suy giảm hoặc bỏ qua tính năng đó.
- **Runtime-discovered dependency:** chỉ được biết khi nạp plugin hoặc đọc cấu hình.
- **Platform dependency:** chỉ tồn tại trên một nền tảng hoặc cấu hình nhất định.

Optional dependency cần có fallback rõ. Ví dụ, module metrics có thể không được cài; ứng dụng vẫn chạy nhưng không xuất metrics. Không nên âm thầm bỏ qua một dependency thực ra cần thiết cho correctness.

Dependency manager cũng cần biết cạnh nào là optional để topological ordering và failure propagation không coi mọi lỗi như nhau.

## 14. Dependency cycle

Một cycle xuất hiện khi A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A. Khi đó không có thứ tự topological nào thỏa tất cả dependency.

~~~mermaid
flowchart LR
    A["Library A"]
    B["Library B"]
    C["Library C"]
    A --> B
    B --> C
    C --> A
~~~

Một cycle thường chỉ ra thiết kế coupling quá chặt hoặc trách nhiệm chưa được phân tách. Không nên giải quyết bằng cách tùy tiện gọi init lẫn nhau và hy vọng một module “đã đủ sẵn sàng”.

### 14.1. Cách phá cycle

- Tách interface/protocol chung thành module thứ ba.
- Chuyển một dependency thành callback hoặc dependency injection được thiết lập sau init.
- Chia init thành hai pha: allocate/register trước, activate sau.
- Đảo chiều phụ thuộc bằng interface do consumer sở hữu.
- Gom các module thực chất cùng một lifecycle thành một component duy nhất.

Hai-phase initialization chỉ phù hợp khi trạng thái giữa hai pha được định nghĩa rõ và không cho phép request sử dụng module trước khi activate hoàn tất.

## 15. Lazy initialization

Lazy initialization trì hoãn init tới lần đầu thành phần được sử dụng. Nó giảm công việc khởi động và tránh tạo dependency không cần thiết.

Tuy nhiên, lazy init vẫn phải tuân theo dependency order. Khi A được gọi lần đầu và cần B, hệ thống phải bảo đảm B Ready trước khi A thực hiện công việc cần B.

### 15.1. Concurrent first use

Nếu nhiều thread cùng gọi A lần đầu, chỉ một thread nên thực hiện init; các thread còn lại chờ kết quả hoặc nhận cùng lỗi. Nếu không, module có thể tạo hai pool, hai worker hoặc hai kết nối singleton ngoài ý muốn.

State transition từ Uninitialized sang Initializing cần được đồng bộ. Không nên dùng một boolean không atomic hoặc kiểm tra rồi gán tách rời trong môi trường đa luồng.

### 15.2. Lazy init và lỗi

Nếu init thất bại, cần quy định lần gọi sau có retry hay giữ sticky failure. Retry tự động có thể phù hợp với lỗi tạm thời, nhưng cũng có thể tạo vòng lặp tải cao nếu dependency đang hỏng. Nên có backoff, giới hạn retry hoặc chính sách fail-fast phù hợp.

## 16. Idempotency của init và shutdown

Một API init có thể được gọi nhiều lần do nhiều component cùng phụ thuộc một thư viện. Cần định nghĩa:

- Init chỉ chạy một lần hay mỗi lần tăng reference count?
- Init lần hai khi Ready trả success, tăng refcount hay báo lỗi?
- Shutdown một lần giảm refcount hay kết thúc ngay?
- Shutdown khi Uninitialized có no-op hay báo lỗi?
- Init trong lúc Stopping có chờ, thất bại hay tạo generation mới?

**Idempotent init** thường có nghĩa gọi lại không tạo thêm tài nguyên hoặc trạng thái sai. Nhưng không nên mặc định idempotency tương đương reference counting; đây là hai hợp đồng khác nhau.

Một shutdown idempotent có thể cho phép gọi lặp mà không double-free. Tuy nhiên, nếu API dùng refcount, mỗi release vẫn phải tương ứng với một acquire; gọi shutdown dư có thể làm count âm hoặc kết thúc module khi consumer khác còn cần.

## 17. Reference counting cho shared dependency

Một dependency có thể được nhiều consumer sử dụng. Khi A và B cùng cần C:

1. A acquire C.
2. B acquire C.
3. C được init một lần khi reference count chuyển từ 0 lên 1.
4. A release C; count còn 1 nên C vẫn Ready.
5. B release C; count về 0 nên C mới được shutdown.

~~~mermaid
flowchart TD
    A["A acquire C"]
    B["B acquire C"]
    C["C initialized<br/>refcount = 2"]
    D["A release C<br/>refcount = 1"]
    E["B release C<br/>refcount = 0"]
    F["Shutdown C"]
    A --> B --> C --> D --> E --> F
~~~

Đây là mô hình khái niệm. Reference count cần được cập nhật đồng bộ; thao tác acquire/release đồng thời phải không làm init hai lần hoặc shutdown quá sớm.

### 17.1. Ai tăng và giảm reference?

Mỗi consumer chỉ release reference mà chính nó đã acquire. Không nên để một module tự giảm reference của module khác hoặc gọi global shutdown không xét ownership.

Một handle/scope có thể đại diện cho một dependency lease. Khi consumer kết thúc, nó release lease; dependency manager quyết định khi nào refcount về 0 và shutdown thực sự.

## 18. Dependency scope và process lifetime

Không phải thư viện nào cũng cần init/shutdown theo từng request. Có thể phân chia lifetime:

- **Process lifetime:** logger nền tảng, allocator hoặc runtime core tồn tại tới khi process kết thúc.
- **Application scope:** các dịch vụ dùng trong suốt vòng đời ứng dụng.
- **Session/request scope:** transaction, context hoặc tài nguyên ngắn hạn.
- **Plugin scope:** thư viện chỉ sống khi plugin được load.
- **Task scope:** tài nguyên gắn với một nhóm task và được release khi scope đóng.

Dependency có lifetime dài hơn consumer thường dễ quản lý. Nếu consumer sống lâu hơn dependency, sẽ có nguy cơ dùng tài nguyên đã kết thúc.

Một module process-lifetime có thể không cần shutdown tường minh nếu OS thu hồi toàn bộ tài nguyên khi process kết thúc. Nhưng nếu nó sở hữu thread, file, socket hoặc thực hiện flush dữ liệu quan trọng, shutdown có trật tự vẫn cần thiết.

## 19. Dynamic library và loader dependency

Dynamic loader có thể quản lý dependency ở mức binary: tìm shared library, nạp module, resolve symbol và áp dụng quy tắc reference của loader. Tuy nhiên, loader không tự hiểu toàn bộ dependency nghiệp vụ hoặc tài nguyên mà thư viện khởi tạo sau khi được load.

Phân biệt:

- **Load/unload:** ánh xạ hoặc gỡ module binary khỏi process.
- **Initialize/shutdown:** tạo hoặc giải phóng trạng thái runtime của module.
- **Dependency resolution:** xác định module/symbol mà binary cần.
- **Service dependency:** quan hệ sử dụng giữa các thành phần khi chạy.

Một thư viện có thể đã được load nhưng chưa được initialize theo API của nó. Ngược lại, một module có thể đã shutdown logic nhưng vẫn còn được loader giữ vì module khác đang tham chiếu symbol.

## 20. Plugin load và unload

Plugin thường có dependency riêng và có thể được load/unload trong khi host vẫn chạy. Host cần:

1. Xác định dependency của plugin.
2. Load các binary cần thiết.
3. Resolve symbol và kiểm tra ABI/version.
4. Initialize dependency theo thứ tự.
5. Initialize plugin.
6. Công bố plugin sẵn sàng cho request.

Khi unload:

1. Ngừng dispatch request mới tới plugin.
2. Unregister callback, route và event subscription.
3. Chờ request, callback và worker đang chạy kết thúc.
4. Shutdown plugin.
5. Shutdown dependency chỉ khi không còn consumer khác.
6. Unload binary sau khi không còn code pointer hoặc object của module được sử dụng.

### 20.1. Không unload khi còn code pointer

Callback function pointer, vtable, destructor hoặc return address có thể trỏ vào code của plugin. Nếu unload binary khi những tham chiếu đó còn tồn tại, lần gọi sau có thể nhảy vào vùng code đã bị unmap.

Vì vậy, plugin unload cần một quiescence barrier: bảo đảm không còn thread nào thực thi code plugin và không còn callback có thể bắt đầu.

## 21. Constructor/destructor tự động của thư viện

Một số nền tảng và toolchain hỗ trợ constructor/destructor khi shared library được load/unload hoặc static object initialization trước/sau entry point. Cơ chế này tiện cho setup đơn giản, nhưng có rủi ro:

- Thứ tự giữa các thư viện độc lập có thể không được bảo đảm như ứng dụng mong muốn.
- Init có thể chạy trước khi logging/configuration của ứng dụng sẵn sàng.
- Constructor có thể chạy trong ngữ cảnh loader giữ lock.
- Gọi load/unload lồng nhau hoặc thực hiện I/O phức tạp có thể deadlock.
- Lỗi init khó được truyền về caller theo API rõ ràng.

Đối với tài nguyên quan trọng hoặc cần báo lỗi, explicit init/shutdown API thường dễ kiểm soát hơn. Constructor tự động nên giữ công việc nhỏ, không tạo side effect lớn và tuân theo giới hạn nền tảng.

## 22. Concurrency và reentrancy trong init/shutdown

Init/shutdown có thể được gọi đồng thời từ nhiều thread. Cần xác định:

- Có cho phép nhiều thread gọi init cùng lúc không?
- Caller thứ hai chờ init đang chạy hay nhận trạng thái InProgress?
- Shutdown có thể chạy trong lúc init không?
- Callback trong init có thể gọi ngược vào API cùng module không?
- Một dependency có thể gọi lại consumer trong khi consumer chưa Ready không?

### 22.1. Reentrancy

Một hàm init có thể đăng ký callback với dependency; dependency gọi callback ngay trong lúc đăng ký. Callback lại gọi API của module đang Initializing. Nếu module chưa sẵn sàng hoặc đang giữ lock init, có thể xảy ra lỗi trạng thái hoặc deadlock.

Giải pháp là định nghĩa rõ callback có thể được gọi đồng bộ ngay trong quá trình đăng ký hay chỉ sau khi đăng ký trả về; tránh gọi code bên ngoài khi đang giữ lock nội bộ nếu có thể; và không công bố Ready trước khi invariant được thiết lập.

### 22.2. Không giữ lock khi chờ dependency tùy tiện

Nếu module A giữ lock A rồi gọi init B, trong khi B callback ngược gọi A và cần lock A, hệ thống có thể deadlock. Dependency graph không tự ngăn deadlock do lock ordering hoặc reentrancy.

Nên dùng state machine và condition/event để các caller chờ mà không giữ lock cần thiết cho tiến trình init; đồng thời thiết lập quy tắc lock order giữa module.

## 23. Shutdown bất đồng bộ và quiescence

Một thư viện có thể sở hữu:

- Worker thread.
- Timer định kỳ.
- Socket I/O đang pending.
- Callback đã enqueue.
- Task hoặc coroutine.
- Subscription tới event bus.

Shutdown cần chờ hoặc hủy các hoạt động này trước khi giải phóng context. Gọi hàm shutdown rồi trả về ngay không nhất thiết nghĩa là mọi worker đã dừng.

Một API có thể cung cấp:

- Shutdown đồng bộ: chờ cleanup hoàn tất.
- Shutdown bất đồng bộ: trả future/handle báo khi đã dừng.
- Begin-stop và join riêng: tách yêu cầu dừng với chờ kết thúc.
- Deadline shutdown: chờ trong giới hạn rồi áp dụng chính sách còn lại.

Hợp đồng cần xác định khi nào module được coi là Stopped và khi nào caller có thể giải phóng object phụ thuộc vào module đó.

## 24. Failure propagation giữa các dependency

Nếu dependency B thất bại khi init, dependent A không thể chuyển sang Ready nếu A yêu cầu B. Lỗi cần được truyền lên chuỗi dependency với đủ ngữ cảnh:

~~~text
Application init failed
  because HTTP client init failed
    because TLS provider init failed
      because configuration was invalid
~~~

Error chain nên giữ nguyên nguyên nhân gốc và bổ sung module/operation thất bại. Không nên chỉ trả “initialization failed” làm mất thông tin giúp chẩn đoán.

Nếu dependency optional thất bại, module có thể tiếp tục ở chế độ suy giảm nếu hợp đồng cho phép. Cần công bố capability nào không khả dụng để caller không giả định đầy đủ tính năng.

## 25. Retry init và recovery

Retry chỉ an toàn nếu module có thể trở lại trạng thái sạch sau lần thất bại trước. Trước khi retry cần xác định:

- Tài nguyên đã tạo một phần được cleanup chưa?
- Có worker/callback cũ còn chạy không?
- Dependency nào đã Ready và ai đang giữ reference?
- Lỗi có khả năng tạm thời hay là cấu hình/ABI không tương thích?
- Có cần backoff hoặc giới hạn số lần retry?
- Có generation/version để callback cũ không tác động lần init mới không?

Không nên retry ngay trong vòng lặp vô hạn khi lỗi là thiếu cấu hình hoặc dependency binary không tương thích. Những lỗi đó cần sửa nguyên nhân trước.

## 26. Best practices cho dependency lifecycle

1. Khai báo dependency trực tiếp và gián tiếp một cách tường minh.
2. Dùng DAG và topological order để init dependency trước consumer.
3. Shutdown theo thứ tự ngược và chỉ sau khi consumer đã quiescent.
4. Phát hiện cycle trước khi thực thi init.
5. Phân biệt required, optional và platform-specific dependency.
6. Dùng state machine thay cho một boolean initialized.
7. Chỉ publish Ready sau khi init hoàn tất.
8. Cleanup một phần theo thứ tự ngược khi init thất bại.
9. Định nghĩa idempotency và reference counting rõ ràng.
10. Đồng bộ concurrent init/shutdown và tránh reentrant deadlock.
11. Chờ callback, worker và I/O hoàn tất trước khi release dependency.
12. Không unload plugin khi còn code pointer hoặc object tham chiếu module.
13. Giữ error chain để tìm dependency gốc gây lỗi.
14. Dùng explicit lifecycle API cho tài nguyên quan trọng.

## 27. Ví dụ một dependency manager tối giản

Một dependency manager có thể quản lý state và reference count:

~~~text
acquire(module):
    lock lifecycle

    nếu module.state == Ready:
        module.refcount += 1
        unlock
        return handle

    nếu module.state == Initializing:
        wait until state changes
        retry acquire

    nếu module.state == Stopping:
        wait until Stopped
        retry hoặc trả lỗi theo policy

    module.state = Initializing
    unlock lifecycle

    for dep in topological_dependencies(module):
        acquire(dep)

    result = module.init()

    lock lifecycle
    nếu result == success:
        module.state = Ready
        module.refcount = 1
    else:
        module.state = Failed
    notify waiters
    unlock lifecycle

    nếu failure:
        release các dependency đã acquire theo thứ tự ngược
        return error

    return handle
~~~

Đây chỉ là phác thảo. Một implementation thực tế cần xử lý cycle detection, lock granularity, cancellation trong lúc chờ, exception, rollback, retry policy và race giữa acquire với release.

Release có thể hoạt động theo nguyên tắc:

~~~text
release(module):
    lock lifecycle
    decrement module.refcount

    nếu refcount > 0:
        unlock
        return

    module.state = Stopping
    unlock lifecycle

    module.quiesce()
    module.drain_or_cancel_work()
    module.shutdown()
    release dependencies theo thứ tự ngược

    lock lifecycle
    module.state = Stopped
    notify waiters
    unlock lifecycle
~~~

Không giữ lifecycle lock trong khi gọi callback bên ngoài hoặc chờ worker nếu những hoạt động đó có thể gọi ngược vào dependency manager.

## 28. Chẩn đoán lỗi thứ tự init/shutdown

Khi ứng dụng crash lúc startup/shutdown hoặc plugin unload, hãy kiểm tra:

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Dependency graph có đầy đủ không? | Có callback, allocator, scheduler hoặc event bus bị bỏ sót không? |
| Hướng cạnh được hiểu thế nào? | A → B nghĩa A cần B hay B cần A? |
| Init order có topological không? | Dependency đã Ready trước consumer chưa? |
| Shutdown order có đảo ngược hợp lệ không? | Consumer đã dừng trước dependency chưa? |
| Có cycle không? | Module nào khởi tạo lẫn nhau? |
| Init thất bại ở bước nào? | Tài nguyên đã tạo một phần được cleanup chưa? |
| State có được publish an toàn không? | Thread khác có thấy Ready quá sớm không? |
| Refcount có chính xác không? | Có acquire/release thiếu hoặc thừa không? |
| Callback/worker còn chạy không? | Đã đạt quiescence trước destroy/unload chưa? |
| Loader và runtime lifecycle khác nhau không? | Binary đã load không có nghĩa service đã Ready. |

### 28.1. Triệu chứng thường gặp

- **Crash khi startup:** consumer gọi dependency chưa Ready hoặc constructor chạy sai thứ tự.
- **Crash khi shutdown:** dependency bị giải phóng trước consumer.
- **Init chạy hai lần:** concurrent first use không được đồng bộ hoặc singleton/refcount semantics không rõ.
- **Rò rỉ sau init failure:** rollback bỏ sót worker, callback, handle hoặc dependency reference.
- **Shutdown treo:** callback/worker không dừng hoặc lock ordering tạo deadlock.
- **Plugin unload crash:** còn function pointer, vtable, callback hoặc thread chạy trong module.
- **Module không bao giờ shutdown:** reference count bị giữ hoặc dependency lease không được release.
- **Retry làm trạng thái hỏng hơn:** lần init cũ chưa cleanup/quiescent trước lần mới.

## 29. Những nhầm lẫn thường gặp

**“Thư viện nào được load trước thì phải init trước.”** Không. Thứ tự load binary và thứ tự khởi tạo dịch vụ là hai việc khác nhau; init phải theo dependency thực tế.

**“Chỉ cần đảo danh sách init là shutdown luôn đúng.”** Chỉ đúng khi danh sách init là topological ordering đầy đủ và dependency graph không thiếu cạnh.

**“Nếu init thất bại thì không có gì cần cleanup.”** Không. Nhiều tài nguyên có thể đã được tạo trước bước lỗi.

**“Gọi shutdown một lần là dependency đã dừng.”** Không nếu còn consumer hoặc reference khác đang sử dụng.

**“Reference count thay thế state machine.”** Không. Refcount quản lý số owner; state machine quản lý tiến trình init/ready/stopping.

**“Optional dependency có thể bỏ qua mà không cần báo.”** Không. Caller cần biết capability nào bị suy giảm.

**“Loader unload sẽ tự dừng worker và callback của plugin.”** Không. Host/plugin phải quiesce hoạt động trước khi unload code.

**“Shutdown đồng bộ luôn an toàn khi giữ mutex.”** Không. Callback hoặc worker đang được chờ có thể cần chính mutex đó.

**“Dependency graph không có cycle thì không thể deadlock.”** Không. Lock ordering, callback reentrancy và chờ đồng thời vẫn có thể tạo deadlock.

**“Init idempotent nghĩa là shutdown có thể gọi tùy ý.”** Không. Idempotency và reference counting có semantics riêng; release dư vẫn có thể là lỗi.

## 30. Tình huống tự kiểm tra

**Tình huống A — Dependency order.** A phụ thuộc B, B phụ thuộc C. Thứ tự init hợp lệ là gì? **C, rồi B, rồi A.**

**Tình huống B — Shutdown.** Với cùng đồ thị, thứ tự shutdown là gì? **A, rồi B, rồi C**, sau khi mỗi consumer đã ngừng dùng dependency.

**Tình huống C — Dependency gián tiếp.** A chỉ gọi B; B dùng C. Có cần giữ C sống khi A hoạt động không? **Có**, vì A phụ thuộc gián tiếp vào C thông qua B.

**Tình huống D — Partial init.** Module mở file thành công nhưng đăng ký callback thất bại. Cần làm gì? **Unregister những gì đã đăng ký (nếu có), đóng file, giải phóng các tài nguyên đã tạo theo thứ tự ngược và trả lỗi.**

**Tình huống E — Shared dependency.** A và B cùng acquire C. A release trước. C có được shutdown ngay không? **Không**, nếu B vẫn giữ reference; C chỉ shutdown khi ownership/reference cuối cùng được release.

**Tình huống F — Cycle.** A cần B, B cần A. Topological ordering có tồn tại không? **Không.** Cần phá cycle bằng interface, dependency injection hoặc hai-phase initialization có hợp đồng rõ.

**Tình huống G — Concurrent init.** Hai thread cùng gọi init singleton lần đầu. Điều gì cần bảo đảm? **Chỉ một init thực sự chạy; thread còn lại chờ hoặc nhận cùng kết quả/lỗi.**

**Tình huống H — Plugin unload.** Plugin đã unregister callback nhưng một callback đang chạy. Có thể unload binary ngay không? **Không.** Phải chờ callback và mọi thread đang thực thi code plugin đạt quiescence.

**Tình huống I — Shutdown deadlock.** Host giữ lock rồi gọi shutdown-and-wait; worker cần lock đó để kết thúc. Điều gì xảy ra? **Deadlock.** Nhả lock trước khi chờ worker.

**Tình huống J — Retry.** Init thất bại, nhưng worker cũ vẫn chạy. Có nên retry ngay không? **Không.** Phải dừng/cleanup và đạt trạng thái an toàn trước khi tạo generation mới.

## 31. Ghi nhớ

Nếu A phụ thuộc B, **B phải sẵn sàng trước A và A phải dừng trước B**. Dependency graph dạng DAG cho phép xác định thứ tự init bằng topological ordering; shutdown thực hiện theo thứ tự ngược. Dependency gián tiếp, callback, worker, allocator và event subscription cũng là một phần của quan hệ lifetime, không chỉ các lời gọi API trực tiếp.

Hãy dùng state machine để phân biệt Uninitialized, Initializing, Ready, Failed, Stopping và Stopped; chỉ công bố Ready sau khi init hoàn tất. Khi init thất bại, cleanup phần đã tạo theo thứ tự ngược. Khi shutdown, ngừng nhận việc mới, drain/cancel công việc, chờ callback và worker quiescent rồi mới release dependency hoặc unload module. Reference count, cycle detection, concurrency control và failure propagation cần được định nghĩa rõ để vòng đời thư viện an toàn trên mọi runtime và nền tảng.
