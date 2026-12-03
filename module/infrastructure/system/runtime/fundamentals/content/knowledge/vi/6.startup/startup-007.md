# Khởi tạo sớm, khởi tạo lười và ảnh hưởng đến lần sử dụng đầu tiên

## Mục tiêu học tập

Trong chương **Khởi động** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt **khởi tạo sớm (eager/early initialization)** với **khởi tạo lười (lazy initialization)** theo thời điểm một thành phần được chuẩn bị để sử dụng.
2. Theo dõi tác động của mỗi chiến lược lên thời gian khởi động, độ trễ lần sử dụng đầu tiên, bộ nhớ, tài nguyên và cách phát hiện lỗi.
3. Nhận biết quan hệ giữa khởi tạo, nạp dữ liệu, cấp phát, đánh giá biểu thức và kết nối tới dịch vụ.
4. Phân tích tình huống nhiều tác vụ cùng yêu cầu một tài nguyên chưa khởi tạo, bao gồm đồng bộ, lỗi và thử lại.
5. Chọn thời điểm khởi tạo phù hợp dựa trên yêu cầu vận hành, thay vì mặc định một chiến lược luôn tốt hơn chiến lược còn lại.

> **Phạm vi:** Runtime trong bài là môi trường thực thi **của chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Khởi tạo sớm và khởi tạo lười có thể được áp dụng cho cấu hình, bộ nhớ, thư viện, kết nối, cache, thiết bị hoặc dịch vụ; không yêu cầu phải có VM, JIT, GC hay một framework cụ thể.

## 1. Khởi tạo là gì?

**Khởi tạo (initialization)** là quá trình đưa một thành phần từ trạng thái chưa sẵn sàng sang trạng thái có thể được sử dụng theo một hợp đồng xác định. Tùy thành phần, quá trình đó có thể bao gồm:

- Đọc và kiểm tra cấu hình.
- Cấp phát vùng nhớ, tạo cấu trúc dữ liệu và đặt giá trị ban đầu.
- Nạp hoặc giải mã dữ liệu cần thiết.
- Thiết lập bảng tra cứu, cache, chỉ mục hoặc metadata.
- Mở tệp, thiết lập kết nối, xác thực với dịch vụ ngoài.
- Khởi động worker, scheduler, thiết bị hoặc thành phần runtime phụ trợ.
- Kiểm tra điều kiện hoạt động và công bố trạng thái sẵn sàng.

Một biến có giá trị mặc định chưa chắc có nghĩa toàn bộ thành phần đã khởi tạo. Ví dụ, đối tượng kết nối có thể đã được cấp phát nhưng chưa kết nối; cache có thể đã được tạo nhưng chưa nạp dữ liệu; một dịch vụ có thể đã mở cổng nhưng chưa sẵn sàng xử lý yêu cầu.

Vì vậy, khi nói “thành phần X đã khởi tạo”, cần hỏi **điều kiện nào chứng minh X thực sự dùng được?** Trạng thái đó phải được định nghĩa theo nhu cầu của thành phần.

### Các thời điểm có thể khởi tạo

| Thời điểm | Ví dụ | Câu hỏi vận hành |
| --- | --- | --- |
| **Khi tạo tạo tác / build** | Sinh bảng hằng, tiền tính dữ liệu, đóng gói tài nguyên | Chi phí đã chuyển sang giai đoạn build hay triển khai? |
| **Khi nạp chương trình** | Loader ánh xạ vùng nhớ, giải quyết liên kết, chuẩn bị dữ liệu tĩnh | Thành phần nào được chuẩn bị trước khi entry point chạy? |
| **Khi tiến trình hoặc runtime bắt đầu** | Đọc cấu hình, khởi động scheduler, tạo pool dùng chung | Thời gian khởi động và điều kiện ready là gì? |
| **Khi tạo đối tượng / thành phần** | Chuẩn bị bộ phân tích, tạo cấu trúc dữ liệu | Có tạo nhiều lần cho cùng một loại tài nguyên không? |
| **Khi lần đầu cần dùng** | Nạp mô hình lớn, mở kết nối, xây cache | Lần sử dụng đầu tiên phải chờ bao lâu? |
| **Khi một tính năng được yêu cầu** | Tải plugin, khởi tạo module tùy chọn | Nếu tính năng không được dùng thì có tránh được chi phí không? |
| **Định kỳ hoặc khi điều kiện thay đổi** | Làm mới token, tái tạo kết nối, cập nhật cache | Đây là khởi tạo ban đầu hay một chu kỳ làm mới? |

Một hệ thống có thể dùng nhiều mốc cùng lúc. Chẳng hạn, cấu trúc pool được tạo khi startup, còn kết nối thực tế chỉ mở khi có yêu cầu; cấu hình được đọc sớm nhưng chứng thư của một tính năng hiếm dùng được nạp lười.

## 2. Khởi tạo sớm (eager initialization)

