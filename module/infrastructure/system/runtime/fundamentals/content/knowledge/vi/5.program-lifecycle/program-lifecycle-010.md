# Vẽ sơ đồ vòng đời và xác định trách nhiệm tại từng giai đoạn

Một chương trình có thể đã được hệ điều hành tạo tiến trình nhưng chưa sẵn sàng xử lý công việc. Nó cũng có thể ngừng nhận yêu cầu nhưng vẫn đang hoàn tất những tác vụ dở dang. Nếu chỉ mô tả “khởi chạy → chạy → kết thúc”, ta dễ bỏ qua những chuyển trạng thái quan trọng, đặc biệt khi có lỗi, hủy tác vụ, thiếu tài nguyên hoặc khởi động lại.

Trong chương **Vòng đời chương trình** của **RUNTIME_FUNDAMENTALS**, bài này hướng dẫn **vẽ sơ đồ vòng đời và xác định trách nhiệm tại từng giai đoạn**. Phạm vi là runtime của chương trình và phần mềm nói chung, **không thuộc một ngôn ngữ lập trình riêng lẻ**. Các ví dụ bao gồm chương trình dòng lệnh, dịch vụ chạy lâu dài và thành phần do môi trường khác quản lý. Những trạng thái dưới đây là **mô hình phân tích**, không phải một bộ trạng thái bắt buộc áp dụng nguyên xi cho mọi hệ thống.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Chọn đúng **đơn vị có vòng đời**: tiến trình, luồng, công việc, dịch vụ, ứng dụng hoặc mô-đun.
2. Vẽ sơ đồ trạng thái có điểm bắt đầu, điều kiện chuyển, trạng thái cuối và các nhánh lỗi.
3. Phân biệt **chuẩn bị, nạp, khởi tạo, sẵn sàng, hoạt động, suy giảm, dừng và kết thúc**.
4. Gán trách nhiệm cụ thể cho bên khởi chạy, hệ điều hành hoặc host, bộ nạp, runtime hỗ trợ, ứng dụng và các phụ thuộc.
5. Mô tả đường dừng có kiểm soát, dừng cưỡng bức, lỗi và phục hồi mà không hứa những bảo đảm không có thật.
6. Chuyển sơ đồ thành tiêu chí quan sát, kiểm thử và tài liệu vận hành có thể dùng được.

## 1. Chọn đúng đối tượng trước khi vẽ

**Vòng đời** (*lifecycle*) là chuỗi trạng thái mà một thực thể trải qua từ khi được tạo hoặc yêu cầu khởi chạy cho đến khi kết thúc, cùng những sự kiện và điều kiện cho phép nó chuyển trạng thái. “Thực thể” có thể là nhiều loại đối tượng khác nhau.

| Đối tượng | Điểm bắt đầu thường gặp | Điểm kết thúc thường gặp | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Tiến trình** | Hệ thống tạo ngữ cảnh thực thi và bắt đầu khởi chạy ảnh chương trình. | Tiến trình thoát hoặc bị hệ thống kết thúc. | Tiến trình có thể còn sống khi ứng dụng chưa sẵn sàng. |
| **Luồng/tác vụ** | Runtime hoặc hệ điều hành tạo và đưa vào lịch thực thi. | Hàm xử lý trả về, tác vụ bị hủy hoặc lỗi. | Một tiến trình có thể chứa nhiều luồng/tác vụ có vòng đời riêng. |
| **Công việc xử lý** | Một yêu cầu, thông điệp hoặc lịch kích hoạt được nhận. | Được ghi nhận thành công, thất bại, hủy hoặc chờ thử lại. | Công việc có thể tồn tại lâu hơn một lần chạy tiến trình. |
| **Dịch vụ** | Bộ quản lý yêu cầu khởi động dịch vụ. | Dịch vụ bị gỡ, dừng hoặc thay thế. | Có thể gồm nhiều lần tạo tiến trình và khởi động lại. |
| **Mô-đun/plugin** | Được host tải hoặc kích hoạt. | Được host gỡ hoặc ngừng sử dụng. | Không nhất thiết có tiến trình riêng. |
| **Ứng dụng có giao diện** | Người dùng hoặc hệ thống mở ứng dụng. | Người dùng đóng, ứng dụng bị đình chỉ hoặc bị hủy. | Trạng thái “hiển thị”, “nền” và “sẵn sàng” khác nhau theo nền tảng. |

**Quy tắc đầu tiên:** ghi rõ `Đối tượng của sơ đồ: ...` và `Ranh giới quan sát: ...`. Nếu vẽ vòng đời dịch vụ mà dùng trạng thái `Blocked` của luồng như một giai đoạn dịch vụ, sơ đồ dễ trở nên mâu thuẫn.

### 1.1. Phân biệt trạng thái vòng đời với trạng thái lập lịch

Hệ điều hành có thể quản lý tiến trình hoặc luồng bằng những trạng thái như *ready to run*, *running*, *waiting/blocked*. Đây là các trạng thái **lập lịch**: tài nguyên CPU đang được cấp cho ai và ai đang chờ điều kiện gì.

Trái lại, `Initializing`, `Ready`, `Serving`, `Draining` thường mô tả **mức độ hoàn tất công việc của ứng dụng/dịch vụ**. Một dịch vụ đang `Serving` về mặt logic có thể có luồng tạm thời chờ I/O; không vì thế mà toàn bộ dịch vụ trở thành `Stopped`.

| Câu hỏi | Trạng thái vòng đời | Trạng thái lập lịch |
| --- | --- | --- |
| Đối tượng đã khởi tạo cấu hình xong chưa? | Có thể là `Initializing` hoặc `Ready`. | Không được trả lời trực tiếp bởi `Runnable`/`Blocked`. |
| Đối tượng đang nhận yêu cầu mới không? | Có thể là `Serving` hoặc `Draining`. | Không xác định chỉ từ thời gian CPU. |
| Luồng có đang được CPU chạy ngay lúc này? | Không phải trọng tâm. | Đúng phạm vi của trạng thái lập lịch. |
| Tiến trình đã chấm dứt chưa? | `Terminated` là trạng thái cuối của tiến trình. | Các hệ thống có quy tắc quản lý tiến trình kết thúc riêng. |

Vì vậy, sơ đồ vòng đời cấp cao nên tránh biến mọi lần CPU tạm ngừng hoặc mọi lần chờ khóa thành một giai đoạn khởi chạy/kết thúc mới.

## 2. Một sơ đồ vòng đời tham chiếu

Sơ đồ dưới đây phù hợp để bắt đầu phân tích **một lần thực thi chương trình dưới môi trường có quản lý**. Nó có thêm các nhánh lỗi và dừng; nếu một nền tảng không có một bước cụ thể, có thể gộp hoặc bỏ bước đó.

