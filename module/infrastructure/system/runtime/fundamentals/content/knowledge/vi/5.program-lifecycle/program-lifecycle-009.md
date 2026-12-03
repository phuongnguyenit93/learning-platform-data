# Quan hệ giữa vòng đời tiến trình, tác vụ và dịch vụ runtime

## Mục tiêu học tập

Trong chương **Vòng đời chương trình** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt **tiến trình (process)**, **tác vụ (task)** và **dịch vụ hỗ trợ lúc chạy (runtime service)** theo trách nhiệm, trạng thái và phạm vi tồn tại.
2. Giải thích vì sao một tiến trình có thể phục vụ nhiều tác vụ; một tác vụ có thể cần nhiều thành phần hỗ trợ; một dịch vụ có thể tồn tại lâu hơn hoặc ngắn hơn tiến trình sử dụng nó.
3. Đọc các sơ đồ vòng đời để xác định thứ tự khởi động, nhận việc, chờ, hủy, dừng và thu hồi tài nguyên.
4. Phân biệt **tác vụ hoàn thành**, **tiến trình thoát**, **dịch vụ ngừng cung cấp khả năng** và **dịch vụ được bộ giám sát khởi động lại**.
5. Thiết kế hoặc chẩn đoán một trình tự shutdown có kiểm soát mà không mặc định mọi môi trường đều có hệ điều hành, luồng, máy ảo hay garbage collector.

> **Phạm vi:** “Runtime” trong bài là môi trường thực thi **của chương trình và phần mềm nói chung**, không phải runtime dành riêng cho một ngôn ngữ. Các hình vẽ dùng mô hình thường gặp trên hệ điều hành để làm ví dụ. Trong firmware, hệ nhúng, trình thông dịch, môi trường máy ảo hoặc hệ thống phân tán, vai trò có thể được gộp, tách hoặc triển khai theo cách khác.

## 1. Ba đối tượng, ba câu hỏi khác nhau

Hãy xét một ứng dụng nhận yêu cầu, xử lý dữ liệu rồi ghi kết quả. Ta có thể hỏi:

- **Tiến trình:** Bối cảnh thực thi nào chứa mã, trạng thái và tài nguyên của chương trình?
- **Tác vụ:** Đơn vị công việc nào đang được thực hiện, đang chờ, đã hoàn thành hoặc cần hủy?
- **Dịch vụ runtime:** Thành phần nào cung cấp khả năng cần thiết cho việc thực thi, chẳng hạn lập lịch công việc, cấp phát bộ nhớ, I/O hoặc ghi log?

Ba khái niệm này có thể liên quan mật thiết nhưng **không đồng nhất**:

| Khái niệm | Đơn vị chính | Ai thường quản lý? | Dấu mốc vòng đời thường gặp |
| --- | --- | --- | --- |
| **Tiến trình (process)** | Ngữ cảnh chạy với không gian địa chỉ và tài nguyên được hệ điều hành quản lý | Hệ điều hành; bộ giám sát có thể yêu cầu tạo, dừng và khởi động lại | Tạo/nạp → sẵn sàng/chạy → thoát → hệ điều hành thu hồi phần tài nguyên |
| **Tác vụ (task)** | Một công việc hoặc đơn vị điều phối; có thể là OS thread, coroutine, job trong hàng đợi hoặc một lần xử lý yêu cầu | Kernel, scheduler của runtime, ứng dụng hoặc hệ thống job | Tạo → xếp lịch → chạy/chờ → hoàn thành, lỗi hoặc bị hủy |
| **Dịch vụ runtime (runtime service)** | Một khả năng hỗ trợ thực thi, được cung cấp qua thư viện, thành phần trong tiến trình hoặc dịch vụ bên ngoài | Runtime/ứng dụng, hệ điều hành, host hoặc bộ quản lý dịch vụ | Khởi tạo → sẵn sàng → phục vụ → ngừng nhận việc → đóng tài nguyên hoặc được tái khởi động |

Ở đây **“dịch vụ runtime” là một vai trò chức năng**, không phải lúc nào cũng là một tiến trình nền có tên “service”. Bộ cấp phát bộ nhớ trong cùng tiến trình là một thành phần hỗ trợ; một dịch vụ lưu trữ ở máy khác cũng có thể là phụ thuộc lúc chạy. Một hệ điều hành có thể cung cấp scheduler hoặc hệ thống tệp mà ứng dụng sử dụng nhưng không trực tiếp “sở hữu” logic nhiệm vụ của ứng dụng.

**Lưu ý thuật ngữ “task”:** các hệ điều hành và framework đặt tên khác nhau. Trong một tài liệu, task có thể là thread của kernel; tài liệu khác dùng task cho công việc bất đồng bộ hoặc job gửi vào hàng đợi. Phải xác định **ai tạo, ai lập lịch và ai xác nhận hoàn thành** trước khi suy ra trạng thái của task.

## 2. Vòng đời tiến trình: ranh giới tài nguyên và thực thi

Trong hệ điều hành có khái niệm process, tiến trình thường chứa hoặc tham chiếu đến không gian địa chỉ, quyền truy cập, bảng tài nguyên đang mở, và một hoặc nhiều luồng thực thi tùy nền tảng. **Một tiến trình không có nghĩa là một tác vụ.** Nó có thể phục vụ nhiều công việc nối tiếp hoặc đồng thời.

Sơ đồ sau là **mô hình trạng thái khái niệm**:

```mermaid
stateDiagram-v2
    [*] --> Tao: yêu cầu tạo chương trình
    Tao --> SanSang: chuẩn bị ngữ cảnh / nạp
    SanSang --> DangChay: được cấp thời gian CPU
    DangChay --> SanSang: hết lượt CPU
    DangChay --> DangCho: chờ I/O / sự kiện
    DangCho --> SanSang: điều kiện chờ được đáp ứng
    DangChay --> DangKetThuc: yêu cầu dừng / lỗi / hoàn tất
    DangCho --> DangKetThuc: dừng hoặc bị kết thúc
    SanSang --> DangKetThuc: bị kết thúc
    DangKetThuc --> DaThoat: hoàn tất thu dọn thuộc phạm vi tiến trình
    DaThoat --> [*]
```

Không nên hiểu sơ đồ như máy trạng thái chuẩn của mọi OS. Trong thực tế, **lập lịch CPU thường áp dụng cho luồng (thread)**, còn tiến trình là ranh giới tài nguyên; các thuật ngữ *running/waiting/ready* phía trên là cách nhìn tổng quát. Một số hệ thống có các trạng thái suspended, stopped, zombie hoặc biến thể khác. Chẳng hạn trên Unix-like, tiến trình đã thoát có thể còn một bản ghi chờ tiến trình cha thu nhận trạng thái (*reap*); điều đó **không có nghĩa mã của nó còn chạy**.

### Các mốc quan trọng

1. **Tạo và chuẩn bị:** hệ điều hành hoặc host thiết lập ngữ cảnh, quyền, bộ nhớ và điểm bắt đầu; loader có thể nạp/ánh xạ chương trình. Những việc này không nhất thiết hoàn tất trong một bước.
2. **Thực thi:** mã chạy trên CPU hoặc thông qua engine; các thread/tác vụ lần lượt sử dụng tài nguyên của tiến trình.
3. **Chờ:** tiến trình có thể chưa làm việc hữu ích vì thread chờ I/O, khóa, timer hoặc sự kiện; không phải mọi “đang sống” đều đồng nghĩa “đang dùng CPU”.
4. **Thoát:** diễn ra khi chương trình kết thúc theo thiết kế, xảy ra lỗi nghiêm trọng, hoặc một tác nhân có quyền yêu cầu chấm dứt.
5. **Thu hồi:** OS thường thu hồi không gian địa chỉ và các tài nguyên gắn với tiến trình; tuy nhiên tác động bên ngoài như dữ liệu đã gửi, giao dịch, công việc đã ủy quyền cho hệ khác **không tự động hoàn tác**.

Trong **bare metal / firmware**, có thể không có process ID, ranh giới tiến trình hay cơ chế OS thu hồi. Vẫn có vòng đời thực thi, từ reset/boot đến vòng lặp xử lý, chuyển trạng thái tiết kiệm điện hoặc khởi động lại; cần mô tả bằng các thực thể có thật ở môi trường đó.

## 3. Vòng đời tác vụ: ranh giới của một đơn vị công việc

Tác vụ có thể là:

- **Thread của hệ điều hành:** đơn vị được kernel lập lịch lên CPU; nhiều thread có thể dùng chung tài nguyên của một tiến trình.
- **Tác vụ bất đồng bộ/coroutine:** đơn vị công việc được bộ điều phối hoặc event loop của runtime quản lý; nhiều tác vụ có thể chia sẻ một thread hoặc sử dụng một nhóm thread.
- **Job trong hàng đợi:** thông điệp mô tả việc cần xử lý; một worker có thể nhận và thực hiện job. Job có thể vẫn tồn tại trong kho lưu trữ sau khi tiến trình worker thoát.
- **Một lần xử lý yêu cầu:** nhóm bước logic từ nhận yêu cầu đến phản hồi; có thể sử dụng nhiều thread, coroutine hoặc dịch vụ.

Một mô hình trạng thái thường gặp ở mức nghiệp vụ:

```mermaid
flowchart TD
    N["Tạo / tiếp nhận công việc"] --> Q["Chờ được xếp lịch hoặc nhận"]
    Q --> R["Đang thực hiện"]
    R --> W["Chờ tài nguyên, sự kiện hoặc I/O"]
    W --> Q
    R --> S{"Kết quả?"}
    S -->|Thành công| C["Hoàn thành"]
    S -->|Lỗi| F["Thất bại"]
    R --> X["Nhận yêu cầu hủy"]
    W --> X
    X --> Y{"Đã dừng và thu dọn?"}
    Y -->|Có| Z["Đã hủy"]
    Y -->|Chưa| R
```

**Hủy (cancellation) thường là một yêu cầu hoặc giao thức**, không bảo đảm tác vụ dừng ngay. Một task có thể phải đi đến điểm kiểm tra hủy, đánh thức lời gọi chờ, xử lý trạng thái dở dang và chạy phần dọn dẹp. Việc hủy một tác vụ cũng không tự động dừng công việc mà nó đã gửi sang dịch vụ khác.

Sơ đồ chỉ biểu diễn một số bước có thể có. Nhiều runtime có trạng thái hoàn thành bằng lỗi và hủy như hai kết quả khác nhau; một số job có thể được **thử lại**, quay về hàng đợi hoặc chuyển vào kho lỗi. Không nên dùng cùng một bộ trạng thái cho mọi hệ thống mà không đọc hợp đồng của scheduler hoặc hàng đợi thực tế.

### Đặc biệt: “chờ” khác “chết”