**Khởi tạo sớm** là chuẩn bị thành phần trước khi có yêu cầu sử dụng cụ thể, thường trong giai đoạn khởi động hoặc lúc tạo thành phần cha.

Ví dụ: khi một dịch vụ khởi động, nó đọc cấu hình, kiểm tra định dạng, tạo cấu trúc dữ liệu, xác thực kết nối bắt buộc và chỉ báo ready sau khi các bước thiết yếu hoàn tất.

```text
Khởi động tiến trình
    -> đọc cấu hình
    -> kiểm tra cấu hình
    -> tạo tài nguyên dùng chung
    -> kiểm tra phụ thuộc bắt buộc
    -> công bố trạng thái ready
    -> nhận yêu cầu
```

### Ưu điểm

- **Phát hiện lỗi sớm:** cấu hình sai, thiếu tệp hoặc không truy cập được phụ thuộc bắt buộc có thể được phát hiện trước khi nhận lưu lượng.
- **Lần sử dụng đầu tiên dễ dự đoán hơn:** phần lớn chi phí chuẩn bị đã được thực hiện ở startup.
- **Trạng thái phụ thuộc được kiểm tra tập trung:** có thể từ chối khởi động nếu một điều kiện thiết yếu không được đáp ứng.
- **Giảm tranh chấp lúc có yêu cầu đồng thời đầu tiên:** tài nguyên dùng chung đã được chuẩn bị trước khi nhiều tác vụ cùng đòi tạo.
- **Đơn giản hóa một số đường xử lý:** handler có thể giả định những thành phần đã được xác nhận ready.

### Chi phí và rủi ro

- **Startup lâu hơn:** tiến trình phải chờ toàn bộ công việc khởi tạo sớm cần thiết.
- **Tốn tài nguyên dù chưa dùng:** dữ liệu, bộ nhớ, kết nối hoặc worker của tính năng hiếm dùng vẫn có thể được tạo.
- **Tăng phạm vi lỗi khởi động:** một thành phần tùy chọn bị lỗi có thể khiến toàn dịch vụ không khởi động nếu thiết kế phụ thuộc quá chặt.
- **Tăng thời gian rollout hoặc phục hồi:** mỗi instance mới phải lặp lại quá trình chuẩn bị.
- **Khởi tạo quá nhiều cùng lúc có thể tạo tải đột biến:** nhiều instance cùng khởi động có thể đồng thời đọc dữ liệu lớn, mở kết nối hoặc gọi dịch vụ ngoài.

Khởi tạo sớm không có nghĩa phải làm **mọi thứ** trước khi nhận yêu cầu. Chỉ nên đưa vào giai đoạn bắt buộc những thành phần mà dịch vụ không thể hoạt động đúng nếu thiếu chúng, hoặc những thành phần cần được chuẩn bị để đáp ứng giới hạn độ trễ.

## 3. Khởi tạo lười (lazy initialization)

**Khởi tạo lười** trì hoãn việc chuẩn bị một thành phần cho đến khi có nhu cầu thực sự. Trước lần sử dụng đầu tiên, hệ thống giữ một trạng thái chưa khởi tạo hoặc một đối tượng đại diện; khi có yêu cầu, nó mới tạo tài nguyên và chuyển thành trạng thái sẵn sàng.

```text
Khởi động tiến trình
    -> thiết lập đường xử lý tối thiểu
    -> công bố ready theo hợp đồng đã chọn
    -> nhận yêu cầu
    -> lần đầu cần thành phần X
    -> khởi tạo X
    -> sử dụng X
    -> các lần sau dùng X đã sẵn sàng
```

Ví dụ: một dịch vụ có chức năng xuất báo cáo hiếm dùng. Bộ tạo báo cáo cần tải bộ quy tắc và dựng chỉ mục lớn. Nếu khởi tạo ngay khi tiến trình bắt đầu, tất cả instance đều tốn bộ nhớ và thời gian, kể cả instance không bao giờ xuất báo cáo. Khởi tạo lười chỉ thực hiện công việc đó khi có yêu cầu báo cáo đầu tiên.

### Ưu điểm

- **Giảm công việc lúc startup:** có thể đưa dịch vụ vào hoạt động nhanh hơn nếu thành phần trì hoãn không thuộc điều kiện ready.
- **Tiết kiệm tài nguyên cho tính năng không dùng:** không phải tạo cấu trúc lớn hoặc mở kết nối khi không cần.
- **Phù hợp với module tùy chọn:** chỉ nạp plugin, driver, dữ liệu hoặc bộ xử lý khi chức năng liên quan được gọi.
- **Phân bổ chi phí theo nhu cầu:** instance xử lý ít loại công việc có thể không phải trả chi phí cho mọi khả năng.

### Chi phí và rủi ro