```mermaid
flowchart TD
    A(["Có yêu cầu khởi chạy"]) --> B["Kiểm tra điều kiện và tạo ngữ cảnh"]
    B --> C{"Được phép nạp/chạy?"}
    C -->|Không| F0["Không khởi chạy được"]
    C -->|Có| D["Nạp mã, dữ liệu và phụ thuộc cần thiết"]
    D --> E{"Nạp thành công?"}
    E -->|Không| F1["Lỗi nạp / liên kết"]
    E -->|Có| G["Khởi tạo runtime và thành phần ứng dụng"]
    G --> H{"Khởi tạo thành công?"}
    H -->|Không| F2["Lỗi khởi tạo"]
    H -->|Có| I["Sẵn sàng"]
    I --> J["Đang xử lý công việc"]
    J -->|Có công việc tiếp theo| J
    J -->|Yêu cầu dừng| K["Ngừng nhận việc mới; xử lý việc dở dang"]
    I -->|Yêu cầu dừng| K
    K --> L{"Hoàn tất dừng?"}
    L -->|Có| M["Giải phóng theo khả năng; kết thúc"]
    L -->|Quá hạn hoặc buộc dừng| X["Chấm dứt cưỡng bức"]
    J -->|Sự cố không thể tiếp tục| Z["Đường lỗi khi đang chạy"]
    F0 --> T(["Lần chạy không thành công"])
    F1 --> T
    F2 --> T
    Z --> T
    X --> T
    M --> U(["Lần chạy kết thúc"])
```

**Cách đọc:** mỗi hình chữ nhật mô tả một trạng thái hoặc hoạt động, mỗi mũi tên là một **chuyển trạng thái** (*transition*), còn nhãn trên mũi tên là sự kiện hoặc điều kiện chuyển. Các hình thoi nêu quyết định có thể thành công hay thất bại. Một sơ đồ thiết kế chi tiết có thể dùng ký pháp state machine để phân biệt chặt chẽ các trạng thái và hành động; sơ đồ trên ưu tiên dễ đọc khi học khái niệm.

Các bước `Kiểm tra`, `Nạp` và `Khởi tạo` có thể chồng lấp hoặc được làm bởi nhiều thành phần. Trong môi trường bare-metal, firmware có thể chuẩn bị phần cứng rồi chuyển thẳng tới mã khởi động; trong môi trường host-managed, host có thể nạp mô-đun trước khi có yêu cầu công việc.

### 2.1. Các trạng thái nên có tiêu chí nhận biết

Một tên trạng thái tốt phải giúp người đọc xác định **khi nào vào trạng thái và khi nào được ra khỏi đó**.

| Trạng thái | Tiêu chí đã vào trạng thái | Điều kiện để tiến tới bước sau |
| --- | --- | --- |
| `Requested` | Có yêu cầu khởi chạy hoặc một sự kiện kích hoạt. | Môi trường quyết định xử lý yêu cầu. |
| `Preparing` | Tạo hoặc chuẩn bị ngữ cảnh, kiểm tra cấu hình và quyền. | Điều kiện tối thiểu hợp lệ. |
| `Loading` | Đang chuẩn bị mã, dữ liệu và phụ thuộc cần thiết. | Các phần cần thiết có thể sử dụng. |
| `Initializing` | Mã khởi động hoặc ứng dụng đang tạo trạng thái cần thiết. | Những bước khởi tạo bắt buộc thành công. |
| `Ready` | Thành phần đáp ứng điều kiện **sẵn sàng** đã công bố. | Có công việc hoặc sự kiện phù hợp. |
| `Active` | Đang tiếp nhận hoặc xử lý công việc theo mô hình của thành phần. | Hoàn tất công việc, chuyển về chờ hoặc nhận sự kiện dừng. |
| `Draining/Stopping` | Đã có yêu cầu dừng và đang thu hồi/hoàn tất công việc. | Hoàn tất điều kiện dừng hoặc quá hạn. |
| `Terminated` | Lần thực thi đã kết thúc, không còn thực hiện mã của ngữ cảnh đó. | Đây thường là trạng thái cuối của **lần chạy**. |
| `Failed` | Lần chạy không đáp ứng điều kiện thành công hoặc không thể tiếp tục. | Báo lỗi; có thể có một **lần chạy mới** theo chính sách phục hồi. |

Một chương trình chạy theo lô có thể không cần trạng thái `Ready` lâu dài; sau khởi tạo nó chuyển ngay sang xử lý. Ngược lại, dịch vụ có thể ở `Ready` trong thời gian dài trong khi chờ công việc.

## 3. Công thức để ghi một chuyển trạng thái

Để sơ đồ phục vụ kiểm thử và vận hành, mỗi chuyển trạng thái quan trọng nên trả lời được năm câu hỏi:

1. **Nguồn → đích:** đối tượng đang ở trạng thái nào và sẽ sang trạng thái nào?
2. **Tác nhân/sự kiện:** ai hoặc điều gì kích hoạt thay đổi?
3. **Điều kiện bảo vệ** (*guard*): cần đáp ứng điều kiện gì mới được chuyển?
4. **Tác động** (*effect/action*): hệ thống phải thực hiện công việc gì khi chuyển?
5. **Bằng chứng:** tín hiệu nào giúp xác nhận chuyển trạng thái xảy ra?

Ký pháp mô tả trung lập với ngôn ngữ:

```text
Transition:
  from: Initializing
  to: Ready
  trigger: initialization_complete
  guard: required_dependencies_available
  actor: application_runtime
  effect: publish_readiness
  observable: readiness = true
  failure_path: InitializationFailed
```

Từ đó có thể tạo một bảng chuyển trạng thái:

| Chuyển trạng thái | Trigger và điều kiện | Chủ thể chịu trách nhiệm | Bằng chứng quan sát |
| --- | --- | --- | --- |
| `Requested → Preparing` | Có yêu cầu khởi chạy được chấp nhận. | Môi trường khởi chạy. | Bản ghi yêu cầu hoặc thông báo tạo ngữ cảnh. |
| `Preparing → Loading` | Quyền, định dạng và điều kiện môi trường phù hợp. | Bộ quản lý tiến trình / host. | Không có lỗi kiểm tra; tiến trình nạp bắt đầu. |
| `Loading → Initializing` | Đã có ngữ cảnh mã và dữ liệu cần thiết. | Bộ nạp, runtime, host tùy nền tảng. | Mã startup bắt đầu chạy hoặc callback khởi tạo được gọi. |
| `Initializing → Ready` | Các bước khởi tạo bắt buộc thành công. | Runtime ứng dụng và thành phần khởi tạo. | Tín hiệu readiness đúng hợp đồng. |
| `Ready → Active` | Có công việc hoặc sự kiện cần xử lý. | Bộ điều phối/host và logic ứng dụng. | Công việc được chấp nhận hoặc bắt đầu xử lý. |
| `Active → Stopping` | Nhận tín hiệu dừng có thể xử lý. | Bộ quản lý vòng đời và ứng dụng. | Ngừng nhận việc mới; trạng thái đang dừng. |
| `Stopping → Terminated` | Hoàn tất dừng và chuyển trạng thái thoát. | Ứng dụng, runtime và hệ thống. | Trạng thái thoát/phiên chạy kết thúc. |
| `Active → Failed` | Lỗi không thể tiếp tục theo hợp đồng. | Ứng dụng, runtime hoặc hệ thống tùy nguồn lỗi. | Sự kiện lỗi, trạng thái hoàn tất thất bại. |