Tác vụ đang chờ I/O có thể tiêu thụ rất ít CPU nhưng vẫn **chiếm** một slot, bộ nhớ cho trạng thái, kết nối hoặc một giới hạn tài nguyên nào đó. Tiến trình có thể còn hoạt động trong khi hầu hết task đang chờ. Ngược lại, một task đã báo hoàn thành không có nghĩa mọi dữ liệu được ghi đã bền vững trên thiết bị hoặc mọi hệ thống ngoài đã áp dụng kết quả.

## 4. Vòng đời dịch vụ runtime: khả năng hỗ trợ có thể ở nhiều nơi

Dịch vụ runtime cung cấp các khả năng phục vụ quá trình chạy chương trình. Một số được liên kết trực tiếp trong ứng dụng; một số được host hay OS cung cấp; số khác tồn tại ở tiến trình/máy độc lập.

| Ví dụ dịch vụ/chức năng | Vị trí triển khai có thể có | Trách nhiệm thường gặp | Vòng đời có thể gắn với |
| --- | --- | --- | --- |
| **Bộ cấp phát bộ nhớ** | Thư viện trong tiến trình, thành phần runtime | Cấp và thu hồi vùng nhớ theo quy tắc | Tiến trình, runtime instance |
| **Scheduler của tác vụ async** | Event loop hoặc worker pool trong tiến trình | Nhận, sắp lịch, đánh thức tác vụ | Runtime instance; có thể kết thúc trước khi tiến trình thoát |
| **Bộ thu gom bộ nhớ (GC), nếu có** | Thành phần của runtime, đôi khi với luồng hỗ trợ | Thu hồi bộ nhớ được quản lý | Runtime instance và các vùng nhớ nó quản lý |
| **Ghi log/telemetry** | Thư viện, tiến trình agent hoặc dịch vụ xa | Thu thập và chuyển sự kiện | Yêu cầu, tiến trình hoặc dịch vụ độc lập |
| **I/O, DNS, hệ thống tệp** | Thư viện, kernel, thành phần host, dịch vụ mạng | Cung cấp giao diện làm việc với môi trường | OS/host và các phụ thuộc bên ngoài |
| **Job queue / message broker** | Thành phần độc lập có trạng thái bền vững | Lưu, phân phối, xác nhận/nhận lại công việc | Có thể tồn tại qua nhiều lần chạy worker |

**Không phải runtime nào cũng có GC, JIT, VM, event loop hoặc thread pool.** Một ứng dụng native nhỏ có thể gọi trực tiếp API nền tảng; một thiết bị nhúng có thể thực thi các bước trong vòng lặp; một engine có thể gộp nhiều vai trò vào một thành phần. Gọi một dịch vụ là “runtime” chỉ nói rằng chương trình dựa vào nó **trong lúc chạy**, không nói rằng nó bắt buộc có một process riêng.

Với dịch vụ có quy trình khởi động riêng, vòng đời thường có những cột mốc:

```mermaid
flowchart LR
    A["Chưa khởi tạo"] --> B["Khởi tạo cấu hình và tài nguyên"]
    B --> C["Sẵn sàng phục vụ"]
    C --> D["Đang phục vụ yêu cầu"]
    D --> C
    C --> E["Ngừng nhận việc mới"]
    D --> E
    E --> F["Đợi / hủy công việc còn lại"]
    F --> G["Đóng tài nguyên"]
    G --> H["Đã dừng"]
    B --> I["Khởi tạo lỗi"]
    D --> I
```

Ở đây trạng thái **sẵn sàng** (*ready*) khác **đang tồn tại** (*alive*): một tiến trình vừa khởi động có thể chưa mở cổng hoặc nạp xong dữ liệu. Ngược lại, tiến trình còn chạy nhưng không còn đáp ứng được yêu cầu. Một hệ thống có bộ giám sát có thể dựa trên các tín hiệu này để quyết định điều phối lưu lượng hay khởi động lại dịch vụ.

## 5. Các quan hệ: không có ánh xạ một–một

Sơ đồ dưới đây tách ba chiều: **ranh giới tồn tại**, **đơn vị công việc**, và **phụ thuộc chức năng**.

```mermaid
flowchart TB
    X["Bộ giám sát / host nếu có"]
    subgraph P["Tiến trình ứng dụng P"]
        A["Khởi tạo ứng dụng"]
        R["Runtime / thư viện hỗ trợ"]
        T1["Task 1: xử lý yêu cầu"]
        T2["Task 2: ghi log async"]
        T3["Task 3: công việc định kỳ"]
        A --> R
        R -. "sắp lịch / cấp tài nguyên" .-> T1
        R -. "sắp lịch / cấp tài nguyên" .-> T2
        R -. "sắp lịch / cấp tài nguyên" .-> T3
    end
    subgraph S["Dịch vụ / hệ thống ngoài tiến trình P"]
        Q["Job queue"]
        N["Dịch vụ mạng / lưu trữ"]
    end
    X -->|"tạo, giám sát, có thể khởi động lại"| P
    T1 -->|"gọi"| N
    T2 -->|"ghi"| N
    T3 -->|"nhận / xác nhận job"| Q
```

Đọc sơ đồ:

- Một tiến trình P có thể chứa **nhiều task** với thời gian sống khác nhau.
- Một runtime instance trong P có thể hỗ trợ nhiều task; khi runtime instance bị đóng, task dùng nó có thể không còn khả năng tiến triển đúng cách.
- Một task có thể gọi **dịch vụ ngoài P**. Dịch vụ đó có thể tiếp tục sống khi P đã thoát.
- Bộ giám sát có thể **tạo tiến trình P mới**, nhưng không làm cho bộ nhớ và stack của tiến trình cũ sống trở lại.