- **Lần đầu dùng có thể chậm:** người gọi đầu tiên chịu chi phí tạo, nạp, kiểm tra hoặc kết nối.
- **Lỗi xuất hiện muộn:** thiếu tệp, cấu hình sai hoặc không có quyền có thể chỉ lộ ra khi tính năng được gọi.
- **Nhiều tác vụ có thể cùng khởi tạo:** nếu không đồng bộ, hệ thống có thể tạo trùng tài nguyên hoặc công bố trạng thái chưa hoàn chỉnh.
- **Độ trễ khó dự đoán hơn:** yêu cầu đầu tiên sau thời gian nhàn rỗi có thể phải khởi tạo lại hoặc làm mới tài nguyên.
- **Đường xử lý phức tạp hơn:** cần quản lý trạng thái chưa khởi tạo, đang khởi tạo, thành công, thất bại và thử lại.

Khởi tạo lười **không tự động đồng nghĩa** với khởi tạo đúng một lần. Nếu nhiều tác vụ cùng truy cập, cần một cơ chế phối hợp để đảm bảo chỉ công bố một kết quả hợp lệ hoặc xử lý an toàn nhiều lần tạo.

## 4. So sánh hai chiến lược

| Tiêu chí | Khởi tạo sớm | Khởi tạo lười |
| --- | --- | --- |
| Thời điểm chuẩn bị | Trước nhu cầu sử dụng cụ thể | Khi có nhu cầu đầu tiên hoặc khi cần lại |
| Thời gian startup | Thường dài hơn | Có thể ngắn hơn |
| Độ trễ lần sử dụng đầu | Thường thấp hơn nếu đã chuẩn bị đầy đủ | Có thể cao do gánh chi phí khởi tạo |
| Tài nguyên không dùng | Có thể vẫn bị tiêu thụ | Có thể tránh được |
| Phát hiện lỗi | Có xu hướng sớm hơn | Có thể muộn hơn |
| Đồng bộ | Thường tập trung trong startup; vẫn cần phối hợp nếu khởi tạo song song | Cần xử lý cạnh tranh khi nhiều tác vụ cùng yêu cầu |
| Vận hành | Ready có thể mang nghĩa nhiều phụ thuộc đã kiểm tra | Cần định nghĩa ready có bao gồm thành phần trì hoãn không |
| Phù hợp khi | Thành phần thiết yếu, cần độ trễ ổn định hoặc cần fail-fast | Thành phần tùy chọn, đắt đỏ, ít dùng hoặc khó xác định trước nhu cầu |

Không có chiến lược tốt nhất trong mọi tình huống. Quyết định phụ thuộc vào **độ quan trọng của thành phần, tần suất sử dụng, chi phí khởi tạo, ngân sách tài nguyên, yêu cầu độ trễ và cách xử lý lỗi**.

## 5. Tác động đến startup và lần sử dụng đầu tiên

Tách thời gian thành các thành phần giúp tránh kết luận sai:

```text
Tổng thời gian từ lúc tiến trình bắt đầu đến lúc xử lý được yêu cầu
  = thời gian chuẩn bị bắt buộc
  + thời gian chờ sẵn sàng
  + thời gian xử lý yêu cầu


Nếu có khởi tạo lười trong đường xử lý:
  thời gian phản hồi lần đầu
  = thời gian chờ/điều phối
  + chi phí khởi tạo thành phần
  + thời gian xử lý nghiệp vụ
```

Ví dụ giả định:

| Khoản thời gian | Khởi tạo sớm | Khởi tạo lười |
| --- | ---: | ---: |
| Startup của tiến trình | 900 ms | 300 ms |
| Khởi tạo bộ phân tích khi cần | 0 ms trong request | 500 ms ở request đầu |
| Xử lý nghiệp vụ | 100 ms | 100 ms |
| Tổng từ lúc process bắt đầu đến ready | 900 ms | 300 ms |
| Phản hồi request đầu sau ready | 100 ms | 600 ms |

Số liệu chỉ minh họa việc **chuyển chi phí từ startup sang lần sử dụng đầu**, không chứng minh tổng chi phí CPU hay độ trễ trung bình giảm. Nếu mọi request đều cần bộ phân tích, khởi tạo lười có thể chỉ khiến request đầu chậm thêm. Nếu chỉ 1% request dùng tính năng, việc trì hoãn có thể tiết kiệm nhiều tài nguyên trên phần lớn instance.

### Nhìn trên dòng thời gian

```mermaid
flowchart LR
    subgraph E["Khởi tạo sớm"]
        E0["Process start"] --> E1["Chuẩn bị X"]
        E1 --> E2["Ready"]
        E2 --> E3["Request đầu: dùng X"]
    end
    subgraph L["Khởi tạo lười"]
        L0["Process start"] --> L1["Ready tối thiểu"]
        L1 --> L2["Request đầu: tạo X"]
        L2 --> L3["Dùng X"]
    end
```

Đối với một hệ thống có nhiều instance, nên đo cả **thời gian khởi động đến ready**, **thời gian phản hồi lần đầu**, **phân vị độ trễ (p50/p95/p99)** và **tỷ lệ yêu cầu thực sự cần thành phần**. Một giá trị trung bình có thể che mất đuôi độ trễ rất cao của request đầu.