**Không phải mọi chuyển trạng thái đều có một chủ thể duy nhất:** hệ điều hành cung cấp cơ chế, runtime hỗ trợ trình tự, còn ứng dụng định nghĩa khi nào kết quả nghiệp vụ đã đúng. Khi có nhiều bên tham gia, nên ghi rõ **bên ra quyết định**, **bên thực thi cơ chế** và **bên quan sát**.

## 4. Ai chịu trách nhiệm ở từng giai đoạn?

Có thể dùng một ma trận trách nhiệm để tránh diễn đạt mơ hồ kiểu “runtime tự xử lý tất cả”.

| Giai đoạn | Bên chịu trách nhiệm chính (điển hình) | Trách nhiệm cụ thể | Hợp đồng với bên khác |
| --- | --- | --- | --- |
| **Yêu cầu khởi chạy** | Người dùng, hệ thống điều phối hoặc ứng dụng chủ. | Cung cấp lệnh chạy, tham số, cấu hình và mục tiêu. | Tuân thủ giao diện nhận yêu cầu và quyền hạn. |
| **Kiểm tra/chuẩn bị** | Hệ điều hành, host, firmware hoặc bộ quản lý. | Kiểm tra quyền, tương thích, hạn mức; chuẩn bị không gian thực thi. | Báo rõ trường hợp bị từ chối. |
| **Nạp và liên kết** | Bộ nạp, linker động hoặc host. | Ánh xạ mã/dữ liệu, giải quyết phụ thuộc, thiết lập điểm vào. | Ảnh chạy phải phù hợp ABI, ISA, định dạng và phụ thuộc. |
| **Khởi tạo runtime** | Mã startup, thư viện hỗ trợ hoặc runtime nền tảng. | Thiết lập các cơ chế cần có trước logic chính. | Cung cấp trạng thái hợp lệ hoặc phát lỗi khởi tạo. |
| **Khởi tạo ứng dụng** | Logic ứng dụng và phụ thuộc của nó. | Đọc cấu hình, tạo tài nguyên, thiết lập kết nối cần thiết. | Chỉ công bố sẵn sàng khi đủ điều kiện. |
| **Sẵn sàng/nhận công việc** | Ứng dụng phối hợp với host/bộ điều phối. | Công bố năng lực tiếp nhận, tuân thủ giới hạn tải. | Cung cấp tín hiệu readiness có ý nghĩa. |
| **Xử lý** | Logic ứng dụng; runtime và hệ điều hành cung cấp cơ chế. | Thực hiện công việc, xử lý lỗi, quản lý tài nguyên. | Trả kết quả và trạng thái công việc theo hợp đồng. |
| **Yêu cầu dừng** | Người dùng, bộ điều phối, hệ điều hành hoặc host. | Phát yêu cầu, thời hạn và chính sách dừng. | Đưa tín hiệu có thể được ứng dụng nhận nếu nền tảng hỗ trợ. |
| **Dừng có kiểm soát** | Ứng dụng và runtime hỗ trợ. | Ngừng nhận việc, xử lý dở dang, đồng bộ trạng thái, giải phóng. | Xác nhận trạng thái cuối khi điều kiện dừng đạt. |
| **Kết thúc và thu hồi** | Hệ điều hành, host hoặc firmware; ứng dụng hoàn tất phần riêng. | Thu hồi tài nguyên có phạm vi vòng đời tương ứng. | Chỉ ghi nhận kết quả theo tín hiệu thực tế. |
| **Phục hồi/khởi động lại** | Bộ giám sát, ứng dụng chủ hoặc tác nhân vận hành. | Quyết định có chạy lại, cấp ngữ cảnh mới và xử lý tồn đọng. | Không nhân đôi tác động ngoài ý muốn khi thử lại. |

Ma trận trên mô tả **một hệ thống có phân chia các vai trò**. Với firmware bare-metal, nhiều vai trò dồn vào một chương trình; với nền tảng máy ảo hoặc môi trường quản lý, một số trách nhiệm thuộc về host. Tránh suy từ bảng rằng mọi hệ thống bắt buộc phải có tiến trình OS, dynamic linker hay thư viện quản lý bộ nhớ.

### 4.1. Trách nhiệm không đồng nghĩa quyền kiểm soát tuyệt đối

Một ứng dụng có trách nhiệm giải phóng tài nguyên khi dừng có kiểm soát, nhưng nó không thể bảo đảm chạy mã dọn dẹp sau khi mất điện. Hệ điều hành có thể thu hồi bộ nhớ của tiến trình đã chết, nhưng không mặc nhiên đảo ngược một giao dịch đã gửi tới dịch vụ khác.

Một mô tả trách nhiệm tốt phải ghi cả **giới hạn bảo đảm**:

- Ứng dụng dừng nhận việc mới khi nhận được tín hiệu dừng có thể xử lý.
- Hệ thống có thể chấm dứt tiến trình cưỡng bức sau thời hạn.
- Dữ liệu đã gửi ra bên ngoài có thể tồn tại sau khi tiến trình kết thúc.
- Các tác vụ đang xử lý có thể cần khôi phục hoặc bù trừ ở lần chạy sau.

### 4.2. Ai chịu trách nhiệm khi một bước thất bại?

Nên tách **nguồn phát hiện**, **bên xử lý**, **bên thông báo** và **bên quyết định phục hồi**.

Ví dụ: thư viện hệ thống báo mất kết nối trong lúc ứng dụng ghi dữ liệu. Hệ điều hành hoặc driver có thể phát hiện lỗi truyền; thư viện chuyển lỗi qua API; ứng dụng quyết định thử lại hay thất bại; bộ điều phối có thể khởi động lại khi nhận trạng thái lỗi. Không bên nào có thể được coi là đã “xử lý hoàn toàn” nếu không có hợp đồng về kết quả công việc.

## 5. Vẽ sơ đồ theo từng lớp trách nhiệm bằng swimlane

Sơ đồ trạng thái cho biết **đối tượng đang ở đâu**; sơ đồ swimlane hoặc sequence cho biết **ai thực hiện bước nào**. Khi muốn xác định trách nhiệm, dùng cả hai sẽ rõ hơn.

### 5.1. Sơ đồ sequence: khởi chạy đến sẵn sàng

```mermaid
sequenceDiagram
    participant O as Bên yêu cầu / điều phối
    participant H as OS / host
    participant L as Bộ nạp
    participant R as Runtime hỗ trợ
    participant A as Ứng dụng
    O->>H: Yêu cầu khởi chạy (cấu hình, tham số)
    H->>H: Kiểm tra quyền và điều kiện
    H->>L: Chuẩn bị ảnh thực thi
    L->>L: Ánh xạ mã, dữ liệu, phụ thuộc
    L->>R: Chuyển điều khiển tới mã khởi động
    R->>R: Khởi tạo trạng thái cần thiết
    R->>A: Kích hoạt logic khởi tạo
    A->>A: Đọc cấu hình và chuẩn bị phụ thuộc
    A-->>O: Công bố sẵn sàng nếu đủ điều kiện
```

