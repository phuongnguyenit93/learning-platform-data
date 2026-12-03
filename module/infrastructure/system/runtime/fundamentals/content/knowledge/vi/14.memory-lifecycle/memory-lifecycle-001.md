# Thời gian sống của dữ liệu và phạm vi có thể truy cập

## Mục tiêu học tập

Trong chương **Vòng đời bộ nhớ** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt **thời gian sống (lifetime)** của dữ liệu với phạm vi tên gọi (scope), khả năng nhìn thấy (visibility) và khả năng truy cập (accessibility).
2. Mô tả các giai đoạn dữ liệu được tạo, khởi tạo, sử dụng, ngừng hợp lệ và vùng nhớ được thu hồi/tái sử dụng.
3. Nhận diện những kiểu thời gian sống phổ biến: theo lời gọi, theo tác vụ/luồng, theo tiến trình, theo runtime và theo lưu trữ bền vững.
4. Hiểu vai trò của ownership, reference, handle và cơ chế thu hồi bộ nhớ.
5. Phân tích lỗi truy cập dữ liệu hết hạn, rò rỉ bộ nhớ, giữ dữ liệu quá lâu và truy cập đồng thời không an toàn.
6. Thiết kế ranh giới sở hữu và thời gian sống phù hợp để dữ liệu được truy cập khi còn hợp lệ, đồng thời được giải phóng khi không còn cần.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các thuật ngữ stack, heap, garbage collection, ownership hay reference được dùng để mô tả những cơ chế phổ biến; không giả định mọi runtime đều có đủ các thành phần đó hoặc dùng cùng một mô hình quản lý bộ nhớ.

## 1. Vì sao phải quan tâm thời gian sống của dữ liệu?

Một chương trình không chỉ cần biết dữ liệu nằm ở đâu, mà còn cần biết **dữ liệu tồn tại đến khi nào và ai được phép sử dụng nó**. Một địa chỉ có thể vẫn nằm trong vùng nhớ đã cấp phát nhưng dữ liệu ở đó đã hết thời gian sống; ngược lại, một giá trị có thể tiếp tục tồn tại trong bộ nhớ sau khi tên biến ban đầu không còn nhìn thấy được.

Ví dụ:

- Một biến tạm chỉ cần trong lúc xử lý một yêu cầu.
- Một cấu hình cần tồn tại suốt thời gian tiến trình hoạt động.
- Một cache có thể tồn tại lâu hơn một request nhưng phải được xóa khi hết hạn.
- Một dữ liệu được chia sẻ giữa nhiều luồng cần còn hợp lệ cho đến khi mọi bên ngừng truy cập.
- Một kết quả cần sống qua lần khởi động lại phải được lưu trong tệp hoặc cơ sở dữ liệu, không thể chỉ giữ trong RAM.

Nếu thời gian sống không được xác định rõ, chương trình có thể gặp các vấn đề:

- **Use-after-free:** truy cập dữ liệu sau khi vùng nhớ hoặc đối tượng đã bị thu hồi.
- **Dangling reference/pointer:** còn giữ tham chiếu tới đối tượng không còn hợp lệ.
- **Memory leak:** dữ liệu không còn cần thiết nhưng vùng nhớ không được thu hồi.
- **Premature release:** giải phóng dữ liệu khi vẫn còn tác vụ sử dụng.
- **Unbounded retention:** giữ dữ liệu hợp lệ quá lâu khiến bộ nhớ tăng dần.
- **Race condition:** nhiều tác vụ cùng truy cập hoặc thay đổi dữ liệu mà không có quy tắc đồng bộ phù hợp.

Muốn phân tích đúng, cần tách bốn câu hỏi: **dữ liệu có tồn tại không, tên của nó có nhìn thấy không, bên gọi có thể truy cập không, và quyền truy cập đó còn hợp lệ không?**

## 2. Bốn khái niệm thường bị nhầm lẫn

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Lifetime — thời gian sống** | Dữ liệu/đối tượng tồn tại hợp lệ trong khoảng thời gian nào? | Một đối tượng được tạo khi mở phiên và hết hạn khi đóng phiên |
| **Scope — phạm vi tên** | Từ vị trí nào trong mã hoặc cấu trúc chương trình có thể tham chiếu tên này? | Tên cục bộ chỉ được dùng trong một khối xử lý |
| **Visibility — khả năng nhìn thấy** | Thành phần nào có thể quan sát tên, ký hiệu hoặc dữ liệu theo quy tắc truy cập? | Một trường dữ liệu chỉ được công khai trong module |
| **Accessibility — khả năng truy cập** | Một bên có cơ chế và quyền hợp lệ để đọc/ghi dữ liệu không? | Một task có handle hợp lệ và được phép đọc buffer |

Các khái niệm có liên quan nhưng không thay thế nhau.

### Ví dụ: tên biến hết phạm vi nhưng dữ liệu còn tồn tại

~~~text
hàm xử_lý():
    tạo dữ_liệu D
    lưu một tham_chiếu_hợp_lệ_tới D vào vùng sở_hữu_dài_hạn
    kết_thúc hàm
~~~

Tên cục bộ D có thể không còn nằm trong scope sau khi hàm kết thúc. Tuy nhiên, nếu cơ chế quản lý bộ nhớ cho phép đối tượng tiếp tục tồn tại và tham chiếu được giữ hợp lệ, dữ liệu vẫn có thể được truy cập qua đường tham chiếu khác.