Các quan hệ này không nhất thiết là quan hệ cây đơn giản. Một job có thể được worker A khởi chạy, lưu trạng thái trong kho bền vững và được worker B tiếp tục sau khi A gặp sự cố. Một tiến trình có thể chứa nhiều runtime instance; một runtime instance có thể sử dụng nhiều luồng OS; một dịch vụ ngoài có thể phục vụ hàng trăm tiến trình.

### Ma trận thời gian sống

| Sự kiện | Tiến trình | Task trong tiến trình | Dịch vụ runtime trong tiến trình | Dịch vụ ngoài tiến trình |
| --- | --- | --- | --- | --- |
| **Một task hoàn thành** | Thường tiếp tục chạy | Task đó kết thúc; task khác có thể tiếp tục | Thường vẫn sẵn sàng | Có thể không đổi |
| **Một task bị hủy** | Có thể tiếp tục chạy | Dừng khi giao thức hủy có hiệu lực; cần dọn dẹp | Có thể hỗ trợ hủy và thu hồi trạng thái | Công việc đã gửi ra có thể vẫn chạy |
| **Ứng dụng thực hiện shutdown có kiểm soát** | Tiến tới thoát | Ngừng nhận việc mới; đợi hoặc hủy việc còn lại | Được đóng theo thứ tự phụ thuộc | Có thể tiếp tục chạy |
| **Tiến trình bị chấm dứt đột ngột** | Kết thúc, OS thu hồi tài nguyên thuộc tiến trình | Công việc trong tiến trình mất ngữ cảnh thực thi | Không được bảo đảm chạy callback/finalizer | Có thể vẫn chạy hoặc giữ trạng thái cũ |
| **Bộ giám sát khởi động lại** | Tiến trình mới, ngữ cảnh mới | Có thể tạo task mới hoặc nhận lại job đã lưu | Được khởi tạo lại theo cơ chế mới | Thường độc lập; cần cơ chế đồng bộ trạng thái |
| **Dịch vụ ngoài bị ngắt** | Có thể vẫn sống | Có thể lỗi, chờ, thử lại hoặc chuyển cách xử lý | Có thể phải xử lý mất phụ thuộc | Thành phần ngoài tạm ngưng/khởi động lại |

Từ “thường” và “có thể” trong bảng là chủ ý: **hợp đồng của hệ thống** quyết định thời điểm và hành vi cụ thể.

## 6. Một dòng thời gian minh họa: ứng dụng nhận và xử lý yêu cầu

Giả sử một dịch vụ chạy trên OS có tiến trình phục vụ yêu cầu và một thư viện runtime quản lý tác vụ bất đồng bộ:

```mermaid
sequenceDiagram
    participant H as Host / bộ giám sát
    participant P as Tiến trình P
    participant R as Runtime / thư viện
    participant T as Task xử lý yêu cầu
    participant E as Dịch vụ bên ngoài
    H->>P: Tạo tiến trình
    P->>R: Khởi tạo thành phần hỗ trợ
    R-->>P: Ready
    P-->>H: Báo sẵn sàng nhận yêu cầu
    H->>P: Chuyển yêu cầu mới
    P->>R: Tạo / lập lịch task
    R->>T: Bắt đầu thực hiện
    T->>E: Gửi thao tác I/O
    E-->>T: Trả kết quả
    T-->>R: Hoàn thành / thất bại
    R-->>P: Báo kết quả cho luồng xử lý
    H->>P: Yêu cầu shutdown
    P->>P: Ngừng nhận yêu cầu mới
    P->>R: Đợi hoặc hủy task còn lại
    R-->>P: Đã dọn các task trong phạm vi
    P->>R: Đóng thành phần hỗ trợ
    P-->>H: Thoát / trả mã kết thúc
```

Đây là **trình tự mong muốn** của một ứng dụng được thiết kế có kiểm soát, không phải cam kết luôn xảy ra. Một lỗi thiết bị, lỗi kernel, tín hiệu dừng không thể xử lý, mất điện hoặc quy trình bị ép dừng có thể bỏ qua một số bước.

**Điểm mấu chốt:** task được tạo sau khi tiến trình đã tồn tại, và có thể kết thúc trước tiến trình. Dịch vụ runtime hỗ trợ task phải đủ sẵn sàng khi task cần nó. Việc đợi các task trước khi đóng runtime giúp tránh tình trạng task còn dùng một thành phần đã bị giải phóng.

## 7. Thứ tự khởi động, sẵn sàng và đóng phụ thuộc

Một cách xác định thứ tự là dựa vào **đồ thị phụ thuộc**, không chỉ dựa vào thứ tự tên dịch vụ:

```mermaid
flowchart LR
    C["Cấu hình / tài nguyên nền"] --> R["Runtime scheduler / I/O"]
    R --> W["Worker xử lý"]
    W --> A["Báo ready / nhận công việc"]
```

Khi **khởi động**, thường cần chuẩn bị thành phần nền trước khi thành phần phụ thuộc vào nó được dùng. Khi **shutdown**, thường đi theo thứ tự ngược:

1. **Dừng nhận công việc mới:** gỡ khỏi hệ thống điều phối lưu lượng hoặc đóng điểm tiếp nhận theo cách phù hợp.
2. **Quản lý công việc đang chạy:** cho phép hoàn tất trong một khoảng thời gian có giới hạn, chuyển giao, hoặc yêu cầu hủy theo quy tắc của ứng dụng.
3. **Xác nhận công việc đã xử lý:** chỉ báo hoàn thành với queue, flush dữ liệu hoặc commit theo hợp đồng thực tế; phân biệt “đã nhận” và “đã xử lý”.
4. **Đóng các thành phần phụ thuộc:** worker, task scheduler, pool kết nối, logger và tài nguyên khác theo thứ tự có thể giải phóng an toàn.
5. **Thoát tiến trình:** trả trạng thái cho môi trường điều phối. Nếu hết thời gian dừng, host có thể chấm dứt cưỡng bức.

Nếu logger bị đóng **trước** khi task còn hoạt động ghi log, dữ liệu log có thể mất. Nếu pool kết nối bị đóng khi task còn đang gửi dữ liệu, task có thể lỗi. Ngược lại, nếu không ngừng nhận việc trước, lượng task mới có thể tiếp tục tăng khiến shutdown không kết thúc.

### Liveness, readiness và thời điểm khởi động

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Process alive** | Tiến trình còn tồn tại theo OS/host không? | Process vẫn có PID |
| **Liveness / khả năng còn vận hành** | Thành phần còn có khả năng tiến triển hay cần can thiệp? | Event loop không bị kẹt hoàn toàn |
| **Readiness / sẵn sàng nhận việc** | Có nên gửi **công việc mới** vào thời điểm này không? | Đã tải cấu hình, sẵn kết nối cần thiết, đủ năng lực |
| **Task completion** | Công việc cụ thể đã đạt điều kiện hoàn thành chưa? | Một yêu cầu đã có phản hồi hoặc job đã được xác nhận |

Các tín hiệu này không thể thay thế nhau. Một tiến trình **alive** vẫn có thể **not ready** trong lúc nạp dữ liệu, đang quá tải hoặc đang draining. Một task có thể thất bại trong khi dịch vụ vẫn *live* và *ready* để nhận task khác. Một trạng thái HTTP “ok” trên health endpoint cũng chỉ hữu ích nếu **nó kiểm tra đúng điều kiện** mà hệ thống cần.

## 8. Ba mô hình triển khai để thấy các quan hệ khác nhau

### Trường hợp A — Chương trình chạy một lần (batch/CLI)

Một chương trình được khởi động để đọc tệp, tính toán và xuất kết quả:

```text
Host tạo process
  -> nạp chương trình / khởi tạo hỗ trợ tối thiểu
  -> thực hiện một hoặc nhiều bước xử lý
  -> hoàn tất việc / báo lỗi
  -> giải phóng tài nguyên / process thoát
```

Một tác vụ logic có thể trùng gần hết thời gian sống của tiến trình; nhưng đó là **lựa chọn thiết kế**, không phải định nghĩa. Một CLI vẫn có thể dùng nhiều thread hoặc task. Khi process thoát, host có thể nhận exit code; exit code **không tự chứng minh** dữ liệu đã được lưu bền vững hoặc hệ thống ngoài đã hoàn thành thao tác được gửi.

### Trường hợp B — Dịch vụ chạy lâu và phục vụ nhiều yêu cầu

Một server tồn tại nhiều giờ/ngày; mỗi yêu cầu được xử lý bằng một hoặc nhiều task. Runtime scheduler, pool kết nối và logger tồn tại xuyên nhiều yêu cầu:

```text
Process P: |------------------------------ sống ------------------------------|
Runtime R:   |------------------------ sẵn sàng -----------------------|
Task A:            |---- chạy ----|
Task B:               |--- chờ I/O ------- chạy ---|
Task C:                          |--- chạy ---|
Shutdown:                                            ngừng nhận -> drain -> đóng
```

**Không nên khởi tạo rồi đóng toàn bộ runtime cho mỗi request** nếu runtime được thiết kế để dùng chung theo tiến trình; cũng không nên giữ mãi tài nguyên thuộc về từng request sau khi task đã hoàn tất. Phân định phạm vi sở hữu và thời gian sống quyết định cách tránh rò rỉ và tránh sử dụng tài nguyên đã đóng.

### Trường hợp C — Worker xử lý job từ hàng đợi

Queue lưu job và tiến trình worker lấy job để xử lý:

```text
Queue bền vững:   job J chờ -> đã giao cho worker -> xác nhận hoàn thành
Worker process 1:      nhận J -> xử lý -> gặp sự cố -> thoát
Worker process 2:                                nhận lại J -> hoàn tất -> ack
```

Để việc nhận lại xảy ra, queue phải có **cơ chế giao lại theo hợp đồng cụ thể**, chẳng hạn visibility timeout hoặc lease; không phải mọi queue đều bảo đảm điều đó. Công việc xử lý có thể được lặp lại. Vì vậy, nơi phù hợp cần dùng **idempotency key**, trạng thái xử lý bền vững hoặc cơ chế giao dịch để tránh tác động ngoài ý muốn.

Một **job còn tồn tại** không có nghĩa task trong process cũ còn sống. Nếu worker cũ đã ghi một phần kết quả ra hệ khác trước khi chết, worker mới phải tính đến kết quả đó; việc OS thu hồi tài nguyên process không tự động đảo ngược mọi side effect.

### Trường hợp D — Firmware không có tiến trình OS