Sơ đồ diễn giải **vai trò khái niệm**: trong hệ thống thực, bộ nạp có thể là một phần của OS hoặc host; mã của loader và runtime cũng được CPU thực thi. Một số nền tảng chuyển quyền điều khiển qua bộ nạp động trước khi tới startup code của ứng dụng. Mục tiêu là tìm đúng hợp đồng trách nhiệm, không mô tả thứ tự gọi hàm bên trong một hệ điều hành cụ thể.

### 5.2. Khi nào nên dùng loại sơ đồ nào?

| Loại sơ đồ | Trả lời tốt nhất | Tránh nhầm lẫn |
| --- | --- | --- |
| **State diagram** | Thực thể đang ở trạng thái nào, sự kiện nào đưa nó sang trạng thái khác? | Không cố nhét mọi lời gọi nội bộ vào một “trạng thái”. |
| **Flowchart** | Quy trình chạy qua bước quyết định và nhánh lỗi như thế nào? | Không giả định các bước vẽ nối tiếp luôn là trạng thái tồn tại lâu dài. |
| **Sequence diagram** | Bên nào gửi yêu cầu, gọi bên nào, theo trật tự nào? | Không lầm thời gian một lời gọi thành trạng thái của cả dịch vụ. |
| **Swimlane** | Vai trò nào chịu trách nhiệm cho từng công việc? | Không lẫn người ra quyết định với thành phần cung cấp cơ chế. |
| **Bảng chuyển trạng thái** | Trigger, guard, effect, bằng chứng và nhánh lỗi là gì? | Giúp phát hiện mũi tên thiếu điều kiện hoặc không có kiểm chứng. |

Một sơ đồ nên có nhiệm vụ rõ ràng. Khi hình trở nên rối, nên giữ sơ đồ tổng quan rồi tách sơ đồ con cho giai đoạn khởi tạo, xử lý công việc hoặc dừng.

## 6. Hai vòng đời thường bị trộn lẫn: chương trình và công việc

Một dịch vụ chạy lâu có thể xử lý hàng nghìn yêu cầu. **Vòng đời của dịch vụ** khác với **vòng đời của mỗi yêu cầu**.

```mermaid
flowchart TB
    subgraph S["Một lần chạy dịch vụ"]
        S1["Starting"] --> S2["Ready / Serving"]
        S2 --> S3["Draining / Stopping"]
        S3 --> S4["Terminated"]
    end
    subgraph W["Một công việc được dịch vụ xử lý"]
        W1["Received"] --> W2["Validated"]
        W2 --> W3["Processing"]
        W3 --> W4["Succeeded"]
        W3 --> W5["Failed / Retryable"]
    end
    S2 -.->|"Nhận và xử lý"| W1
```

Một yêu cầu có thể kết thúc thất bại nhưng dịch vụ vẫn ở trạng thái sẵn sàng nhận yêu cầu khác. Ngược lại, khi dịch vụ bị chấm dứt, công việc dở dang có thể còn được lưu trong hàng đợi và được một lần chạy khác xử lý tiếp.

### 6.1. Lỗi cục bộ và lỗi làm hỏng cả lần chạy

| Sự kiện | Phạm vi ảnh hưởng có thể có | Cách thể hiện trên sơ đồ |
| --- | --- | --- |
| Một yêu cầu có đầu vào không hợp lệ | Thường chỉ yêu cầu đó. | Nhánh `Rejected` trong sơ đồ **công việc**, không nhất thiết đưa dịch vụ đến `Failed`. |
| Mất kết nối phụ thuộc trong thời gian ngắn | Nhiều yêu cầu hoặc chức năng của dịch vụ. | Nhánh lỗi tạm thời, `Degraded` hoặc chờ phục hồi nếu thiết kế có. |
| Lỗi không thể duy trì bất biến của tiến trình | Toàn bộ lần chạy. | Chuyển `Active → Failed/Stopping` theo chính sách. |
| Một luồng chờ I/O | Luồng cụ thể. | Thuộc sơ đồ lập lịch/luồng, không tự tạo giai đoạn `Stopped` của dịch vụ. |
| Hệ thống khởi động lại tiến trình | Lần chạy cũ kết thúc, lần chạy mới bắt đầu. | Thể hiện hai `run id` hoặc một vòng giám sát cao hơn. |

Cần xác định rõ **phạm vi của trạng thái lỗi** trước khi vẽ mũi tên. Không phải mọi `Failed` đều có nghĩa toàn bộ phần mềm ngừng hoạt động.

## 7. Đường dừng có kiểm soát và dừng cưỡng bức

Đây là một trong những phần dễ bị bỏ sót nhất khi vẽ vòng đời. Nếu ứng dụng có công việc dài hoặc có tác động ngoài hệ thống, cần mô tả cả hai đường.

### 7.1. Dừng có kiểm soát (*graceful shutdown*)

Một trình tự điển hình có thể là:

1. Nhận yêu cầu dừng từ người dùng, host hoặc bộ điều phối.
2. **Ngừng tiếp nhận công việc mới** hoặc loại bỏ khỏi tập đích nhận yêu cầu theo khả năng nền tảng.
3. Thông báo tới các tác vụ đang chạy về việc cần hoàn tất hoặc hủy theo chính sách.
4. Chờ các tác vụ đến mốc an toàn; đồng bộ/trả lại trạng thái đã được xác nhận theo hợp đồng.
5. Đóng kết nối, giải phóng những tài nguyên có thể giải phóng, phát trạng thái thoát.
6. Môi trường thu hồi tài nguyên gắn với vòng đời tương ứng.

```mermaid
flowchart TD
    A["Serving"] -->|Yêu cầu dừng có thể xử lý| B["Không nhận thêm công việc"]
    B --> C["Đợi hoàn tất hoặc hủy việc dở dang"]
    C --> D{"Đã đạt điều kiện dừng?"}
    D -->|Có| E["Dọn dẹp và kết thúc"]
    D -->|Chưa, còn trong hạn| C
    D -->|Quá hạn| F["Chính sách buộc dừng"]
    F --> G["Kết thúc cưỡng bức"]
```

Thứ tự và thời hạn phụ thuộc đặc tính ứng dụng. Ví dụ, dịch vụ có thể ngừng nhận kết nối mới nhưng vẫn xử lý các kết nối hiện có. Với chương trình batch, bước “ngừng nhận việc mới” có thể không cần thiết vì đã có một công việc duy nhất.

### 7.2. Dừng cưỡng bức và các giới hạn

Khi tiến trình bị chấm dứt cưỡng bức, hệ thống lỗi nghiêm trọng hoặc mất điện, **không được giả định** ứng dụng nhận được callback hay kịp chạy thủ tục dọn dẹp.

Một vài kết quả có thể xảy ra:

- Bộ nhớ thuộc tiến trình được hệ điều hành thu hồi khi hệ thống còn vận hành, nhưng dữ liệu đã ghi ngoài tiến trình không tự bị xóa.
- Có thể còn tệp tạm, bản ghi đang xử lý, yêu cầu mạng đã gửi hoặc công việc đã được đối tác nhận.
- Bên gọi có thể thấy mất kết nối hoặc quá thời gian chờ mà chưa biết chắc tác động của công việc đã diễn ra đến đâu.
- Một lần chạy sau phải đối chiếu trạng thái bền vững nếu muốn khôi phục an toàn.