Ngược lại, một tên toàn cục có thể luôn nhìn thấy trong mã, nhưng đối tượng mà nó trỏ tới có thể đã bị giải phóng hoặc chưa được khởi tạo đúng. **Tên còn nhìn thấy không bảo đảm dữ liệu còn hợp lệ.**

### Ví dụ: vùng nhớ còn đó nhưng đối tượng đã hết hạn

Một bộ cấp phát có thể thu hồi một khối nhớ và chưa ghi đè byte cũ ngay lập tức. Địa chỉ cũ vẫn có thể đọc được ở mức phần cứng, nhưng chương trình không còn quyền sử dụng đối tượng cũ theo hợp đồng của runtime. Một lần đọc tình cờ thấy giá trị cũ **không chứng minh tham chiếu còn hợp lệ**.

## 3. Vòng đời tổng quát của dữ liệu

Một mô hình khái niệm thường dùng:

~~~mermaid
stateDiagram-v2
    [*] --> ChuaTonTai
    ChuaTonTai --> DangCapPhat: yêu cầu vùng lưu trữ
    DangCapPhat --> DaCapPhat: có vùng nhớ
    DaCapPhat --> DaKhoiTao: thiết lập giá trị/trạng thái hợp lệ
    DaKhoiTao --> DangSuDung: đọc/ghi theo hợp đồng
    DangSuDung --> HetCanDung: công việc/phiên kết thúc
    HetCanDung --> ChoThuHoi: không còn bên sử dụng
    ChoThuHoi --> DaThuHoi: bộ quản lý thu hồi vùng nhớ
    DaThuHoi --> TaiSuDung: bộ cấp phát tái sử dụng vùng
    TaiSuDung --> DangCapPhat
~~~

Sơ đồ mô tả **vòng đời khái niệm**, không phải chuỗi bắt buộc của mọi runtime. Một số hệ thống cấp phát và khởi tạo trong cùng thao tác; một số vùng có thời gian sống cố định; GC có thể thu hồi sau một khoảng trễ; một arena có thể thu hồi cả vùng cùng lúc.

Các mốc quan trọng:

1. **Cấp phát (allocation):** dành vùng lưu trữ hoặc tài nguyên cho mục đích nào đó.
2. **Khởi tạo (initialization):** thiết lập giá trị và trạng thái để đối tượng có thể được sử dụng hợp lệ.
3. **Sử dụng (use):** đọc, ghi, truyền hoặc chia sẻ dữ liệu trong phạm vi được cho phép.
4. **Kết thúc thời gian sống (end of lifetime):** đối tượng không còn được sử dụng như đối tượng hợp lệ theo hợp đồng của hệ thống.
5. **Thu hồi (reclamation):** bộ quản lý trả vùng nhớ/tài nguyên về trạng thái có thể cấp phát lại.
6. **Tái sử dụng (reuse):** vùng nhớ có thể được cấp cho đối tượng khác.

**Lifetime kết thúc và vùng nhớ được thu hồi không nhất thiết xảy ra cùng thời điểm.** Một đối tượng có thể đã hết hạn logic nhưng bộ quản lý chưa thu hồi vùng nhớ; ngược lại, khi vùng đã được thu hồi, tham chiếu cũ không còn hợp lệ dù byte cũ chưa bị ghi đè.

## 4. Những phạm vi thời gian sống phổ biến

Các hệ thống thường tổ chức dữ liệu theo khoảng thời gian mà nó cần tồn tại:

| Phạm vi | Dữ liệu tồn tại trong khoảng nào? | Ví dụ |
| --- | --- | --- |
| **Theo biểu thức/thao tác** | Trong lúc thực hiện một phép xử lý ngắn | Giá trị trung gian, buffer tạm |
| **Theo lời gọi / stack frame** | Từ khi một lần gọi bắt đầu đến khi lần gọi đó kết thúc, nếu cơ chế triển khai dùng vùng lưu trữ theo lời gọi | Biến cục bộ, trạng thái tính toán |
| **Theo task/request** | Từ khi nhận công việc đến khi công việc hoàn tất hoặc bị hủy | Context của một yêu cầu, buffer xử lý |
| **Theo thread** | Gắn với vòng đời hoặc trạng thái riêng của một luồng | Thread-local state |
| **Theo phiên/session** | Từ khi phiên được tạo đến khi đóng hoặc hết hạn | Trạng thái người dùng, dữ liệu giao dịch |
| **Theo module/runtime instance** | Từ khi module/runtime được khởi tạo đến khi đóng hoặc unload | Cache dùng chung, cấu trúc điều phối |
| **Theo tiến trình** | Trong thời gian tiến trình tồn tại | Cấu hình, trạng thái toàn tiến trình |
| **Theo hệ thống/lưu trữ bền vững** | Qua nhiều lần chạy, có thể qua restart | Tệp, cơ sở dữ liệu, dữ liệu trên thiết bị |

Đây là các phạm vi thiết kế, không phải một danh sách kiểu dữ liệu chuẩn. Một đối tượng có thể được tạo trong task nhưng được chuyển quyền sở hữu sang session; dữ liệu của một tiến trình có thể được ghi xuống tệp để tồn tại lâu hơn process.

### Stack và heap chỉ là cách triển khai thường gặp

Hai thuật ngữ phổ biến:

- **Stack:** vùng lưu trữ thường được dùng cho thông tin gọi hàm, trạng thái thực thi và một số dữ liệu có thời gian sống gắn với lần gọi.
- **Heap:** vùng lưu trữ thường được dùng cho dữ liệu được cấp phát động và có thời gian sống không nhất thiết trùng với một lần gọi hàm.

Không nên đồng nhất:

- Biến cục bộ với stack trong mọi trường hợp; compiler/runtime có thể đặt giá trị trong thanh ghi, tối ưu bỏ hẳn hoặc lưu theo cách khác.
- Dữ liệu heap với dữ liệu sống mãi đến khi process thoát; heap có thể được thu hồi bằng free, GC, reference counting, arena hoặc cơ chế khác.
- Stack với một phạm vi logic; dữ liệu có thể thoát khỏi phạm vi hàm nếu được sao chép, chuyển quyền sở hữu hoặc lưu trong một vùng khác.

Điều quan trọng là **hợp đồng lifetime**, không phải tên vùng vật lý nơi dữ liệu được lưu.

## 5. Scope không quyết định duy nhất lifetime

Scope thường mô tả nơi tên hoặc binding có thể được tham chiếu. Lifetime mô tả thời gian dữ liệu/đối tượng tồn tại hợp lệ. Có nhiều kiểu quan hệ:

| Tình huống | Scope | Lifetime |
| --- | --- | --- |
| Biến cục bộ thông thường gắn với một lần gọi | Hẹp trong hàm/khối | Thường kết thúc cùng lần gọi hoặc theo quy tắc của runtime |
| Đối tượng được tạo trong hàm rồi chuyển quyền sở hữu ra ngoài | Tên tạo ban đầu hẹp | Đối tượng có thể sống lâu hơn hàm |
| Dữ liệu toàn cục hoặc module-level | Tên có thể nhìn thấy ở nhiều nơi | Thường sống theo module/process, nhưng có thể được reset hoặc unload |
| Một handle chỉ tồn tại trong một block | Scope của tên hẹp | Tài nguyên được handle đại diện có thể tồn tại lâu hơn nếu handle được sao chép/ủy quyền |
| Dữ liệu trong tệp | Không có scope biến trong chương trình | Có thể tồn tại sau khi process và máy tắt, tùy lưu trữ |

Ví dụ, một hàm tạo một buffer và trả handle cho bên gọi:

~~~text
hàm tạo_buffer():
    buffer = cấp_phát_vùng_nhớ()
    khởi_tạo(buffer)
    trả_về handle(buffer)

hàm xử_lý():
    h = tạo_buffer()
    dùng(h)
    chuyển_handle_cho_bên_sở_hữu_mới(h)
~~~

Sau khi hàm tạo_buffer kết thúc, tên cục bộ buffer không còn trong scope. Nhưng nếu handle được chuyển giao đúng quy tắc, vùng dữ liệu có thể vẫn còn lifetime hợp lệ. Nếu handle chỉ là một con trỏ mượn không có quyền kéo dài lifetime, việc giữ nó có thể trở thành lỗi.

## 6. Khởi tạo và tính hợp lệ của dữ liệu

Được cấp phát vùng nhớ không có nghĩa nội dung đã sẵn sàng để đọc. Một vùng nhớ có thể:

- Chưa có giá trị được khởi tạo.
- Đã được đặt về 0 hoặc giá trị mặc định theo hợp đồng.
- Được khởi tạo một phần.
- Đang ở trạng thái khởi tạo dở.
- Đã khởi tạo hoàn chỉnh và có thể sử dụng.
- Đã bị đóng hoặc hết hạn.

Một trạng thái đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: bắt đầu thiết lập
    Initializing --> Ready: kiểm tra thành công
    Initializing --> Failed: có lỗi
    Failed --> Initializing: retry có kiểm soát
    Ready --> Expired: kết thúc lifetime
    Expired --> Reclaimed: thu hồi vùng lưu trữ
~~~

Nếu nhiều tác vụ có thể quan sát đối tượng trong khi khởi tạo, phải ngăn việc đọc trạng thái dở dang. Có thể chỉ công bố tham chiếu sau khi khởi tạo hoàn tất, hoặc dùng cơ chế đồng bộ và trạng thái rõ ràng.

**Giá trị mặc định bằng 0 không đồng nghĩa đối tượng đã hợp lệ về mặt nghiệp vụ.** Một cấu trúc kết nối có các trường đều bằng 0 vẫn chưa chắc đã kết nối; một record có vùng nhớ đầy đủ nhưng chưa kiểm tra phiên bản/độ dài vẫn chưa thể sử dụng an toàn.

## 7. Ownership: ai chịu trách nhiệm giữ và kết thúc lifetime?

**Ownership (quyền sở hữu)** trả lời ai chịu trách nhiệm đảm bảo dữ liệu/tài nguyên còn hợp lệ trong lúc cần, và ai chịu trách nhiệm kết thúc lifetime hoặc thu hồi nó.

Một số mô hình thường gặp:

| Mô hình | Trách nhiệm lifetime | Điểm cần chú ý |
| --- | --- | --- |
| **Single owner** | Một thành phần có quyền sở hữu rõ và chịu trách nhiệm đóng/giải phóng | Đơn giản, dễ theo dõi; cần quy định chuyển giao |
| **Shared ownership** | Nhiều bên cùng giữ quyền sở hữu; thu hồi khi không còn owner theo quy tắc | Dễ giữ dữ liệu lâu ngoài dự kiến; có thể tạo chu kỳ tham chiếu |
| **Borrowed reference** | Bên dùng mượn quyền truy cập nhưng không được tự kết thúc lifetime của dữ liệu | Owner phải sống đủ lâu hơn mọi lần mượn |
| **Arena/region ownership** | Một vùng hoặc nhóm đối tượng được thu hồi cùng lúc | Hiệu quả khi lifetime cùng nhóm; khó nếu có đối tượng cần sống lâu hơn |
| **Runtime-managed / GC** | Runtime xác định đối tượng còn reachable hay không và thu hồi theo chính sách | Không cần giải phóng từng đối tượng thủ công, nhưng vẫn có thể giữ dữ liệu quá lâu |
| **External owner** | Hệ điều hành, dịch vụ, thiết bị hoặc kho dữ liệu quản lý tài nguyên | Ứng dụng phải tuân thủ API đóng/giải phóng và lỗi của hệ ngoài |

Ownership không nhất thiết là một tính năng cú pháp. Một hệ thống có thể thực hiện ownership bằng quy ước API, handle, reference counting, object registry hoặc thiết kế module.

### Lifetime của owner phải bao trùm thời gian sử dụng

Một quy tắc an toàn:

> Bên sử dụng dữ liệu không được tiếp tục truy cập sau khi owner kết thúc lifetime hoặc thu hồi tài nguyên.

Nếu task A mượn buffer của request R, thì R phải còn sống trong suốt thời gian A sử dụng buffer. Nếu A được chạy bất đồng bộ sau khi handler kết thúc, cần chuyển quyền sở hữu, sao chép dữ liệu hoặc dùng một cơ chế đảm bảo lifetime dài hơn.

## 8. Các cách quản lý và thu hồi bộ nhớ

Không có một cơ chế thu hồi duy nhất cho mọi runtime.

| Cơ chế | Cách hoạt động | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **Manual allocation/release** | Thành phần yêu cầu cấp phát và gọi giải phóng rõ ràng | Kiểm soát thời điểm, có thể phù hợp hệ thống giới hạn tài nguyên | Quên giải phóng, giải phóng hai lần, giải phóng quá sớm |
| **Garbage collection** | Runtime theo dõi reachability từ các root và thu hồi đối tượng không còn reachable | Giảm nhiều lỗi giải phóng thủ công | Pause/CPU/memory overhead; dữ liệu vẫn bị giữ nếu còn reachable |
| **Reference counting** | Theo dõi số lượng owner/reference; thu hồi khi số đếm về 0 | Lifetime có thể được kết thúc tương đối sớm và dễ dự đoán | Chu kỳ tham chiếu, chi phí cập nhật bộ đếm, cạnh tranh đa luồng |
| **Ownership/borrowing discipline** | Quy tắc thiết kế hoặc hệ thống kiểu giới hạn ai sở hữu và mượn dữ liệu | Có thể phát hiện lỗi lifetime sớm | Cần thiết kế/chuyển giao rõ; có thể tăng độ phức tạp mô hình |
| **Arena/region allocator** | Cấp phát nhiều đối tượng trong một vùng, thu hồi cả vùng | Cấp phát nhanh, thu hồi theo nhóm | Đối tượng sống lâu hơn vùng không được giữ tham chiếu hợp lệ |
| **Pool allocator** | Tái sử dụng các khối có kích thước/loại phù hợp | Giảm chi phí cấp phát lặp | Cần quản lý trạng thái block, double return và giới hạn pool |

### Reachability và garbage collection

Trong runtime có GC kiểu tracing, một đối tượng thường được xem là còn cần thiết nếu có thể đi tới nó từ các **root** như stack đang hoạt động, thanh ghi được runtime nhận diện, biến toàn cục hoặc handle được đăng ký. GC có thể thu hồi đối tượng không còn reachable.

Điều đó không đồng nghĩa GC biết dữ liệu còn hữu ích về mặt nghiệp vụ. Ví dụ, một cache vẫn giữ mọi đối tượng trong map toàn cục thì chúng vẫn reachable, dù không còn request nào cần. Đây là **retention** hoặc rò rỉ logic; GC không thể tự đoán rằng ứng dụng muốn xóa cache.

### Reference counting và chu kỳ

Nếu A giữ tham chiếu tới B và B giữ tham chiếu tới A, cả hai có thể giữ bộ đếm tham chiếu của nhau lớn hơn 0 dù không còn bên ngoài nào cần chúng. Hệ thống reference counting thuần túy có thể không thu hồi chu kỳ đó. Một số runtime kết hợp cycle collector, weak reference hoặc quy tắc ownership để giải quyết.

## 9. Tham chiếu, handle và con trỏ không phải lifetime

Một **reference**, **pointer** hoặc **handle** là cách định vị hoặc truy cập một đối tượng/tài nguyên. Nó không tự động chứng minh đối tượng còn sống.