## 6. Khởi tạo sớm/lười không đồng nghĩa với các khái niệm gần tên

Các thuật ngữ sau liên quan nhưng nói về những việc khác nhau:

| Khái niệm | Câu hỏi nó trả lời | Quan hệ với khởi tạo |
| --- | --- | --- |
| **Lazy initialization** | Khi nào tạo và chuẩn bị một thành phần? | Trực tiếp là chủ đề bài này |
| **Lazy loading** | Khi nào nạp mã, tệp, module hoặc dữ liệu vào bộ nhớ? | Có thể là một bước của khởi tạo lười, nhưng nạp xong chưa chắc đã khởi tạo xong |
| **Lazy evaluation** | Khi nào tính giá trị của một biểu thức? | Có thể trì hoãn tính toán; không nhất thiết tạo một tài nguyên hay thành phần dùng chung |
| **On-demand allocation** | Khi nào cấp phát vùng nhớ? | Cấp phát có thể xảy ra trước hoặc trong quá trình khởi tạo; có thể cấp phát nhưng chưa chuẩn bị dữ liệu |
| **Caching / memoization** | Có lưu kết quả để tái sử dụng không? | Có thể được dùng sau khởi tạo lười; không phải bản thân việc khởi tạo |
| **Prewarming / preloading** | Có chủ động chuẩn bị trước nhu cầu không? | Là cách giảm chi phí lần đầu, thường bổ sung cho chiến lược lười |
| **Refresh / reinitialization** | Khi nào làm mới hoặc tạo lại thành phần đã có? | Là chu kỳ sau khởi tạo ban đầu; cần chính sách riêng |

Ví dụ: một thư viện được lazy-loaded khi tính năng được gọi. Sau khi nạp, thư viện vẫn phải đọc cấu hình, tạo cache và mở kết nối. **Nạp module hoàn tất không chứng minh mọi dịch vụ của module đã sẵn sàng.**

Ngược lại, một vùng nhớ có thể được cấp phát từ startup nhưng dữ liệu lớn chỉ được đọc khi truy cập lần đầu. Đây là cấp phát sớm kết hợp nạp/khởi tạo dữ liệu lười.

## 7. Khởi tạo theo đồ thị phụ thuộc

Một thành phần thường cần thành phần khác trước khi có thể sử dụng:

```mermaid
flowchart TB
    C["Đọc cấu hình"] --> P["Tạo pool kết nối"]
    S["Nạp schema / quy tắc"] --> V["Bộ kiểm tra dữ liệu"]
    P --> A["API nhận yêu cầu"]
    V --> A
    L["Logger"] --> A
    A --> R["Phục vụ request"]
```

Nếu tất cả được khởi tạo sớm, startup cần hoàn tất các nhánh bắt buộc trước khi API ready. Nếu một nhánh tùy chọn được khởi tạo lười, API có thể ready trước nhưng phải có quy tắc xử lý khi nhánh đó chưa sẵn sàng.

### Phân loại phụ thuộc

- **Bắt buộc để phục vụ mọi yêu cầu:** nếu không có, dịch vụ không thể hoạt động đúng. Thường nên kiểm tra/khởi tạo trước khi báo ready.
- **Bắt buộc cho một nhóm chức năng:** có thể trì hoãn đến lúc chức năng đó được bật hoặc gọi, nhưng cần báo lỗi rõ ràng nếu không thể chuẩn bị.
- **Tùy chọn:** có thể giữ không khởi tạo; nếu tính năng không dùng, không cần trả chi phí.
- **Có thể thay thế hoặc dự phòng:** cần chính sách chọn nguồn chính/phụ và chuyển đổi khi một nguồn lỗi.

Không nên coi mọi phụ thuộc trong đồ thị đều có cùng mức quan trọng. Nếu một dịch vụ báo ready trong khi phụ thuộc thiết yếu chưa sẵn sàng, lời hứa readiness sẽ không đúng. Ngược lại, bắt tất cả phụ thuộc tùy chọn phải hoạt động có thể làm giảm khả năng phục vụ không cần thiết.

### Chu kỳ phụ thuộc

Nếu A cần B để khởi tạo nhưng B lại cần A, hệ thống có thể rơi vào **phụ thuộc vòng**. Tùy cơ chế, điều này có thể gây lỗi khởi tạo, truy cập trạng thái chưa hoàn tất hoặc deadlock. Cách giải quyết thường là tách phần cấu hình/định nghĩa khỏi phần khởi tạo tài nguyên, thay đổi thứ tự phụ thuộc hoặc đưa một giao diện trung gian vào giữa. Khởi tạo lười có thể trì hoãn thời điểm gặp chu kỳ, nhưng **không tự loại bỏ chu kỳ**.

## 8. Khởi tạo lười khi có nhiều tác vụ đồng thời