Vì vậy, trên sơ đồ phải phân biệt rõ `GracefulStopped`, `ForcedTerminated` và `Failed` khi cách xử lý sau đó phụ thuộc nguyên nhân. Không nên gom tất cả thành một hộp `Done` nếu thông tin này ảnh hưởng quyết định khởi động lại.

## 8. Phục hồi và khởi động lại là một tầng vòng đời khác

Một tiến trình đã kết thúc **không tự quay lại chính trạng thái đang chạy**. Nếu có chính sách khởi động lại, một bộ giám sát hoặc actor bên ngoài thường tạo **lần thực thi mới**.

```mermaid
flowchart LR
    A["Run #1: Started"] --> B["Run #1: Failed / Terminated"]
    B --> C{"Chính sách restart?"}
    C -->|Có và thỏa điều kiện| D["Run #2: Started"]
    C -->|Không| E["Đợi can thiệp / kết thúc dịch vụ"]
    D --> F["Khôi phục hoặc xử lý tồn đọng"]
    F --> G["Run #2: Ready"]
```

Cần phân biệt ba khái niệm:

- **Restart:** tạo lần chạy mới sau khi lần cũ kết thúc. Đây là hành động điều phối, không nhất thiết là hành động của tiến trình đã chết.
- **Recovery:** tái tạo hoặc đối chiếu trạng thái để tiếp tục công việc một cách hợp lệ.
- **Retry:** thực hiện lại thao tác đã thất bại hoặc chưa xác định kết quả, có thể gây tác động lặp nếu thiếu quy tắc.

Một chương trình có thể hỗ trợ restart nhưng không đủ cơ chế recovery. Khi ấy nó chạy lại được nhưng có thể mất công việc chưa lưu. Ngược lại, một công việc có thể được khôi phục bởi tiến trình khác mà không cần “hồi sinh” tiến trình cũ.

### 8.1. Trách nhiệm với dữ liệu dở dang

| Câu hỏi | Ví dụ cần đặc tả |
| --- | --- |
| Trạng thái đã được lưu ở đâu? | Tệp, cơ sở dữ liệu, nhật ký sự kiện hoặc hàng đợi. |
| Mốc nào xác nhận công việc hoàn tất? | Kết quả đã được công bố theo mức bảo đảm quy định. |
| Cách phát hiện công việc chưa hoàn tất? | Trạng thái `in_progress` quá hạn, lease hết hạn, tệp tạm. |
| Khi khởi động lại thì xử lý thế nào? | Tiếp tục, làm lại an toàn, đánh dấu cần can thiệp hoặc bù trừ. |
| Ai quyết định? | Ứng dụng, quản lý hàng đợi hoặc bộ điều phối theo hợp đồng. |

Nếu một request đã được đối tác xử lý nhưng phản hồi bị mất, `timeout` **không chứng minh** request chưa được thực hiện. Với những thao tác có tác động bên ngoài, một thiết kế phục hồi có thể cần định danh yêu cầu và quy tắc xử lý lặp an toàn (*idempotency*).

## 9. Ví dụ 1: chương trình dòng lệnh xử lý tệp

Giả sử công cụ dòng lệnh nhận một đường dẫn dữ liệu, xác thực bản ghi và ghi báo cáo. Ta chọn đối tượng là **một lần gọi công cụ**.

### 9.1. Sơ đồ phù hợp

```mermaid
flowchart TD
    A(["Nhận lệnh"]) --> B["Hệ thống kiểm tra và nạp tạo tác"]
    B --> C{"Nạp thành công?"}
    C -->|Không| E0["Báo lỗi khởi chạy / nạp"]
    C -->|Có| D["Khởi tạo runtime và ứng dụng"]
    D --> E{"Khởi tạo thành công?"}
    E -->|Không| E2["Báo lỗi khởi tạo"]
    E -->|Có| F{"Tham số và điều kiện xử lý hợp lệ?"}
    F -->|Không| E1["Báo lỗi đầu vào / môi trường"]
    F -->|Có| G["Đọc và xử lý dữ liệu"]
    G --> H{"Xử lý thành công?"}
    H -->|Không| E3["Báo lỗi xử lý"]
    H -->|Có| I["Công bố báo cáo hoàn chỉnh"]
    I --> J{"Công bố thành công?"}
    J -->|Không| E3
    J -->|Có| L["Báo thành công; kết thúc"]
    E0 --> K(["Kết thúc với lỗi"])
    E1 --> K(["Kết thúc với lỗi"])
    E2 --> K
    E3 --> K
    L --> M(["Kết thúc thành công"])
```

### 9.2. Ma trận trách nhiệm

| Mốc | Bên đảm nhận chính | Điều kiện/quan sát |
| --- | --- | --- |
| Nhận lệnh | Shell, bộ điều phối hoặc ứng dụng gọi. | Câu lệnh và tham số được chuyển theo giao diện. |
| Tạo ngữ cảnh/nạp | Hệ điều hành, bộ nạp hoặc host. | Tệp thực thi và môi trường tương thích. |
| Kiểm tra và khởi tạo | Mã startup và ứng dụng. | Tham số hợp lệ, tài nguyên có thể truy cập. |
| Xử lý | Ứng dụng, thư viện và dịch vụ hệ thống cần thiết. | Có kết quả đúng hoặc lỗi xác định. |
| Công bố báo cáo | Ứng dụng phối hợp hệ thống lưu trữ. | Không công bố tệp dở dang như tệp hoàn chỉnh. |
| Kết thúc | Ứng dụng/runtime và môi trường quản lý. | Có trạng thái thoát theo quy tắc của hệ thống. |

**Lưu ý thứ tự:** hệ thống phải nạp và chuyển quyền điều khiển phù hợp trước khi mã ứng dụng có thể kiểm tra tham số nghiệp vụ. Một số điều kiện như quyền khởi chạy được kiểm tra sớm bởi môi trường; các điều kiện về dữ liệu đầu vào được kiểm tra sau khi logic tương ứng bắt đầu chạy. Trong hệ thống cụ thể, các bước nạp và khởi tạo có thể chồng lấp hoặc được host quản lý theo cách khác.

### 9.3. Điều kiện quan sát thành công

Một mã thoát “0” (nếu nền tảng quy ước như vậy) là tín hiệu thành công của chương trình, nhưng cần xác định nó có cam kết tệp báo cáo **đã được lưu bền vững** hay chỉ cam kết thao tác ghi đã hoàn tất theo API. Nếu bài toán yêu cầu độ bền sau mất điện, phải định nghĩa rõ mức bảo đảm và cơ chế lưu trữ đáp ứng nó.

Tương tự, “đã đóng tệp” không đủ để kết luận dữ liệu sẽ tồn tại qua mọi sự cố; mức bảo đảm còn phụ thuộc bộ đệm, hệ thống tệp và thiết bị.

## 10. Ví dụ 2: dịch vụ nhận và xử lý yêu cầu

Một dịch vụ hoạt động lâu dài thường cần biểu diễn rõ **readiness, hoạt động, suy giảm, dừng và khởi động lại**.