Thiết bị nhúng có thể chạy vòng lặp điều khiển hoặc RTOS có task mà không có process theo nghĩa OS thông dụng:

```text
Reset / boot
  -> thiết lập bộ nhớ và thiết bị
  -> vòng lặp/tác vụ điều khiển
  -> phục vụ ngắt, timer, I/O
  -> sleep mode / reboot / power off
```

Ở đây vẫn có **vòng đời chương trình và tác vụ** nhưng không cần tạo ra một thực thể process tưởng tượng. “Dịch vụ runtime” có thể là thư viện firmware, bộ cấp phát, bộ quản lý ngắt, scheduler RTOS hoặc chỉ là các hàm hỗ trợ. Sơ đồ phải theo đúng cơ chế thực tế.

## 9. Những lỗi thường đến từ ranh giới thời gian sống

| Hiện tượng | Ranh giới nghi vấn | Cách kiểm chứng |
| --- | --- | --- |
| Ứng dụng báo đã thoát nhưng việc vẫn tiếp tục ở hệ thống ngoài | Task đã ủy quyền cho dịch vụ riêng; job còn trong queue | Tra định danh job/yêu cầu, trạng thái xác nhận, nhật ký dịch vụ ngoài |
| Shutdown bị treo | Task chờ vô hạn, không xử lý hủy, khóa hoặc I/O không có deadline | Trace task còn sống, timeout, stack/thread state và phụ thuộc đang chờ |
| Mất log ở cuối quá trình tắt | Logger đóng trước task hoặc buffer chưa flush | Timeline đóng từng thành phần, số log chưa ghi, quy tắc flush |
| Process còn sống nhưng không phục vụ được | Runtime scheduler bị kẹt, pool cạn, phụ thuộc không sẵn sàng | Readiness, lượng task/queue, số worker và thời gian chờ |
| Task thất bại kéo theo dừng toàn bộ dịch vụ | Chính sách lan truyền lỗi, supervisor, lỗi không được xử lý | Quan sát lỗi đầu tiên và quy tắc xử lý exception/failure |
| Worker khởi động lại rồi xử lý job trùng | Phát lại job; xác nhận job xảy ra sau side effect | Log theo job ID, chính sách ack/retry, khả năng idempotent |
| Tiến trình mới không có trạng thái cũ | Trạng thái chỉ nằm trong RAM process cũ | Xác định nguồn dữ liệu bền vững, snapshot, bước restore |
| Bộ nhớ còn tăng sau mỗi lần xử lý task | State của task bị giữ trong runtime/cache/pool | Số task hoàn thành nhưng còn tham chiếu, kích thước queue, allocator metrics |

Không thể quy lỗi một triệu chứng chỉ dựa trên việc “process đang chạy” hay “task đã xong”. Cần ghi rõ **đối tượng**, **mốc thời gian**, **giao thức kết thúc** và **nơi còn nắm giữ tài nguyên hoặc trạng thái**.

### Phân biệt kết thúc mềm và kết thúc cứng

**Kết thúc có kiểm soát (graceful shutdown)** tạo cơ hội để từ chối việc mới, chờ việc cũ, lưu trạng thái và đóng tài nguyên. Thành công phụ thuộc vào ứng dụng xử lý tín hiệu, timeout và khả năng của các phụ thuộc.

**Kết thúc cưỡng bức (forced termination)** có thể ngắt tiến trình mà không chạy logic cleanup của ứng dụng. Hệ điều hành thường thu hồi các tài nguyên trong phạm vi của process, nhưng **không hứa hẹn** gọi destructor, xử lý finally/finalizer, flush buffer người dùng hoặc hoàn tất giao dịch ở hệ ngoài. Với nền tảng mất điện hoặc kernel crash, phạm vi khôi phục còn khác nữa.

## 10. Cách thiết kế vòng đời và shutdown có kiểm soát

### Bảng phân công sở hữu

Trước khi viết mã hay cấu hình hệ thống, nên trả lời:

| Thành phần | Ai tạo? | Ai dùng? | Khi nào nên dừng? | Ai chịu trách nhiệm dọn? |
| --- | --- | --- | --- | --- |
| Runtime scheduler / event loop | Entry point hoặc host | Nhiều task | Sau khi không còn task cần được chạy | Chủ sở hữu runtime instance |
| Kết nối thuộc một lần xử lý | Handler/task hoặc thư viện | Task/yêu cầu cụ thể | Khi task hoàn tất/hủy hoặc hết hạn | Handler hoặc đối tượng quản lý kết nối |
| Pool dùng chung | Khởi tạo dịch vụ | Nhiều task | Sau khi task dùng pool đã dừng | Chủ sở hữu dịch vụ |
| Job trong queue | Producer | Worker có thể khác tiến trình | Theo trạng thái ack/TTL/chính sách queue | Hệ thống queue và logic xử lý |
| Dịch vụ ngoài | Host/bộ quản lý riêng | Nhiều tiến trình | Theo chính sách của riêng dịch vụ | Chủ sở hữu dịch vụ ngoài |

Một nguyên tắc thực hành là **thời gian sống của phụ thuộc phải đủ bao trùm lúc đối tượng sử dụng nó**. Nếu task A còn gửi qua pool B thì đóng B sớm có thể làm A lỗi. Nếu một job sẽ được chuyển cho worker khác, trạng thái cần thiết phải được lưu bên ngoài RAM của worker cũ.

### Mã giả shutdown

Đoạn sau chỉ minh họa trình tự, không thuộc cú pháp của một ngôn ngữ cụ thể:

```text
khi_nhận_yêu_cầu_dừng:
    đánh_dấu_ready = false
    ngừng_nhận_công_việc_mới()

    hạn_chót = thời_điểm_hiện_tại() + thời_gian_drain_tối_đa
    đợi_tác_vụ_đang_chạy_đến(hạn_chót)

    với_mỗi_tác_vụ_chưa_xong:
        yêu_cầu_hủy(tác_vụ)

    đợi_xác_nhận_hủy_trong_thời_gian_cho_phép()
    lưu_trạng_thái_cần_thiết()
    đóng_pool_và_tài_nguyên_theo_thứ_tự_phụ_thuộc()
    flush_nhật_ký_nếu_cơ_chế_cho_phép()
    đóng_runtime()
    báo_trạng_thái_thoát()
```

Những bước có thể đổi thứ tự khi yêu cầu thực tế khác: chẳng hạn cần ghi trạng thái bền vững **trước** khi xác nhận một job, hoặc còn phải giữ logger đến sau các bước đóng pool để ghi lỗi. Hạn chót cũng phải bao gồm đủ thời gian để hệ thống điều phối ngừng gửi yêu cầu mới; một số giao thức cần giai đoạn chuyển giao độc lập.

### Những điều cần đo

- **Process lifecycle:** thời gian khởi động, exit code, nguyên nhân bị dừng, số lần restart.
- **Task lifecycle:** số task đang chạy/chờ/hoàn thành/lỗi/hủy, thời gian nằm trong hàng đợi, deadline và số task chưa dọn.
- **Runtime service:** thời gian ready, độ dài hàng đợi, số kết nối, trạng thái event loop/worker pool/GC nếu có, thời gian đóng.
- **Phụ thuộc ngoài:** timeout, tỷ lệ lỗi, số job được xác nhận, trạng thái gửi lại và các tác động đã được lưu.
- **Shutdown:** lúc dừng nhận việc, số task được drain, số task bị hủy, thời gian thực tế và thời điểm tiến trình thoát.

Gắn **định danh tiến trình, runtime instance, task/job và yêu cầu** vào bằng chứng khi có thể. Một tên dịch vụ không đủ để phân biệt tiến trình cũ với tiến trình mới sau restart; một task ID trong RAM có thể không trùng ID bền vững của job.

## 11. Phương pháp phân tích một sự cố vòng đời

Giả sử quan sát “dịch vụ ngừng trả lời nhưng process vẫn còn”. Thay vì kết luận quá sớm, đi qua các câu hỏi:

1. **Đối tượng nào còn sống?** Process OS, runtime instance, worker thread, task hay dịch vụ ngoài?
2. **Đối tượng nào còn sẵn sàng?** Endpoint nhận yêu cầu, scheduler, pool kết nối hoặc nguồn dữ liệu?
3. **Công việc đang ở trạng thái gì?** Chờ queue, running, blocked, retrying, cancelling, completed hay failed?
4. **Ranh giới nào vừa thay đổi?** Shutdown được yêu cầu, phụ thuộc bên ngoài mất kết nối, runtime đóng, resource limit bị chạm?
5. **Trách nhiệm dọn thuộc về ai?** Task, chủ pool, process, supervisor hay dịch vụ khác?
6. **Đã có bằng chứng cho nguyên nhân chưa?** Timeline, trace, mã lỗi gốc, queue depth, thread state, chính sách restart/ack.

Một timeline có thể hỗ trợ phân biệt:

```text
T0  Process P tạo thành công
T1  Runtime R báo ready
T2  Task A nhận yêu cầu; Task B chờ kết nối
T3  Pool kết nối cạn, task mới xếp hàng
T4  Process P vẫn alive, readiness chuyển false
T5  Host yêu cầu shutdown
T6  Task A kết thúc; Task B vượt deadline và bị yêu cầu hủy
T7  Pool đóng; Runtime R đóng; P thoát
T8  Supervisor có thể tạo Process P2 với trạng thái RAM mới
```

Đây là **tình huống giả định**. Nếu log chỉ có T0 và T4, chưa đủ kết luận rằng pool là nguyên nhân; cần quan sát task và số kết nối ở khoảng T2–T3. Nếu có restart ở T8, đừng quy các task của P2 là những task cũ của P trừ khi chúng được tái tạo từ trạng thái bền vững.

## 12. Những ngộ nhận cần tránh