Một tình huống quan trọng: nhiều task cùng gọi chức năng cần thành phần X trong khi X chưa được khởi tạo.

```mermaid
sequenceDiagram
    participant T1 as Task 1
    participant T2 as Task 2
    participant G as Cơ chế đồng bộ khởi tạo
    participant X as Thành phần X
    T1->>G: Yêu cầu lấy X
    T2->>G: Yêu cầu lấy X gần đồng thời
    G->>X: Một lần tạo được điều phối
    Note over T2,G: Task 2 chờ kết quả hoặc nhận cùng trạng thái
    X-->>G: Khởi tạo hoàn tất
    G-->>T1: Trả X đã sẵn sàng
    G-->>T2: Trả cùng X đã sẵn sàng
```

Nếu không có cơ chế phối hợp, các lỗi có thể xảy ra:

- **Tạo trùng:** nhiều task cùng tạo pool, cache hoặc kết nối, gây lãng phí và có thể vượt giới hạn.
- **Công bố quá sớm:** một task thấy tham chiếu X trước khi cấu hình hoặc dữ liệu của X được thiết lập đầy đủ.
- **Ghi đè lẫn nhau:** hai lần khởi tạo ghi vào cùng một vị trí hoặc tài nguyên dùng chung.
- **Rò rỉ tài nguyên:** một bản tạo trùng không được sử dụng nhưng không được đóng.
- **Đợi vô hạn:** task chờ kết quả từ một lần khởi tạo đã lỗi nhưng trạng thái không được cập nhật.

### Một mô hình trạng thái an toàn

Một thành phần khởi tạo lười có thể được mô hình hóa như sau:

```mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: tác vụ đầu tiên giành quyền khởi tạo
    Initializing --> Ready: chuẩn bị và kiểm tra thành công
    Initializing --> Failed: khởi tạo thất bại
    Failed --> Initializing: thử lại theo chính sách
    Failed --> Uninitialized: reset có kiểm soát
    Ready --> [*]: đóng theo vòng đời sở hữu
```

Các tác vụ đến trong trạng thái **Initializing** cần một hợp đồng rõ: chờ cùng kết quả, nhận một trạng thái “đang bận”, hoặc dùng một đường xử lý khác. Không nên để mỗi task tự phỏng đoán xem X đã sẵn sàng hay chưa.

### Pseudocode minh họa

Đoạn mã giả dưới đây thể hiện **ý tưởng đồng bộ**, không phải cú pháp của ngôn ngữ cụ thể:

~~~text
lấy_thành_phần_X():
    khóa_trạng_thái_X()
    lặp:
        nếu trạng_thái_X == READY:
            kết_quả = X
            mở_khóa
            trả_về kết_quả

        nếu trạng_thái_X == FAILED và chính_sách_không_cho_thử_lại:
            lỗi = lỗi_đã_lưu
            mở_khóa
            ném_lỗi

        nếu trạng_thái_X == INITIALIZING:
            đợi_điều_kiện_đến_khi_trạng_thái_thay_đổi()
            // thao tác đợi phải nhả và lấy lại khóa một cách nguyên tử
            tiếp_tục_lặp

        nếu trạng_thái_X == UNINITIALIZED hoặc chính_sách_cho_thử_lại:
            trạng_thái_X = INITIALIZING
            mở_khóa
            thoát_lặp

    thử:
        tạm = tạo_và_kiểm_tra_X()
        khóa_trạng_thái_X()
        X = tạm
        trạng_thái_X = READY
        mở_khóa
        thông_báo_các_tác_vụ_đang_đợi()
        trả_về X
    bắt_lỗi lỗi:
        đóng_tài_nguyên_tạm_nếu_có()
        khóa_trạng_thái_X()
        trạng_thái_X = FAILED
        lưu_lỗi_khởi_tạo(lỗi)
        mở_khóa
        thông_báo_các_tác_vụ_đang_đợi()
        ném_lỗi
~~~

Đây là phác thảo khái niệm; mã thực tế phải xử lý đầy đủ việc giải phóng khóa, hủy tác vụ đang đợi, timeout, exception và khả năng một tác vụ bị dừng trong lúc khởi tạo. Thao tác đợi phải kiểm tra lại điều kiện dưới cơ chế đồng bộ để tránh bỏ lỡ tín hiệu giữa lúc nhả khóa và bắt đầu chờ. **Không nên giữ khóa trạng thái trong suốt một thao tác I/O dài** nếu điều đó chặn các tác vụ khác hoặc gây deadlock. Cần dùng primitive đồng bộ phù hợp như once/initialization gate/future/promise theo nền tảng. Chính sách retry phải phân biệt lỗi tạm thời và lỗi xác định; khi retry, chỉ một tác vụ được quyền chuyển trạng thái sang INITIALIZING.

## 9. Lỗi, thử lại và tính nhất quán

Khởi tạo có thể thất bại do cấu hình sai, thiếu quyền, hết bộ nhớ, hết kết nối, tệp không tồn tại, phụ thuộc chưa sẵn sàng hoặc dữ liệu không hợp lệ.