### 10.1. Sơ đồ trạng thái dịch vụ

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Ready: khởi tạo thành công
    Starting --> Failed: khởi tạo thất bại
    Ready --> Serving: bắt đầu nhận công việc
    Serving --> Ready: tạm hết việc
    Serving --> Degraded: phụ thuộc thiết yếu suy giảm
    Degraded --> Serving: phục hồi đủ điều kiện
    Degraded --> Stopping: không thể phục hồi hoặc yêu cầu dừng
    Serving --> Stopping: yêu cầu dừng
    Ready --> Stopping: yêu cầu dừng
    Stopping --> Stopped: dừng có kiểm soát
    Stopping --> Terminated: bị buộc dừng
    Serving --> Failed: sự cố không thể tiếp tục
    Failed --> [*]
    Stopped --> [*]
    Terminated --> [*]
```

Đây là **một thiết kế ví dụ**. Không có quy luật mọi dịch vụ phải có `Degraded` hoặc tách `Ready` khỏi `Serving`. Một số dịch vụ có thể coi `Ready` là điều kiện boolean độc lập với trạng thái xử lý, hoặc vẫn nhận yêu cầu với tập chức năng hạn chế khi suy giảm.

### 10.2. Liveness và readiness

Hai loại tín hiệu quan sát phục vụ câu hỏi khác nhau:

- **Liveness:** ngữ cảnh còn hoạt động theo tiêu chí mà hệ thống định nghĩa không? Nó không nhất thiết chứng minh dịch vụ sẵn sàng phục vụ mọi yêu cầu.
- **Readiness:** dịch vụ hiện có đáp ứng điều kiện để **nhận công việc mới** không? Đây thường là điều kiện của bộ điều phối, không đơn thuần là tiến trình còn tồn tại.

Không có một quy tắc kiểm tra health duy nhất cho mọi runtime. Ví dụ, một ứng dụng có thể sẵn sàng trả dữ liệu cache dù hệ thống phân tích ở phía sau tạm ngừng, nếu hợp đồng cho phép phục vụ chức năng suy giảm. Điều quan trọng là xác định rõ “sẵn sàng để làm gì”.

### 10.3. Xử lý khi dừng giữa một yêu cầu

Giả sử dịch vụ nhận một yêu cầu rồi có tín hiệu dừng. Ba chính sách thường cần cân nhắc:

1. **Hoàn tất yêu cầu đang chạy** nếu còn thời hạn và đủ tài nguyên.
2. **Hủy có kiểm soát** và báo trạng thái phù hợp nếu thao tác hỗ trợ hủy.
3. **Chuyển trạng thái sang cơ chế phục hồi** nếu công việc cần được xử lý ở lần chạy khác.

Không được ngầm giả định cứ gửi tín hiệu hủy là mọi tác động đã bị hoàn tác. Một yêu cầu có thể đã ghi bản ghi hoặc đã gửi thông điệp trước khi bị hủy. Chính sách hủy và phục hồi phải đối chiếu với hợp đồng dữ liệu của ứng dụng.

## 11. Các giai đoạn có thể chồng lấp hoặc không xuất hiện

Sơ đồ là sự **trừu tượng hóa** để lý giải hệ thống, không phải ảnh chụp thứ tự chính xác của CPU.

### 11.1. Nạp theo nhu cầu và khởi tạo trễ

Một số môi trường nạp mô-đun hoặc liên kết một phần phụ thuộc khi cần. Một dịch vụ có thể tuyên bố sẵn sàng cho tập công việc A trước khi khởi tạo thành phần chỉ phục vụ tập công việc B. Khi đó, `Loading` không phải giai đoạn duy nhất chỉ xuất hiện một lần trước `Ready`.

Nếu nạp trễ quan trọng đối với hoạt động, hãy thể hiện nó bằng một sơ đồ con hoặc điều kiện sẵn sàng theo chức năng. Đừng tạo ra mũi tên vòng đời trái thực tế chỉ để giữ cho mô hình tuyến tính.

### 11.2. Vòng đời bị quản lý từ bên ngoài

Trên nền tảng host-managed, ứng dụng có thể không thấy bước tạo tiến trình; host chỉ gọi callback khởi tạo, bắt đầu xử lý và hủy. Với hệ thống nhúng, không có tiến trình theo nghĩa hệ điều hành đầy đủ. Với một thiết bị có trạng thái ngủ/tiếp tục, cần thêm trạng thái tạm dừng nếu chúng ảnh hưởng yêu cầu hệ thống.

Cách vẽ đúng là **đánh dấu ranh giới quan sát**: các bước ngoài tầm của thành phần có thể được biểu diễn bằng một sự kiện `host_started`, còn các bước do ứng dụng kiểm soát được mô tả chi tiết hơn.

## 12. Cách tự xây một sơ đồ vòng đời đúng

Có thể thực hiện theo quy trình bảy bước; ví dụ dùng dịch vụ xử lý yêu cầu nhưng cách làm áp dụng cho các loại chương trình khác.

### Bước 1. Chốt đối tượng, ranh giới và mục tiêu

Viết ba dòng trước khi vẽ:

```text
Đối tượng: một lần chạy của dịch vụ xử lý yêu cầu.
Ranh giới: từ khi môi trường chấp nhận yêu cầu khởi chạy đến khi lần chạy kết thúc.
Mục tiêu: biết khi nào nhận yêu cầu mới, khi nào từ chối và khi nào có thể phục hồi.
```

Không trộn sơ đồ của hàng đợi công việc với sơ đồ tiến trình nếu mục tiêu chỉ là quyết định nhận yêu cầu.

### Bước 2. Liệt kê các trạng thái có ý nghĩa

Một danh sách tối thiểu có thể là `Starting`, `Ready`, `Serving`, `Stopping`, `Stopped`, `Failed`. Chỉ thêm `Degraded`, `Paused`, `Restarting` khi chúng làm thay đổi hành vi, trách nhiệm hoặc cách phản ứng.

Đối với từng trạng thái, ghi **dấu hiệu đã vào trạng thái** và **những thao tác được phép**.

### Bước 3. Vẽ các sự kiện chuyển

Dùng nhãn có thể nhận diện: `init_succeeded`, `init_failed`, `request_received`, `shutdown_requested`, `grace_period_expired`. Tránh nhãn mơ hồ như “có vấn đề” hoặc “xong” nếu chúng không cho biết điều kiện cụ thể.

### Bước 4. Bổ sung nhánh lỗi và đường dừng

Tự hỏi: lỗi nạp thì sao, lỗi khởi tạo thì sao, đang chạy bị mất phụ thuộc thì sao, đang dừng bị quá hạn thì sao? Sơ đồ không nhất thiết mô tả mọi lỗi hệ thống nhưng phải thể hiện những nhánh **ảnh hưởng tới hợp đồng vòng đời**.

### Bước 5. Gán người chịu trách nhiệm

Dùng ma trận: ai phát tín hiệu, ai xử lý, ai cập nhật trạng thái, ai phục hồi nếu lỗi? Nếu quá nhiều ô ghi “runtime”, hãy tìm rõ đó là **hệ điều hành**, **host**, **thư viện hỗ trợ** hay **logic ứng dụng**.

### Bước 6. Định nghĩa tín hiệu quan sát

Mỗi giai đoạn quan trọng nên có dấu hiệu kiểm chứng: sự kiện khởi tạo, phản hồi health, trạng thái công việc, mã lỗi, kết quả đóng tiến trình hoặc bản ghi khôi phục. Không thể dựa vào một dòng log ngẫu nhiên để xác minh tất cả chuyển trạng thái.

### Bước 7. Kiểm chứng bằng các đường đi điển hình và đường lỗi

Duyệt thử các hành trình: thành công, sai cấu hình, mất phụ thuộc, yêu cầu dừng, bị buộc dừng, restart. Nếu một hành trình không thể đi từ điểm bắt đầu đến một trạng thái cuối rõ ràng, sơ đồ có thể đang thiếu chuyển trạng thái hoặc thiếu chính sách.

## 13. Checklist để đánh giá sơ đồ trước khi sử dụng

| Câu hỏi kiểm tra | Dấu hiệu hoàn thành |
| --- | --- |
| Đối tượng có được định nghĩa rõ? | Ghi tiến trình, dịch vụ, công việc, luồng hay mô-đun. |
| Ranh giới bắt đầu/kết thúc có rõ? | Có điểm vào và trạng thái cuối hợp lý. |
| Trạng thái có mang ý nghĩa kiểm chứng được? | Có điều kiện vào/ra và dấu hiệu quan sát. |
| Mũi tên có nhãn trigger/guard khi cần? | Không phụ thuộc vào suy đoán của người đọc. |
| Có nhánh lỗi đủ quan trọng? | Phân biệt lỗi trước khởi tạo với lỗi khi hoạt động. |
| Có đường dừng và quá hạn dừng? | Không mặc định mã cleanup luôn được chạy. |
| Có phân biệt process, service và work item? | Không coi lỗi một yêu cầu là lỗi toàn bộ hệ thống. |
| Trách nhiệm có người/cơ chế rõ? | Xác định host/OS, loader, runtime, ứng dụng, điều phối. |
| Restart có tạo lần chạy mới? | Không vẽ tiến trình đã chết quay lại trạng thái đang chạy như chưa từng kết thúc. |
| Có tiêu chí phục hồi công việc dở dang? | Không thử lại mù quáng khi kết quả chưa xác định. |
| Mức độ chi tiết phù hợp người đọc? | Sơ đồ tổng quan ngắn, trường hợp phức tạp có sơ đồ con. |

**Mẹo thực dụng:** nếu một trạng thái chỉ tồn tại vì một hành động ngắn không có ý nghĩa quan sát hoặc quyết định, hãy cân nhắc đưa hành động ấy lên nhãn chuyển trạng thái. Ngược lại, nếu “đang dừng” có thể kéo dài và ảnh hưởng quyết định điều phối, nó xứng đáng là một trạng thái riêng.

## 14. Từ sơ đồ sang kiểm thử

Sơ đồ vòng đời có giá trị nhất khi chuyển được thành những tình huống kiểm thử mà người vận hành và người phát triển thống nhất về kết quả mong đợi.

| Kịch bản | Thiết lập | Điều cần quan sát |
| --- | --- | --- |
| Khởi chạy thành công | Cấu hình, phụ thuộc và tài nguyên phù hợp. | Đi qua khởi tạo, công bố readiness đúng lúc. |
| Sai cấu hình | Thiếu cấu hình bắt buộc. | Báo lỗi khởi tạo; không tuyên bố sẵn sàng sai. |
| Thiếu thư viện/ảnh không tương thích | Môi trường không đáp ứng điều kiện nạp. | Lỗi từ bộ nạp hoặc host trước khi logic ứng dụng hoạt động. |
| Tác vụ bình thường | Có công việc hợp lệ. | Nhận, xử lý và xác nhận kết quả theo hợp đồng. |
| Một công việc sai dữ liệu | Gửi đầu vào không hợp lệ. | Công việc bị từ chối; dịch vụ không bị kết thúc nếu lỗi được coi là cục bộ. |
| Phụ thuộc gián đoạn | Ngắt dịch vụ phụ thuộc trong lúc chạy. | Suy giảm, báo lỗi hoặc chuyển trạng thái theo thiết kế. |
| Dừng có kiểm soát | Gửi yêu cầu dừng khi còn công việc. | Ngừng nhận việc mới, công việc dở dang được xử lý theo chính sách. |
| Dừng quá hạn | Cố tình tạo tác vụ kéo dài quá thời hạn. | Bộ điều phối áp dụng hành động quá hạn đã công bố. |
| Dừng đột ngột | Mô phỏng sự cố trong môi trường thử nghiệm phù hợp. | Lần chạy mới phát hiện và xử lý tồn đọng theo chính sách. |
| Restart | Cấu hình cơ chế khởi chạy lại. | Run ID mới, khởi tạo lại, khôi phục hoặc phân loại công việc dở dang. |

### 14.1. Kiểm tra bất biến vòng đời

Ngoài từng đường đi, nên kiểm tra những **bất biến** (*invariants*) mà hợp đồng yêu cầu, ví dụ:

- Khi readiness là `true`, mọi điều kiện tiếp nhận công việc bắt buộc đều thỏa.
- Sau khi vào `Draining`, không tiếp nhận công việc mới ngoài những ngoại lệ đã công bố.
- Một công việc chỉ được công bố `Succeeded` khi các tác động cần thiết đã hoàn tất theo mức bảo đảm quy định.
- Một lần chạy đã `Terminated` không còn được báo là đang phục vụ.
- Nếu restart, hệ thống có thể phân biệt trạng thái của lần chạy cũ và lần chạy mới.

Các bất biến này cần được điều chỉnh theo hệ thống cụ thể. Chẳng hạn, một dịch vụ suy giảm có thể vẫn nhận một số loại yêu cầu nếu hợp đồng nói rõ chức năng nào được hỗ trợ.

### 14.2. Ghi nhật ký theo chuyển trạng thái

Một cách tổ chức sự kiện dễ đọc:

```text
run_id=R17 state=STARTING event=run_requested
run_id=R17 state=INITIALIZING event=image_loaded
run_id=R17 state=READY event=init_succeeded
run_id=R17 state=SERVING event=first_request_accepted
run_id=R17 state=DRAINING event=shutdown_requested
run_id=R17 state=TERMINATED event=graceful_exit
```

Đây là ví dụ định dạng log, không phải chuẩn chung. Trong hệ thống thật, sự kiện cần đủ dấu thời gian, phạm vi và định danh tương quan phù hợp; log không nên chứa dữ liệu nhạy cảm. Việc không có dòng `TERMINATED` không tự chứng minh tiến trình còn sống, vì dừng cưỡng bức có thể ngăn log cuối được ghi.

## 15. Các lỗi thường gặp khi vẽ sơ đồ vòng đời

**Lỗi 1 — Vẽ đường thẳng và quên thất bại.** Sơ đồ `Start → Running → Done` không cho biết điều gì xảy ra nếu không nạp được, cấu hình sai, hết bộ nhớ hoặc bị ngừng cưỡng bức. Hãy thêm những nhánh ảnh hưởng đến quyết định vận hành.

**Lỗi 2 — Nhầm “tiến trình đã tạo” với “ứng dụng sẵn sàng”.** Sự tồn tại của PID/handle chưa cho thấy khởi tạo đã thành công. Hãy có điều kiện readiness riêng nếu cần.

**Lỗi 3 — Xem mọi lỗi yêu cầu là lỗi tiến trình.** Một yêu cầu trả lỗi hợp lệ có thể là kết quả bình thường của dịch vụ. Hãy tách vòng đời công việc khỏi vòng đời dịch vụ.

**Lỗi 4 — Xem dừng là tức thời.** Dừng có kiểm soát có thể cần thời gian để hoàn tất hoặc hủy công việc. Hãy thêm trạng thái dừng và cơ chế quá hạn nếu có.

**Lỗi 5 — Cho rằng luôn chạy được cleanup.** Mất nguồn và chấm dứt cưỡng bức có thể bỏ qua mã ứng dụng. Trách nhiệm phục hồi cần đặt ở nơi vẫn hoạt động sau sự cố.

**Lỗi 6 — Ghi “runtime chịu trách nhiệm” cho mọi dòng.** Cần nói rõ trách nhiệm nằm ở CPU, hệ điều hành, host, loader, thư viện hỗ trợ hay ứng dụng. Những lớp này có thể phân bổ khác nhau theo nền tảng.

**Lỗi 7 — Coi restart là quay lại một tiến trình đã chết.** Một lần chạy mới thường có trạng thái và danh tính khác; dữ liệu muốn giữ phải được lưu theo cơ chế thích hợp.

**Lỗi 8 — Đưa mọi chi tiết kỹ thuật vào một hình.** Sơ đồ khởi chạy, xử lý request và scheduler sẽ trở nên khó đọc nếu gộp cả ba vào một hình duy nhất. Hãy tách theo ranh giới.

**Lỗi 9 — Gắn trạng thái theo cảm tính mà không có bằng chứng.** `Ready`, `Failed` hoặc `Recovered` phải có tiêu chí rõ để người khác kiểm tra được.

**Lỗi 10 — Đồng nhất kết thúc tiến trình với kết thúc tác động.** Dữ liệu đã ghi hoặc yêu cầu đã gửi có thể tồn tại sau khi tiến trình chết. Hãy định nghĩa rõ kết quả cuối của **công việc**.

## 16. Bài tập áp dụng

### Bài tập A — Sơ đồ chương trình xử lý tệp

Một công cụ được gọi mỗi đêm để đọc tệp dữ liệu và tạo báo cáo. Có thể xảy ra lỗi định dạng, thiếu quyền ghi hoặc mất nguồn lúc tạo tệp.

Yêu cầu:

1. Chọn đối tượng của sơ đồ: một lần chạy công cụ hay một báo cáo được tạo?
2. Vẽ các trạng thái chính, ít nhất một nhánh thành công và ba nhánh lỗi.
3. Xác định trách nhiệm của bên lên lịch, hệ điều hành/bộ nạp, ứng dụng và hệ thống lưu trữ.
4. Nêu điều kiện để báo cáo được công bố là hoàn chỉnh.
5. Xác định cách lần chạy sau nhận diện dữ liệu dang dở.

**Gợi ý đối chiếu:** nếu chọn “một lần chạy”, có thể vẽ `Requested → Loading → Initializing → Processing → Publishing → Terminated`, thêm các trạng thái lỗi ở nạp, xử lý và công bố. Nếu chọn “báo cáo”, cần vòng đời của tạo tác đầu ra như `Pending → Building → Published/Failed`. Hai sơ đồ phục vụ hai câu hỏi khác nhau; có thể dùng chung một bảng trách nhiệm.

### Bài tập B — Dịch vụ đang dừng giữa nhiều yêu cầu

Một dịch vụ có 20 yêu cầu đang chạy. Bộ điều phối ra lệnh dừng và cho một khoảng thời gian xử lý trước khi kết thúc cưỡng bức.

Yêu cầu:

1. Biểu diễn trạng thái `Serving`, `Draining`, `Terminated` và `Failed` nếu cần.
2. Định nghĩa điều kiện không nhận thêm yêu cầu mới.
3. Xác định ai quyết định quá hạn và ai thực hiện chấm dứt cưỡng bức.
4. Mô tả trạng thái những yêu cầu đã thực hiện được một phần.
5. Chọn tín hiệu nào chứng minh service đã sẵn sàng **trước** yêu cầu dừng.

**Gợi ý đối chiếu:** readiness và liveness không nhất thiết giống nhau. `Draining` có thể tiếp tục xử lý yêu cầu cũ dù đã ngừng nhận yêu cầu mới. Hết thời hạn dừng có thể làm mất cơ hội cleanup; tính đúng đắn của các yêu cầu dở dang phải dựa vào quy tắc lưu trạng thái và phục hồi.

### Bài tập C — Xác định vai trò khi lỗi khởi động

Một ứng dụng không xuất hiện log nghiệp vụ sau khi được yêu cầu chạy. Bộ quản lý báo “không tìm được một thư viện cần thiết”.

Hãy trả lời: sơ đồ đang dừng ở giai đoạn nào, bên nào có trách nhiệm trực tiếp, ứng dụng có nên báo `Ready` không và nên kiểm tra chứng cứ nào trước tiên?

**Gợi ý đối chiếu:** lỗi có thể nằm ở nạp/liên kết động, trước khi điểm chính của ứng dụng nhận điều khiển. Cần kiểm tra tạo tác, phụ thuộc và quy tắc tìm kiếm thư viện của môi trường; không dùng sự vắng mặt của log ứng dụng làm bằng chứng ứng dụng đã tới `Ready`.

## Ghi nhớ

- Muốn vẽ vòng đời chính xác, trước tiên phải xác định **đối tượng và ranh giới** của sơ đồ.
- Mỗi trạng thái phải có ý nghĩa; mỗi chuyển trạng thái quan trọng cần **trigger, guard, tác động, chủ thể và bằng chứng**.
- **Khởi chạy, nạp, khởi tạo, sẵn sàng và xử lý** là các giai đoạn khác nhau về trách nhiệm, dù có thể chồng lấp trong hệ thống thực.
- **Tiến trình, dịch vụ và công việc** có thể có các vòng đời lồng nhau; lỗi ở cấp dưới không nhất thiết làm kết thúc cấp trên.
- **Dừng có kiểm soát** cần mô tả điều kiện ngừng nhận việc, giải quyết tác vụ dở dang và thời hạn; **dừng cưỡng bức** không bảo đảm chạy mã dọn dẹp.
- **Khởi động lại** thường tạo lần chạy mới; **phục hồi trạng thái** cần cơ chế và hợp đồng riêng.
- Bảng trách nhiệm giúp tách vai trò của **bên yêu cầu, hệ điều hành/host, bộ nạp, runtime hỗ trợ, ứng dụng, bộ điều phối và phụ thuộc**.
- Một sơ đồ hữu ích phải hỗ trợ được cả **giao tiếp thiết kế, chẩn đoán lỗi và kiểm thử hành vi quan sát** trong runtime của phần mềm nói chung.