| Cơ chế | Điều nó cung cấp | Điều không tự bảo đảm |
| --- | --- | --- |
| **Raw pointer/address** | Địa chỉ vùng nhớ | Đối tượng còn tồn tại, quyền truy cập hợp lệ, không bị tái sử dụng |
| **Reference có kiểm soát** | Cách truy cập theo quy tắc runtime/ngôn ngữ | Mọi tài nguyên ngoài bộ nhớ đã được đóng đúng lúc |
| **Handle/ID** | Định danh gián tiếp để hệ thống tra cứu tài nguyên | Handle không stale hoặc ID không bị tái sử dụng nếu thiếu generation/check |
| **Weak reference** | Quan sát đối tượng mà không giữ nó sống theo cơ chế shared ownership/GC tương ứng | Đối tượng vẫn tồn tại tại thời điểm sử dụng; phải kiểm tra/nâng cấp thành strong reference |
| **Borrowed view/slice** | Truy cập một phần dữ liệu thuộc owner khác | Owner sống đủ lâu hoặc buffer không bị thay đổi/di chuyển |

### Dangling reference

Một tham chiếu trở thành **dangling** khi đối tượng đã hết lifetime hoặc vùng nhớ đã bị thu hồi/tái sử dụng nhưng tham chiếu vẫn được giữ. Việc dereference có thể gây crash, đọc dữ liệu không liên quan hoặc làm hỏng trạng thái chương trình.

### Handle reuse và generation

Một hệ thống quản lý đối tượng bằng ID có thể tái sử dụng ID sau khi tài nguyên cũ bị đóng. Nếu một bên giữ ID cũ và ID đó được cấp cho tài nguyên mới, truy cập nhầm tài nguyên có thể xảy ra. Một cách giảm rủi ro là dùng **generation counter**: handle chứa cả slot và generation; khi slot được tái sử dụng, generation tăng để handle cũ bị nhận diện là stale.

## 10. Những lỗi lifetime thường gặp

| Lỗi | Mô tả | Hậu quả có thể có |
| --- | --- | --- |
| **Use-after-free** | Truy cập đối tượng sau khi đã giải phóng | Crash, đọc/ghi nhầm vùng nhớ, lỗ hổng bảo mật |
| **Dangling pointer/reference** | Tham chiếu vẫn còn nhưng đối tượng không còn hợp lệ | Hành vi không xác định hoặc lỗi truy cập tùy nền tảng |
| **Double free / double release** | Thu hồi cùng tài nguyên nhiều lần | Hỏng allocator, crash hoặc làm hỏng tài nguyên khác |
| **Memory leak** | Vùng nhớ không còn hữu ích nhưng không được thu hồi | Bộ nhớ tăng, cuối cùng cạn tài nguyên |
| **Retention leak** | Đối tượng vẫn reachable qua cache/list/registry dù không còn cần | GC không thu hồi; bộ nhớ tăng dần |
| **Premature release** | Owner đóng dữ liệu khi bên khác còn sử dụng | Race, crash, kết quả sai |
| **Uninitialized read** | Đọc dữ liệu trước khi thiết lập giá trị hợp lệ | Kết quả không xác định, lộ dữ liệu cũ hoặc lỗi logic |
| **Stale handle** | Handle trỏ tới tài nguyên đã đóng hoặc slot đã được tái sử dụng | Tác động nhầm tài nguyên |
| **Data race** | Nhiều tác vụ truy cập cùng dữ liệu có ghi mà thiếu đồng bộ cần thiết | Kết quả không nhất quán, lỗi khó tái hiện |

### Ví dụ use-after-free

~~~text
buffer = cấp_phát()
khởi_tạo(buffer)
giải_phóng(buffer)
đọc(buffer)  // sai: lifetime đã kết thúc
~~~

Địa chỉ buffer vẫn có thể còn trong biến, nhưng giá trị địa chỉ đó không còn quyền truy cập đối tượng cũ. Gán nó thành null sau khi giải phóng có thể giúp tránh một số lần dùng nhầm qua chính biến đó, nhưng không sửa được các alias khác đã giữ địa chỉ cũ.

### Ví dụ premature release với công việc bất đồng bộ

~~~text
xử_lý_request(request):
    buffer = đọc_dữ_liệu(request)
    gửi_task_nền(buffer)
    kết_thúc_request()
    giải_phóng(buffer)

task_nền(buffer):
    xử_lý(buffer)  // có thể truy cập sau khi buffer bị giải phóng
~~~

Lỗi nằm ở việc task nền mượn buffer nhưng không có bảo đảm lifetime sau khi request kết thúc. Các cách sửa tùy hệ thống:

- Sao chép dữ liệu cần thiết cho task nền.
- Chuyển quyền sở hữu buffer cho task nền.
- Dùng shared ownership hoặc handle có lifetime rõ.
- Đợi task hoàn tất trước khi giải phóng, nếu phù hợp với yêu cầu.

## 11. Lifetime trong môi trường đa luồng

Trong hệ thống đa luồng, dữ liệu có thể được nhiều task truy cập cùng lúc. Hai vấn đề phải được xử lý riêng:

1. **Lifetime safety:** đối tượng có còn tồn tại trong toàn bộ thời gian sử dụng không?
2. **Concurrency safety:** việc đọc/ghi đồng thời có tuân thủ quy tắc đồng bộ và nhất quán không?

Giữ đối tượng sống đủ lâu không tự động ngăn data race. Có khóa nhưng giải phóng đối tượng khi một thread khác vẫn đang dùng cũng không an toàn.

~~~mermaid
flowchart TD
    A["Owner tạo dữ liệu D"] --> B["Công bố D cho Thread 1 và Thread 2"]
    B --> C["Thread 1 đọc/ghi D"]
    B --> E["Thread 2 đọc/ghi D"]
    C --> F["Cả hai xác nhận ngừng sử dụng"]
    E --> F
    F --> G["Owner thu hồi D"]