| Chính sách | Cách hoạt động | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Fail-fast, dừng khởi động** | Không báo ready nếu thành phần bắt buộc không tạo được | Thành phần thiết yếu cho mọi chức năng | Phụ thuộc tạm thời có thể khiến toàn bộ instance không lên được |
| **Ghi nhớ lỗi (failure caching)** | Lưu trạng thái thất bại để lần sau nhận cùng lỗi | Lỗi xác định, chẳng hạn cấu hình sai | Sửa cấu hình rồi vẫn không tự phục hồi nếu không có reset/restart |
| **Thử lại có giới hạn** | Thử lại sau khoảng chờ, có deadline và số lần tối đa | Lỗi tạm thời, có khả năng tự phục hồi | Retry quá dày làm tăng tải; nhiều instance retry đồng loạt |
| **Cho phép tính năng suy giảm** | Báo ready cho phần cốt lõi, tính năng phụ trả lỗi hoặc dùng fallback | Thành phần tùy chọn | Phải nói rõ trạng thái với người dùng và giám sát |
| **Khởi tạo lại theo yêu cầu** | Đặt lại trạng thái và tạo lại sau lỗi hoặc khi cấu hình đổi | Tài nguyên có thể tái tạo an toàn | Có thể trùng tạo, mất dữ liệu hoặc đua với task đang sử dụng |

### Những câu hỏi phải trả lời trước khi retry

1. Lỗi là **tạm thời** hay **xác định**? Thiếu cấu hình bắt buộc không được giải quyết bằng retry vô hạn.
2. Thao tác tạo tài nguyên có **idempotent** không? Nếu lần đầu đã tạo một tài nguyên ngoài hệ thống nhưng phản hồi bị mất, lần thử lại có tạo bản thứ hai không?
3. Ai đang sử dụng bản cũ? Có cần đóng, drain hoặc đổi phiên bản nguyên tử không?
4. Tác vụ đang chờ có nhận cùng lỗi, được retry độc lập hay bị hủy?
5. Có giới hạn thời gian, số lần thử và độ trễ tăng dần (*backoff*) không?

Không nên công bố X là **Ready** cho đến khi các điều kiện được định nghĩa trong hợp đồng khởi tạo hoàn tất. Nếu khởi tạo nhiều bước, phải xử lý trường hợp bước 1 thành công nhưng bước 2 thất bại: đóng tài nguyên bước 1 hoặc giữ trạng thái phục hồi được.

## 10. Khởi tạo lười có thể làm thay đổi readiness

Giả sử dịch vụ có hai tính năng:

- API tra cứu là chức năng cốt lõi, cần cấu hình và kho dữ liệu chính.
- Chức năng xuất báo cáo cần một thư viện lớn và bộ quy tắc chỉ một số khách hàng sử dụng.

Một lựa chọn là khởi tạo sớm toàn bộ. Khi đó **ready** có thể đồng nghĩa cả hai tính năng đã sẵn sàng; đổi lại startup tốn nhiều thời gian và tài nguyên. Lựa chọn khác là khởi tạo sớm phần cốt lõi và khởi tạo lười bộ tạo báo cáo. Khi đó dịch vụ có thể ready sớm hơn, nhưng báo cáo đầu tiên cần chờ.

| Trạng thái | API tra cứu | Bộ tạo báo cáo | Có nên báo toàn dịch vụ ready? |
| --- | --- | --- | --- |
| Đang startup | Chưa sẵn sàng | Chưa khởi tạo | Không |
| Startup hoàn tất | Ready | Uninitialized | Có thể, nếu báo ready chỉ cam kết API cốt lõi |
| Request báo cáo đầu tiên | Ready | Initializing | API cốt lõi có thể tiếp tục; báo cáo phải chờ hoặc nhận trạng thái phù hợp |
| Bộ tạo báo cáo thành công | Ready | Ready | Có |
| Bộ tạo báo cáo thất bại | Ready | Failed | Có thể vẫn ready cho phần cốt lõi nếu chính sách cho phép tính năng suy giảm |

**Readiness phải phản ánh hợp đồng phục vụ thực tế.** Một endpoint “ready” chung không thể vừa tuyên bố mọi chức năng sẵn sàng vừa che giấu thành phần bắt buộc chưa khởi tạo. Có thể dùng trạng thái chi tiết theo chức năng hoặc tách health check theo vai trò.

## 11. Ví dụ ứng dụng

### Ví dụ A — Cấu hình và schema

Một chương trình cần cấu hình để biết endpoint, quyền truy cập và giới hạn. Việc đọc/kiểm tra cấu hình nền thường nên làm sớm vì hầu hết chức năng phụ thuộc vào nó. Ngược lại, schema chỉ dùng cho chức năng xuất báo cáo có thể được nạp khi báo cáo được yêu cầu.