| Nhận định | Diễn giải đúng |
| --- | --- |
| “Một chương trình chỉ có một tiến trình và một task.” | Chương trình có thể dùng nhiều tiến trình, nhiều thread/task, hoặc không có tiến trình OS như trong bare metal. |
| “Task và thread là cùng một thứ.” | Tùy hệ thống, task có thể là thread OS, coroutine, job hay đơn vị logic khác. |
| “Process còn sống nghĩa là dịch vụ ready.” | Tiến trình có thể đang khởi tạo, bận, bị kẹt hoặc đang dừng nhận yêu cầu. |
| “Một task hoàn thành thì process thoát.” | Tiến trình có thể xử lý nhiều task và tiếp tục tồn tại sau khi một task kết thúc. |
| “Process thoát thì mọi job đã giao đều biến mất.” | Job bền vững hoặc thao tác ở hệ ngoài có thể còn tồn tại và được xử lý tiếp. |
| “Yêu cầu hủy task đồng nghĩa task đã dừng.” | Hủy thường cần cơ chế hợp tác, điểm kiểm tra và dọn dẹp; có thể thất bại hoặc chậm. |
| “Graceful shutdown luôn chạy khi process dừng.” | Kết thúc cưỡng bức, crash hoặc mất điện có thể bỏ qua toàn bộ cleanup. |
| “Khởi động lại process là tiếp tục đúng trạng thái trước đó.” | Process mới có bộ nhớ mới; muốn phục hồi phải có cơ chế lưu và nạp trạng thái. |
| “Dịch vụ runtime luôn là daemon độc lập.” | Nó có thể là thư viện, engine, thread, OS API hoặc dịch vụ ngoài. |
| “Có runtime thì chắc chắn có GC, VM hoặc JIT.” | Đây là những lựa chọn kiến trúc tùy chọn, không định nghĩa vòng đời chung của mọi chương trình. |
| “Shutdown xong là mọi side effect đã hoàn tác.” | Những tác động ngoài tiến trình cần quy tắc xác nhận, hoàn tác hoặc đền bù riêng. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Một server có một tiến trình P, 50 task xử lý yêu cầu và một pool kết nối dùng chung. Một task hoàn thành. Thành phần nào bắt buộc phải kết thúc cùng task?

**Gợi ý trả lời:** Không nhất thiết process hoặc pool. Những tài nguyên chỉ thuộc task nên được giải phóng theo quy tắc của nó; tiến trình, pool và task khác có thể tiếp tục.

**Câu 2.** Worker nhận job từ queue, đã gửi email rồi bị crash trước khi báo hoàn thành. Worker mới nhận lại cùng job. Nguy cơ gì xảy ra?

**Gợi ý trả lời:** Tác động gửi email có thể bị lặp lại. Cần phân tích cơ chế giao lại và xác nhận job, idempotency/khử trùng lặp hoặc cách quản lý side effect phù hợp; không thể dựa vào restart process để bảo đảm chỉ gửi một lần.

**Câu 3.** Một task đang chờ mạng được gửi tín hiệu hủy. Vì sao không thể kết luận nó đã dừng ngay?

**Gợi ý trả lời:** Tác vụ phải có cơ chế nhận hủy và rời trạng thái chờ; có thể còn cleanup hoặc thao tác ngoài đã được gửi. Thời điểm hủy hoàn tất phụ thuộc runtime, API I/O và hợp đồng task.

**Câu 4.** Một process còn hoạt động nhưng health endpoint báo not ready. Đó có phải mâu thuẫn không?

**Gợi ý trả lời:** Không. Process alive chỉ nói rằng thực thể OS còn tồn tại; readiness nói có nên chuyển việc mới vào không. Dịch vụ có thể đang warm-up, mất phụ thuộc, quá tải hoặc shutdown.

**Câu 5.** Vì sao nên ngừng nhận yêu cầu mới trước khi đợi các task cũ trong quá trình shutdown?

**Gợi ý trả lời:** Nếu task mới tiếp tục đến, lượng việc cần đợi có thể không giảm, khiến shutdown không có điểm kết thúc. Thường cần giới hạn thời gian drain và chính sách xử lý task còn dang dở.

**Câu 6.** Một thiết bị không có hệ điều hành chạy vòng lặp điều khiển sau reset. Có thể áp dụng nguyên xi vòng đời process OS cho thiết bị này không?

**Gợi ý trả lời:** Không. Cần mô tả các trạng thái thật như boot, chạy vòng lặp, xử lý ngắt, ngủ và reboot; không tự đặt process/PID nếu môi trường không có.

**Câu 7.** Bộ giám sát khởi động lại tiến trình P sau lỗi. Job đang xử lý được tiếp tục hay không phụ thuộc vào đâu?

**Gợi ý trả lời:** Phụ thuộc job có được lưu bền vững, cơ chế lease/ack/retry, logic phục hồi và các hiệu ứng đã thực hiện. Bộ giám sát chỉ tạo process mới; nó không tự khôi phục stack hay bộ nhớ của P.

**Câu 8.** Một chương trình đóng logger trước khi đóng runtime scheduler, sau đó mất log từ task còn chạy. Điểm sai có thể nằm ở đâu?

**Gợi ý trả lời:** Thứ tự đóng phụ thuộc: task còn phụ thuộc vào logger trong khi logger đã kết thúc vòng đời. Cần đợi/hủy task liên quan và flush/đóng logger ở thời điểm thích hợp theo hợp đồng của hệ thống.

## 14. Ghi nhớ

**Tiến trình** là ngữ cảnh và ranh giới tài nguyên của một chương trình khi nền tảng có process; **tác vụ** là đơn vị công việc có vòng đời chạy, chờ, hoàn thành, lỗi hoặc hủy; **dịch vụ runtime** cung cấp các khả năng để chúng hoạt động, có thể nằm trong cùng tiến trình hoặc độc lập. Các vòng đời **liên quan nhưng không trùng nhau**: task có thể kết thúc trước process, dịch vụ có thể phục vụ nhiều task, job hoặc side effect có thể còn tồn tại sau khi worker thoát.

Muốn khởi động và shutdown an toàn, phải làm rõ **ai tạo, ai sử dụng, ai sở hữu, ai dọn và ai có thể khởi động lại** từng thành phần. Đừng lấy một dấu hiệu “process sống”, “task xong” hay “service chạy” để suy ra trạng thái của toàn hệ thống. Luôn đối chiếu với hợp đồng thực thi và bằng chứng tại những ranh giới thời gian sống thực tế.