~~~

Sơ đồ cho thấy thứ tự lifetime mong muốn: owner chỉ thu hồi sau khi các bên sử dụng đã kết thúc. Trong thực tế, hệ thống cần một giao thức để biết thời điểm đó, ví dụ join thread, reference count, lock, barrier, task completion hoặc epoch-based reclamation.

### Các cơ chế phối hợp thường gặp

- **Join/wait:** đợi thread hoặc task hoàn tất trước khi thu hồi dữ liệu nó dùng.
- **Reference counting:** mỗi bên giữ một ownership reference; thu hồi khi không còn owner theo quy tắc.
- **Lock/mutex:** bảo vệ truy cập và có thể bảo vệ cả thao tác kiểm tra handle rồi sử dụng; phải tránh trả con trỏ ra ngoài vùng khóa nếu lifetime không được giữ.
- **Read-copy-update (RCU)/epoch:** trì hoãn thu hồi đến khi không còn reader thuộc giai đoạn cũ.
- **Hazard pointer:** reader công bố đối tượng đang sử dụng để bên thu hồi biết chưa thể giải phóng.
- **Message passing:** chuyển bản sao hoặc quyền sở hữu qua thông điệp thay vì chia sẻ mutable state.

Các cơ chế này có chi phí và giới hạn khác nhau. Không nên chọn chỉ theo tên kỹ thuật; hãy xét workload, số reader/writer, yêu cầu latency và khả năng phục hồi.

## 12. Lifetime của dữ liệu trong tiến trình và ngoài tiến trình

Không phải dữ liệu nào cũng nằm trong RAM của một process:

| Nơi lưu trữ | Lifetime điển hình | Cách truy cập |
| --- | --- | --- |
| Stack/heap của tiến trình | Gắn với các quy tắc của thread, owner, runtime hoặc process | Địa chỉ ảo trong process |
| Shared memory/file mapping | Có thể được nhiều process ánh xạ; object tồn tại theo vùng chia sẻ/tệp và cơ chế OS | Mapping address/offset và giao thức đồng bộ |
| Tệp trên hệ thống tệp | Có thể tồn tại sau khi process kết thúc | File handle/path và quyền truy cập |
| Cơ sở dữ liệu | Theo transaction, record và chính sách lưu trữ | Query/API/connection |
| Dịch vụ bên ngoài | Theo vòng đời và trạng thái của dịch vụ đó | Network/API/identifier |
| Thiết bị/firmware storage | Theo cơ chế lưu trữ và nguồn điện của thiết bị | Driver, register, protocol hoặc API riêng |

**Lifetime trong RAM không đồng nghĩa lifetime của thông tin.** Khi process thoát, OS có thể thu hồi vùng nhớ riêng của process, nhưng dữ liệu đã ghi vào tệp hoặc gửi thành công tới dịch vụ ngoài có thể vẫn tồn tại. Ngược lại, việc một process giữ bản sao trong RAM không bảo đảm dữ liệu sẽ tồn tại qua restart.

### Shared memory không tự có lifetime toàn hệ thống

Một vùng shared memory có thể được ánh xạ bởi nhiều tiến trình, nhưng cần biết:

- Ai tạo và ai được quyền xóa đối tượng chia sẻ?
- Điều kiện nào cho biết không còn process sử dụng?
- Nếu process tạo vùng bị crash, ai dọn dẹp?
- Cấu trúc dữ liệu có phiên bản và quy tắc phục hồi không?
- Các handle hoặc offset có còn hợp lệ sau khi mapping lại không?

Nếu không có giao thức sở hữu, vùng chia sẻ có thể bị xóa quá sớm hoặc tồn tại mãi sau khi không còn người dùng.

## 13. Resource lifetime khác memory lifetime

Một đối tượng trong bộ nhớ có thể đại diện cho tài nguyên bên ngoài: file handle, socket, khóa hệ thống, GPU buffer, thiết bị, transaction hoặc kết nối. Thu hồi bộ nhớ của đối tượng không phải lúc nào cũng đồng nghĩa tài nguyên ngoài được đóng đúng cách.

Ví dụ:

- Bộ nhớ của wrapper socket được GC thu hồi nhưng socket cần được đóng theo API.
- Một file handle còn mở dù đối tượng chứa nó không còn được dùng.
- Một GPU buffer có vòng đời và cơ chế đồng bộ riêng.
- Một transaction cần commit/rollback trước khi kết thúc.

Các mô hình như **RAII**, scope guard, defer, using hoặc try/finally là những cách thường dùng để gắn việc đóng tài nguyên với một ranh giới lifetime. Tên và ngữ nghĩa cụ thể phụ thuộc ngôn ngữ/runtime.

Một nguyên tắc hữu ích: **quản lý lifetime của tài nguyên ngoài một cách tường minh**, không dựa vào thời điểm GC chạy. Nếu việc đóng tài nguyên có thể thất bại, cần xử lý lỗi đóng và ghi nhận trạng thái phù hợp.

## 14. Dữ liệu sống quá ngắn hoặc quá lâu

### Quá ngắn (lifetime ngắn hơn nhu cầu)

Dữ liệu bị giải phóng hoặc hết hạn trước khi tất cả bên sử dụng hoàn tất. Ví dụ:

- Task nền giữ tham chiếu tới buffer thuộc request đã kết thúc.
- Callback được đăng ký nhưng object owner đã bị unload.
- Thread tiếp tục dùng dữ liệu sau khi thread-local context đã bị dọn.

**Cách xử lý:** kéo dài lifetime đúng phạm vi, chuyển quyền sở hữu, sao chép dữ liệu hoặc đồng bộ kết thúc công việc trước khi thu hồi.

### Quá dài (lifetime dài hơn nhu cầu)

Dữ liệu tiếp tục được giữ dù không còn ai cần. Ví dụ:

- Cache không có giới hạn dung lượng hoặc chính sách eviction.
- Listener/callback giữ tham chiếu mạnh tới object đã rời màn hình.
- Registry giữ task hoặc session đã hoàn tất.
- Thread-local cache giữ dữ liệu sau khi workload thay đổi.

**Cách xử lý:** xác định owner, thời hạn, giới hạn dung lượng, chính sách eviction và bước cleanup. Weak reference có thể giúp tránh giữ sống một số đối tượng, nhưng phải kiểm tra đối tượng còn tồn tại trước khi sử dụng.

### Lifetime và cache

Cache thường cần nhiều chính sách cùng lúc:

- **Expiration/TTL:** dữ liệu được coi là hết hạn sau một khoảng thời gian.
- **Eviction:** chọn dữ liệu để loại bỏ khi đạt giới hạn dung lượng.
- **Invalidation:** loại bỏ hoặc cập nhật khi nguồn dữ liệu thay đổi.
- **Ownership:** ai có quyền đóng hoặc xóa cache.
- **Concurrency:** xử lý khi một task đang đọc trong lúc task khác xóa/refresh.

TTL hết hạn không nhất thiết lập tức giải phóng bộ nhớ; cache có thể chỉ đánh dấu stale và đợi lần truy cập hoặc chu kỳ dọn dẹp tiếp theo. Cần phân biệt **hết hạn logic** và **thu hồi vật lý**.

## 15. Phương pháp thiết kế lifetime rõ ràng

Với mỗi loại dữ liệu quan trọng, hãy trả lời:

1. **Ai tạo dữ liệu?** Thành phần nào chịu trách nhiệm cấp phát và khởi tạo?
2. **Ai sở hữu dữ liệu?** Một owner, nhiều owner, runtime hay hệ thống ngoài?
3. **Ai được truy cập?** Thread, task, module, process hoặc service nào có handle hợp lệ?
4. **Phạm vi sử dụng là gì?** Một biểu thức, request, session, process hay lâu dài?
5. **Điều kiện kết thúc?** Task hoàn tất, session đóng, timeout, module unload hay process thoát?
6. **Làm sao biết không còn reader?** Join, reference count, lock, epoch, completion signal hoặc cơ chế khác?
7. **Ai thu hồi?** Owner, allocator, GC, OS, service hoặc thiết bị?
8. **Nếu crash thì sao?** Dữ liệu có được phục hồi, xóa dở dang hay cần reconciliation?

### Bảng lifetime contract

| Dữ liệu | Owner | Bên sử dụng | Lifetime mong muốn | Cách kết thúc |
| --- | --- | --- | --- | --- |
| Buffer tạm của request | Handler hoặc task | Các bước xử lý request | Từ lúc tạo đến khi bước cuối hoàn tất | Thu hồi sau khi không còn task mượn |
| Cấu hình dùng chung | Process/runtime | Nhiều request | Từ startup đến shutdown hoặc reload | Thay thế theo phiên bản, đợi reader cũ xong |
| Cache phiên | Session/cache manager | Các request trong phiên | Đến TTL, logout hoặc eviction | Invalidate và thu hồi khi an toàn |
| Thread-local state | Thread/runtime | Thread sở hữu | Theo vòng đời thread hoặc context | Cleanup khi reset/kết thúc thread |
| Shared memory | Bộ quản lý IPC | Nhiều process | Theo phiên chia sẻ và hợp đồng IPC | Xóa sau khi không còn bên dùng |
| Dữ liệu giao dịch bền vững | Database/storage | Nhiều lần chạy | Theo chính sách lưu trữ | Commit, archive hoặc delete theo nghiệp vụ |

### Quy tắc “lifetime bao trùm”

Nếu B mượn dữ liệu từ A, lifetime của A phải bao trùm toàn bộ khoảng thời gian B có thể truy cập. Nếu không thể bảo đảm, phải:

- Chuyển ownership từ A sang B.
- Tạo bản sao độc lập.
- Dùng shared ownership/reference có kiểm soát.
- Chờ B hoàn tất trước khi A thu hồi.
- Thay đổi thiết kế để B lấy dữ liệu từ một nguồn có lifetime dài hơn.

Không nên giải quyết lỗi lifetime bằng cách giữ mọi thứ sống đến khi process kết thúc. Cách đó có thể che lỗi truy cập sớm nhưng biến thành retention và tăng bộ nhớ không cần thiết.

## 16. Đo lường và chẩn đoán