**Lưu ý:** nếu cấu hình schema là bắt buộc cho mọi đường xử lý, trì hoãn nó chỉ làm lỗi xuất hiện muộn. Quyết định phải dựa vào dependency graph và định nghĩa ready.

### Ví dụ B — Pool kết nối

Một dịch vụ có thể tạo **đối tượng quản lý pool** ở startup, nhưng chỉ mở kết nối vật lý khi có nhu cầu hoặc duy trì một số kết nối tối thiểu. Hai mốc này khác nhau: pool đã được tạo không chứng minh đã có kết nối dùng được.

Nếu mọi request đầu tiên cùng cố mở kết nối, hệ thống có thể tạo đột biến. Có thể chuẩn bị trước một phần kết nối (*prewarm*) và giới hạn số lần mở đồng thời; phần còn lại tạo theo nhu cầu.

### Ví dụ C — Cache lớn hoặc mô hình dữ liệu

Cache có thể được dựng hoàn toàn ở startup nếu mọi request cần nó và dữ liệu nhỏ. Với một bộ chỉ mục hoặc mô hình lớn chỉ một số chức năng sử dụng, khởi tạo lười có thể giảm mức dùng bộ nhớ trên những instance không dùng chức năng đó.

Phải cân nhắc nguồn dữ liệu có thay đổi không, thời gian nạp, kiểm tra phiên bản, giới hạn bộ nhớ và cách xử lý khi nhiều request đầu tiên đến đồng thời.

### Ví dụ D — Tính năng plugin

Ứng dụng hỗ trợ nhiều plugin nhưng mỗi lần triển khai chỉ dùng một phần. Nạp và khởi tạo plugin theo yêu cầu giúp giảm chi phí ban đầu. Tuy nhiên, phải xác định rõ:

- Plugin nào là bắt buộc để tiến trình ready?
- Plugin lỗi có làm hỏng toàn tiến trình hay chỉ tắt tính năng đó?
- Có được nạp plugin mới trong khi các task khác đang chạy không?
- Khi dỡ plugin, làm sao bảo đảm không còn task dùng mã hoặc tài nguyên của nó?

### Ví dụ E — Thiết bị và firmware

Một thiết bị có nhiều ngoại vi, nhưng một số cảm biến chỉ cần ở chế độ đo chuyên biệt. Có thể khởi tạo thiết bị cốt lõi lúc boot, còn cảm biến tùy chọn chỉ được bật khi chế độ liên quan hoạt động. Cần lưu ý thiết bị có thể cần thời gian ổn định, hiệu chuẩn hoặc cấp nguồn; “đã bật” chưa chắc là “đã sẵn sàng đo”.

### Ví dụ F — Instance ngắn hạn hoặc serverless

Instance được tạo cho một đợt xử lý ngắn có thể phải cân bằng giữa thời gian cold start và độ trễ lần gọi đầu. Khởi tạo sớm mọi thứ làm cold start dài; khởi tạo lười có thể chuyển chi phí sang invocation đầu tiên. Prewarming hoặc giữ instance sống có thể giảm độ trễ nhưng tiêu tốn tài nguyên và cần quản lý trạng thái tồn tại qua nhiều invocation.

## 12. Chọn chiến lược bằng câu hỏi vận hành

Trước khi quyết định, hãy đánh giá:

| Câu hỏi | Nghiêng về khởi tạo sớm | Nghiêng về khởi tạo lười |
| --- | --- | --- |
| Thành phần có cần cho gần như mọi yêu cầu? | Có | Không |
| Lần sử dụng đầu có giới hạn độ trễ nghiêm ngặt? | Có | Có thể không, hoặc có thể prewarm |
| Chi phí khởi tạo lớn và ít người dùng? | Ít phù hợp | Phù hợp |
| Lỗi phải được phát hiện trước khi nhận lưu lượng? | Phù hợp | Cần kiểm tra riêng hoặc chủ động warm-up |
| Bộ nhớ/CPU lúc startup bị giới hạn? | Có thể gây áp lực | Có thể giảm áp lực ban đầu |
| Nhiều task có thể gọi đồng thời? | Chuẩn bị trước có thể giảm đua lúc đầu | Cần thiết kế đồng bộ và chia sẻ kết quả |
| Phụ thuộc ngoài có thể chưa sẵn sàng? | Có thể phải retry startup hoặc fail | Có thể trì hoãn, nhưng lỗi sẽ xuất hiện ở lần dùng |

Một chiến lược thường hữu ích là **kết hợp**:

1. Khởi tạo sớm cấu hình, kiểm tra hợp lệ, thành phần cốt lõi và tài nguyên cần cho mọi yêu cầu.
2. Khởi tạo lười các tính năng tùy chọn, cấu trúc lớn hoặc phụ thuộc hiếm dùng.
3. Prewarm các thành phần có chi phí lần đầu cao nhưng dự kiến sớm được dùng, theo lịch hoặc theo tải.
4. Định nghĩa rõ trạng thái *ready*, trạng thái từng tính năng và cách báo lỗi.
5. Đo startup và first-use latency để xác nhận quyết định bằng dữ liệu.

### Checklist trước khi đưa vào vận hành

- [ ] Đã phân loại thành phần nào bắt buộc, tùy chọn và có thể thay thế.
- [ ] Đã định nghĩa trạng thái “đã khởi tạo” bằng điều kiện có thể kiểm tra.
- [ ] Đã quyết định chi phí thuộc startup, lần sử dụng đầu hay giai đoạn prewarm.
- [ ] Đã bảo đảm nhiều task đồng thời không tạo trùng hoặc đọc trạng thái dở dang.
- [ ] Đã có chính sách lỗi, retry, timeout và reset.
- [ ] Đã xác định ai đóng tài nguyên và khi nào.
- [ ] Đã đo p50/p95/p99 của startup và lần sử dụng đầu trên tải thực tế.
- [ ] Đã kiểm tra tính năng tùy chọn lỗi có ảnh hưởng readiness của phần cốt lõi hay không.

## 13. Bài tập tự kiểm tra

**Câu 1.** Một dịch vụ có chức năng nén dữ liệu rất ít khi dùng. Nếu khởi tạo bộ nén ngay khi startup, có thể phải trả những chi phí nào?

**Gợi ý trả lời:** Thời gian khởi động, bộ nhớ, dữ liệu/bảng tra cứu và tài nguyên phụ trợ, dù chức năng không được gọi. Nếu bộ nén là tùy chọn, khởi tạo lười có thể phù hợp.

**Câu 2.** Một thành phần đã được cấp phát nhưng chưa đọc cấu hình và chưa kết nối dịch vụ ngoài. Có thể tuyên bố nó đã sẵn sàng không?

**Gợi ý trả lời:** Chỉ khi hợp đồng của thành phần không yêu cầu các bước đó. Nếu cần kết nối để sử dụng, mới cấp phát đối tượng là chưa đủ.

**Câu 3.** Hai task cùng truy cập một thành phần lazy. Vì sao một cờ boolean “đã khởi tạo” đơn giản có thể không đủ?

**Gợi ý trả lời:** Hai task có thể cùng thấy cờ false và cùng khởi tạo; một task khác có thể thấy cờ true trước khi dữ liệu được công bố hoàn chỉnh. Cần đồng bộ và quy tắc công bố trạng thái an toàn.

**Câu 4.** Một module đã được nạp thành công. Điều đó có đảm bảo các kết nối, cache và cấu trúc dữ liệu của module đã sẵn sàng không?

**Gợi ý trả lời:** Không. Lazy loading chỉ nói về thời điểm nạp; khởi tạo các tài nguyên bên trong có thể là bước khác.

**Câu 5.** Nếu một lỗi cấu hình xác định xảy ra trong lần khởi tạo lười đầu tiên, có nên retry liên tục không?

**Gợi ý trả lời:** Không. Cần phân biệt lỗi xác định với lỗi tạm thời, lưu nguyên nhân và áp dụng chính sách retry/reset phù hợp.

**Câu 6.** Dịch vụ báo ready khi phần cốt lõi đã sẵn sàng nhưng một tính năng tùy chọn chưa khởi tạo. Điều đó có sai không?

**Gợi ý trả lời:** Không nhất thiết. Điều kiện ready phải nêu rõ phạm vi cam kết. Tính năng tùy chọn cần trạng thái và cách báo lỗi riêng khi lần đầu được yêu cầu.

**Câu 7.** Nếu lần đầu sử dụng chậm nhưng các lần sau nhanh, cần đo thêm điều gì để xác định nguyên nhân?

**Gợi ý trả lời:** Đo riêng thời gian khởi tạo, thời gian xử lý nghiệp vụ, thời gian chờ, số lần nạp/kết nối, và so sánh phân vị độ trễ trước/sau warm-up.

## 14. Ghi nhớ

**Khởi tạo sớm** chuyển chi phí chuẩn bị về giai đoạn trước khi thành phần được yêu cầu; **khởi tạo lười** chuyển chi phí đó tới lần đầu có nhu cầu. Lựa chọn này ảnh hưởng đồng thời đến startup, first-use latency, tài nguyên, readiness, thời điểm phát hiện lỗi và đồng bộ giữa các tác vụ. Khởi tạo lười cần quản lý trạng thái và phối hợp khi có truy cập đồng thời; khởi tạo sớm cần kiểm soát chi phí và tránh chuẩn bị những thứ không bao giờ dùng.

Trong runtime của chương trình và phần mềm nói chung, một thiết kế thường kết hợp cả hai: **chuẩn bị sớm phần cốt lõi, trì hoãn phần tùy chọn, và chủ động prewarm nơi độ trễ lần đầu không chấp nhận được**. Quyết định cuối cùng phải dựa trên hợp đồng sử dụng, đồ thị phụ thuộc và số đo vận hành.