Một số chỉ số có thể giúp hiểu dữ liệu đang sống ở đâu và vì sao:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Allocated bytes / allocation rate** | Tổng bộ nhớ đang cấp phát và tốc độ cấp phát mới |
| **Live objects / live bytes** | Đối tượng còn được runtime xem là sống tại thời điểm đo |
| **Retained size** | Dung lượng có thể được giữ lại vì một đối tượng/đường tham chiếu |
| **Heap size / RSS** | Kích thước heap theo runtime hoặc RAM cư trú theo OS; hai metric khác nhau |
| **Allocation lifetime distribution** | Phân bố thời gian dữ liệu được giữ trước khi thu hồi |
| **Handle/resource count** | Số file, socket, connection, GPU resource hoặc handle đang mở |
| **Task/thread references** | Số tác vụ/luồng còn giữ hoặc đang sử dụng dữ liệu |
| **Cache size/eviction/TTL** | Dữ liệu cache đang giữ và tốc độ loại bỏ |

Khi điều tra:

1. Xác định loại dữ liệu và owner dự kiến.
2. Ghi nhận nơi tạo và nơi kết thúc công việc.
3. Theo dõi các đường tham chiếu hoặc handle đang giữ dữ liệu.
4. So sánh live bytes với allocated bytes; allocation cao nhưng live thấp có thể là churn, live tăng liên tục có thể là retention.
5. Kiểm tra object nào giữ tham chiếu tới dữ liệu đã hết nhu cầu.
6. Đối chiếu task/thread còn chạy với buffer/connection đang được giữ.
7. Kiểm tra resource handle và cleanup riêng, không chỉ nhìn heap.
8. Lặp lại phép đo sau khi thay đổi để xác nhận lifetime đã được điều chỉnh.

Không nên kết luận “memory leak” chỉ vì process không trả RAM ngay sau khi giải phóng object. Allocator có thể giữ arena/page để tái sử dụng; OS có thể chưa thu hồi trang vật lý. Cần phân biệt đối tượng còn sống, vùng allocator còn giữ và RSS của tiến trình.

## 17. Bài tập tự kiểm tra

**Câu 1.** Một tên biến không còn trong scope sau khi hàm kết thúc. Điều đó có chứng minh đối tượng mà nó từng tham chiếu đã bị thu hồi không?

**Gợi ý trả lời:** Không. Đối tượng có thể còn được giữ bởi owner hoặc tham chiếu khác; scope của tên và lifetime của đối tượng là hai khái niệm riêng.

**Câu 2.** Một địa chỉ vẫn đọc được sau khi giải phóng. Có thể tiếp tục dùng nó không?

**Gợi ý trả lời:** Không. Vùng nhớ có thể chưa bị ghi đè nhưng đối tượng cũ đã hết lifetime; truy cập là use-after-free.

**Câu 3.** GC có tự thu hồi một đối tượng không còn hữu ích nhưng vẫn được giữ trong cache toàn cục không?

**Gợi ý trả lời:** Thường không. Đối tượng còn reachable từ root nên GC xem nó vẫn được giữ; ứng dụng phải invalidate hoặc evict cache.

**Câu 4.** Một request gửi task nền xử lý buffer rồi kết thúc. Handler có thể giải phóng buffer ngay không?

**Gợi ý trả lời:** Chỉ khi task nền đã hoàn tất hoặc đã có bản sao/ownership độc lập. Nếu task vẫn mượn buffer, cần kéo dài lifetime hoặc chuyển giao quyền sở hữu.

**Câu 5.** Reference counting có luôn giải quyết được mọi memory leak không?

**Gợi ý trả lời:** Không. Chu kỳ tham chiếu có thể giữ bộ đếm lớn hơn 0 dù không còn bên ngoài cần đối tượng; retention logic cũng có thể tiếp tục xảy ra.

**Câu 6.** Hai thread có khóa khi truy cập dữ liệu thì có thể bỏ qua lifetime không?

**Gợi ý trả lời:** Không. Khóa có thể bảo vệ truy cập đồng thời, nhưng dữ liệu vẫn phải còn sống trong toàn bộ thời gian khóa/được sử dụng; cơ chế thu hồi phải phối hợp với reader.

**Câu 7.** Một wrapper file handle được GC thu hồi có bảo đảm file đã đóng đúng lúc không?

**Gợi ý trả lời:** Không nên dựa vào thời điểm GC. Tài nguyên ngoài cần được đóng tường minh theo API và hợp đồng của hệ thống.

**Câu 8.** Vì sao dữ liệu trong tệp có thể tồn tại sau khi process thoát, trong khi dữ liệu heap của process không còn truy cập được?

**Gợi ý trả lời:** Tệp là lưu trữ ngoài tiến trình với vòng đời riêng; heap thuộc không gian địa chỉ process và thường được OS thu hồi khi process kết thúc.

## 18. Ghi nhớ

**Lifetime** mô tả khoảng thời gian dữ liệu/đối tượng còn tồn tại hợp lệ; **scope** mô tả nơi tên có thể được dùng; **visibility** và **accessibility** nói về việc thành phần khác có nhìn thấy hoặc truy cập được dữ liệu theo quy tắc hay không. Một tên còn nhìn thấy không bảo đảm đối tượng còn sống, và một đối tượng có thể tiếp tục tồn tại sau khi tên tạo ra nó đã hết scope.

Muốn quản lý bộ nhớ an toàn, phải xác định rõ **ai tạo, ai sở hữu, ai mượn, ai sử dụng và ai thu hồi**. Lifetime của dữ liệu phải bao trùm mọi lần truy cập; việc kết thúc công việc, thu hồi vùng nhớ và lưu dữ liệu bền vững là những mốc khác nhau. Khi thiết kế đúng ranh giới này, chương trình giảm được use-after-free, dangling reference, leak và lỗi truy cập đồng thời.
