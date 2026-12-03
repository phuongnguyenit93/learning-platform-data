# Bẫy bộ xử lý, lỗi truy cập bộ nhớ và giới hạn khả năng phục hồi

> **Chương:** Lỗi và phục hồi
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích cách bộ xử lý phát hiện điều kiện bất thường, cách hệ điều hành và runtime xử lý lỗi truy cập bộ nhớ, và vì sao một số lỗi có thể được khắc phục trong khi một số lỗi khiến trạng thái chương trình không còn đáng tin cậy.

## 1. Vì sao cần hiểu trap và lỗi truy cập bộ nhớ?

Trong lúc chạy, chương trình có thể thực hiện một lệnh không hợp lệ, truy cập vùng nhớ không được phép, chia cho 0, tràn stack hoặc chạm tới một trang nhớ chưa được nạp vào RAM. Bộ xử lý và hệ điều hành cần một cơ chế để tạm dừng luồng lệnh bình thường, chuyển quyền điều khiển tới thành phần có thể xử lý điều kiện đó.

Các cơ chế này thường được mô tả bằng những khái niệm như **exception**, **trap**, **fault**, **abort**, **page fault** và **access violation**. Tên gọi và ranh giới chính xác phụ thuộc kiến trúc CPU, hệ điều hành và runtime.

Điểm quan trọng là không phải mọi exception đều biểu thị lỗi nghiêm trọng:

- Page fault có thể là một phần bình thường của demand paging hoặc copy-on-write.
- Một trap có thể được dùng để chuyển sang kernel hoặc phục vụ breakpoint/debugger.
- Một access violation thường cho thấy chương trình đã truy cập địa chỉ hoặc quyền không hợp lệ.
- Một lỗi phần cứng nghiêm trọng có thể khiến hệ điều hành không thể tiếp tục tiến trình một cách an toàn.

Vì vậy, xử lý lỗi đúng cần phân loại nguyên nhân, xác định trạng thái có còn nhất quán không và chọn ranh giới phục hồi phù hợp.

Sau bài học, bạn cần có khả năng:

1. Phân biệt exception, trap, fault và abort ở mức khái niệm.
2. Hiểu vai trò của CPU, MMU, kernel, runtime và process trong xử lý lỗi.
3. Phân biệt page fault có thể xử lý với lỗi vi phạm quyền truy cập.
4. Nhận diện các nguyên nhân phổ biến của access violation và lỗi bộ nhớ.
5. Hiểu giới hạn của việc bắt lỗi rồi tiếp tục chạy.
6. Chọn chiến lược containment, rollback, restart hoặc fail-fast.
7. Thiết kế quy trình chẩn đoán và phục hồi không làm lan rộng hư hỏng.

## 2. Exception, trap, fault và abort

**Exception** là sự kiện đặc biệt khiến bộ xử lý rời luồng thực thi thông thường để chuyển đến một cơ chế xử lý đã được xác định. Exception có thể do lệnh hiện tại gây ra hoặc do một điều kiện thực thi được phát hiện trong quá trình xử lý lệnh.

Trong tài liệu kiến trúc, các thuật ngữ sau thường được dùng:

| Thuật ngữ | Ý nghĩa khái quát | Điểm tiếp tục thường gặp |
|---|---|---|
| **Fault** | Điều kiện được phát hiện khi thực hiện lệnh; có trường hợp sửa nguyên nhân rồi thử lại lệnh | Có thể quay lại lệnh gây fault |
| **Trap** | Sự kiện được báo sau khi lệnh liên quan hoàn tất hoặc tại một điểm được xác định | Thường tiếp tục từ lệnh kế tiếp |
| **Abort** | Điều kiện nghiêm trọng khiến việc tiếp tục luồng hiện tại không được bảo đảm | Thường không có cách tiếp tục bình thường |
| **Exception** | Tên gọi bao quát cho các sự kiện xử lý đặc biệt | Phụ thuộc loại exception |

Đây là cách phân biệt khái quát, không phải định nghĩa đồng nhất cho mọi CPU. Một kiến trúc có thể phân loại hoặc đặt tên khác; hệ điều hành cũng có thể ánh xạ nhiều exception phần cứng thành cùng một loại lỗi ở cấp tiến trình.

### 2.1. Ví dụ về các sự kiện

- Một lệnh truy cập địa chỉ có trang hợp lệ nhưng chưa nằm trong RAM có thể gây page fault để hệ điều hành nạp trang.
- Một lệnh ghi vào trang chỉ đọc có thể gây protection fault.
- Một lệnh breakpoint có thể tạo trap để debugger nhận quyền điều khiển.
- Một lệnh không hợp lệ có thể tạo illegal-instruction exception.
- Một lỗi phần cứng không thể sửa có thể dẫn đến machine-check hoặc báo lỗi nghiêm trọng tương đương.

### 2.2. Sự kiện đồng bộ và bất đồng bộ

Exception đồng bộ gắn với lệnh hoặc thao tác cụ thể đang thực hiện, chẳng hạn truy cập bộ nhớ sai quyền. Sự kiện bất đồng bộ đến từ bên ngoài luồng lệnh hiện tại, chẳng hạn interrupt từ thiết bị hoặc một số thông báo phần cứng.

Không nên gom mọi interrupt, exception và signal thành một loại lỗi. Chúng có nguồn phát, thời điểm giao và quy tắc tiếp tục khác nhau.

## 3. CPU chuyển quyền điều khiển như thế nào?

Khi phát hiện exception, CPU dùng cơ chế kiến trúc để chuyển sang mã xử lý đã đăng ký. Trên hệ thống có phân tách user mode và kernel mode, exception có thể làm CPU chuyển sang mức đặc quyền của kernel, lưu một phần trạng thái thực thi và đi tới exception handler của hệ điều hành.

Mô hình tổng quát:

~~~mermaid
flowchart TD
    A["Lệnh đang chạy trong user mode"] --> B{"CPU phát hiện exception?"}
    B -->|Không| A
    B -->|Có| C["Lưu trạng thái cần thiết"]
    C --> D["Chuyển sang exception handler"]
    D --> E["Kernel phân loại nguyên nhân"]
    E --> F{"Có thể xử lý và tiếp tục?"}
    F -->|Có| G["Sửa trạng thái / ánh xạ / quyền"]
    G --> H["Trở về luồng thực thi"]
    F -->|Không| I["Báo lỗi cho tiến trình hoặc dừng"]
~~~

Handler của kernel có trách nhiệm xử lý ở mức hệ thống: tra bảng trang, nạp dữ liệu, kiểm tra quyền, chuyển lỗi lên tiến trình hoặc thực hiện chính sách bảo vệ.

### 3.1. Handler của kernel và handler của ứng dụng khác nhau

Kernel exception handler chạy trong ngữ cảnh đặc quyền và chịu trách nhiệm bảo vệ toàn hệ thống. Ứng dụng thường không trực tiếp thay thế handler này. Hệ điều hành có thể chuyển một số lỗi thành signal, exception runtime hoặc mã lỗi để tiến trình xử lý theo hợp đồng nền tảng.

Vì vậy, một callback xử lý exception ở cấp ứng dụng không có quyền tùy ý sửa bảng trang, khôi phục trạng thái CPU hay tiếp tục mọi instruction bị lỗi.

### 3.2. Vì sao cần trạng thái thực thi chính xác?

Để có thể tiếp tục sau một số fault, hệ thống cần biết lệnh nào gây lỗi và trạng thái nào đã được cập nhật. Nhiều CPU hỗ trợ precise exception: trạng thái kiến trúc được trình bày sao cho các lệnh trước đã hoàn tất theo quy tắc, còn lệnh gây exception và các lệnh sau chưa tạo ra trạng thái được commit như thể đã chạy xong.

Không phải mọi lỗi phần cứng đều cung cấp trạng thái có thể phục hồi chính xác. Với abort hoặc lỗi nghiêm trọng, hệ điều hành có thể chỉ có đủ thông tin để ghi nhận và dừng.

### 3.3. System call không đồng nghĩa với lỗi

Một system call thường dùng instruction hoặc cơ chế chuyển quyền điều khiển có chủ đích để đi từ user mode vào kernel mode. CPU có thể dùng một cơ chế trap-like hoặc syscall entry riêng, nhưng đây là yêu cầu dịch vụ hợp lệ từ chương trình, không phải bằng chứng chương trình đã truy cập bộ nhớ sai.

Debugger breakpoint cũng có thể dùng trap để chuyển quyền điều khiển tới debugger. Cùng một cơ chế chuyển quyền có thể phục vụ mục đích hợp lệ hoặc báo điều kiện bất thường; phải xét nguyên nhân và semantics của sự kiện.

## 4. Bộ nhớ ảo và cơ chế bảo vệ

Chương trình thường dùng địa chỉ ảo. MMU (Memory Management Unit) và hệ điều hành phối hợp ánh xạ địa chỉ ảo sang vùng nhớ vật lý hoặc phát hiện truy cập không hợp lệ.

Một mục ánh xạ trang có thể mô tả:

- Trang ảo có hiện diện trong bộ nhớ hay không.
- Trang ánh xạ tới frame vật lý nào.
- Quyền đọc, ghi và thực thi.
- Thuộc tính user/kernel hoặc các thuộc tính bảo vệ khác.
- Trạng thái chia sẻ, copy-on-write hoặc backing store.

### 4.1. Quyền truy cập bộ nhớ

Các quyền phổ biến gồm:

- **Read:** cho phép đọc dữ liệu.
- **Write:** cho phép thay đổi dữ liệu.
- **Execute:** cho phép lấy lệnh từ vùng nhớ.
- **User/supervisor:** xác định mức đặc quyền được truy cập.

Trang có thể được ánh xạ nhưng không cho phép một thao tác cụ thể. Ví dụ, đọc được không có nghĩa ghi được; dữ liệu có thể đọc/ghi nhưng không được thực thi nếu chính sách NX/DEP được bật.

### 4.2. Không phải mọi địa chỉ số học đều là địa chỉ hợp lệ

Một con trỏ hoặc địa chỉ có giá trị số không bảo đảm vùng nhớ tương ứng được ánh xạ, còn sống, thuộc tiến trình hoặc có quyền cần thiết. Địa chỉ có thể trỏ tới vùng đã giải phóng, vùng chưa cấp phát, vùng bảo vệ hoặc vùng của đối tượng khác.

### 4.3. Phân tách không gian địa chỉ

Mỗi tiến trình thường có không gian địa chỉ ảo riêng. Cơ chế này giúp cô lập bộ nhớ giữa các tiến trình. Một tiến trình truy cập địa chỉ không thuộc vùng hợp lệ của nó thường bị chặn thay vì được phép đọc/ghi bộ nhớ của tiến trình khác.

## 5. Page fault không luôn là lỗi chương trình

**Page fault** xảy ra khi thao tác truy cập một trang không thể được hoàn tất ngay theo trạng thái ánh xạ hiện tại. Kernel kiểm tra nguyên nhân và quyết định có thể làm cho thao tác hợp lệ rồi tiếp tục hay phải báo lỗi.

Các trường hợp có thể phục hồi:

- Trang thuộc vùng hợp lệ nhưng chưa được nạp vào RAM; kernel nạp từ backing store.
- Trang được truy cập lần đầu và hệ điều hành cần cấp phát hoặc ánh xạ trang vật lý.
- Ghi vào trang copy-on-write; kernel tạo bản sao riêng rồi cập nhật ánh xạ.
- Stack hợp lệ chạm vùng guard theo cơ chế mở rộng stack được hệ điều hành hỗ trợ.

Các trường hợp thường không thể xử lý như page-in bình thường:

- Địa chỉ không thuộc vùng hợp lệ của tiến trình.
- Thao tác ghi vào trang chỉ đọc mà không có cơ chế copy-on-write phù hợp.
- Truy cập vùng đã unmapped hoặc vùng bảo vệ.
- Quyền truy cập không phù hợp với thao tác.

### 5.1. Demand paging

Với demand paging, hệ điều hành có thể trì hoãn nạp trang cho đến khi chương trình thực sự truy cập. Lần truy cập đầu gây page fault; kernel nạp trang và cập nhật ánh xạ; instruction được thử lại. Đây là hoạt động bình thường, dù có thể làm tăng độ trễ.

### 5.2. Copy-on-write

Copy-on-write cho phép nhiều bên tạm thời chia sẻ trang chỉ đọc. Khi một bên ghi, page fault cho phép kernel tạo bản sao và cập nhật ánh xạ riêng. Lỗi ở đây là một phần của cơ chế tối ưu, không nhất thiết là lỗi logic của chương trình.

### 5.3. Page fault có thể kéo theo I/O và chờ

Nếu trang cần đọc từ thiết bị lưu trữ, tiến trình có thể phải chờ I/O. Kernel có thể tạm dừng thread và lập lịch thread khác. Vì vậy, page fault có thể ảnh hưởng hiệu năng đáng kể dù cuối cùng được xử lý thành công.

## 6. Access violation và protection fault

**Access violation** là lỗi truy cập một vùng nhớ theo cách không được phép. Tùy hệ điều hành, lỗi có thể được biểu diễn bằng signal, structured exception, mã lỗi hoặc một cơ chế báo lỗi khác.

Nguyên nhân thường gặp:

- Dereference null pointer hoặc địa chỉ không hợp lệ.
- Đọc/ghi ngoài phạm vi vùng nhớ được cấp phát.
- Dùng con trỏ sau khi đối tượng đã bị giải phóng.
- Ghi vào vùng chỉ đọc hoặc vùng mã.
- Thực thi dữ liệu trong vùng bị cấm execute.
- Truy cập vùng nhớ đã unmap.
- Dùng địa chỉ sai do tính toán offset, kích thước hoặc lifetime không chính xác.

Access violation thường cho biết invariant về địa chỉ, lifetime hoặc quyền truy cập đã bị phá vỡ. Kernel có thể ngăn tiến trình làm hỏng vùng nhớ không thuộc quyền của nó, nhưng không thể tự suy ra dữ liệu đúng mà chương trình định truy cập.

### 6.1. Null dereference

Null pointer thường biểu thị không có đối tượng hợp lệ. Nếu chương trình dereference nó, CPU/MMU có thể phát hiện địa chỉ không được ánh xạ hoặc không có quyền. Hệ điều hành thường báo lỗi cho tiến trình; không nên dựa vào việc địa chỉ null luôn gây cùng một phản ứng trên mọi nền tảng.

### 6.2. Out-of-bounds access

Đọc hoặc ghi vượt ranh giới một buffer có thể chạm vùng chưa ánh xạ và gây fault, nhưng cũng có thể chạm một vùng khác vẫn được ánh xạ. Trường hợp thứ hai nguy hiểm vì chương trình có thể âm thầm đọc sai dữ liệu hoặc ghi hỏng cấu trúc khác mà không có exception tức thời.

### 6.3. Use-after-free

Sau khi vùng nhớ được giải phóng, địa chỉ cũ không còn đại diện cho đối tượng ban đầu. Nếu allocator tái sử dụng vùng đó cho object khác, truy cập qua con trỏ cũ có thể gây hỏng dữ liệu hoặc lộ dữ liệu; nếu trang đã không còn ánh xạ, truy cập có thể fault. Không có fault không chứng minh truy cập là hợp lệ.

### 6.4. Write-to-read-only và execute protection

Ghi vào trang chỉ đọc hoặc thực thi vùng nhớ không được phép có thể tạo protection fault. Những cơ chế như NX/DEP giúp ngăn một số đường thực thi mã từ vùng dữ liệu, nhưng không thay thế kiểm tra tính đúng đắn của chương trình.

### 6.5. Segmentation fault là tên báo lỗi, không nhất thiết là segmentation hardware

Một số hệ điều hành dùng tên signal hoặc thông báo như segmentation fault để báo một truy cập bộ nhớ không hợp lệ. Trên hệ thống dùng paging và không có segmentation theo cách cổ điển, tên này vẫn có thể được giữ vì lịch sử hoặc API. Hãy đọc mã lỗi và thông tin fault cụ thể thay vì suy ra cơ chế MMU chỉ từ tên thông báo.

## 7. Các lỗi thực thi và bộ nhớ khác

Không phải mọi lỗi CPU đều là access violation. Một số nhóm khác có thể xuất hiện:

| Nhóm | Ví dụ | Hệ quả thường gặp |
|---|---|---|
| Illegal instruction | CPU gặp opcode không hợp lệ hoặc không hỗ trợ | Exception; tiến trình có thể bị dừng |
| Divide error | Phép chia có điều kiện không hợp lệ theo kiến trúc | Exception đồng bộ |
| Alignment fault | Truy cập địa chỉ không đáp ứng yêu cầu căn chỉnh của kiến trúc/API | Có thể fault, bị xử lý chậm hoặc được hỗ trợ tùy nền tảng |
| Stack overflow | Stack vượt giới hạn hoặc chạm guard page không thể mở rộng | Runtime/OS báo lỗi; xử lý tiếp có thể khó |
| Machine check | CPU phát hiện lỗi phần cứng nghiêm trọng | Có thể ảnh hưởng một vùng nhớ, CPU hoặc toàn hệ thống |
| ECC memory error | Bộ nhớ phát hiện và sửa được hoặc không sửa được bit error | Có thể chỉ được ghi nhận, hoặc dẫn đến lỗi nghiêm trọng |
| Bus/interconnect error | Truy cập thiết bị hoặc đường truyền bộ nhớ thất bại | Hành vi phụ thuộc phần cứng và hệ điều hành |

### 7.1. Alignment

Một số kiến trúc yêu cầu địa chỉ của kiểu dữ liệu hoặc thao tác nhất định phải căn chỉnh theo ranh giới byte nhất định. Kiến trúc khác có thể cho phép truy cập không căn chỉnh nhưng chậm hơn, hoặc chỉ cho phép với một số loại lệnh.

Không nên giả định lỗi alignment luôn xảy ra hoặc luôn được CPU tự sửa. Hãy tuân theo hợp đồng ABI, cấu trúc dữ liệu, DMA và API thiết bị đang sử dụng.

### 7.2. Stack overflow

Stack thường có giới hạn và có thể được bảo vệ bằng guard page. Khi stack chạm vùng bảo vệ, hệ thống có thể phát hiện vượt giới hạn. Nhưng handler xử lý stack overflow cũng có thể không còn đủ stack để chạy, nhất là khi lỗi do recursion sâu hoặc frame quá lớn.

Một số runtime dùng alternate stack, emergency buffer hoặc cơ chế fail-fast để ghi nhận lỗi tối thiểu. Không nên giả định có thể cấp phát thêm bộ nhớ, log phức tạp hoặc tiếp tục dùng stack đã tràn.

### 7.3. Lỗi phần cứng bộ nhớ

ECC hoặc cơ chế kiểm tra phần cứng có thể phát hiện lỗi bit và sửa được một số lỗi. Nếu lỗi không thể sửa, hệ điều hành có thể cô lập trang, báo lỗi cho tiến trình hoặc dừng hệ thống tùy mức độ và khả năng nền tảng.

Ứng dụng không nên tự sửa nội dung bị nghi ngờ hỏng chỉ bằng cách đọc lại cùng vùng nhớ. Cần dùng checksum, bản sao, journal, replica hoặc bản backup đã được xác thực nếu dữ liệu cần phục hồi.

## 8. Từ exception phần cứng đến lỗi ở runtime

Ứng dụng thường không nhìn thấy vector exception hoặc trạng thái CPU thô. Hệ điều hành và runtime chuyển sự kiện phần cứng thành giao diện phù hợp hơn với tiến trình.

Một luồng xử lý khái niệm:

~~~mermaid
flowchart TD
    A[CPU/MMU phát hiện điều kiện] --> B[Kernel exception handler]
    B --> C{Kernel xử lý được?}
    C -->|Có| D[Nạp trang / sửa ánh xạ / tiếp tục]
    C -->|Không| E[Chuyển lỗi tới tiến trình]
    E --> F[OS signal / structured exception / status]
    F --> G[Runtime hoặc ứng dụng nhận lỗi]
    G --> H{Có trạng thái an toàn để phục hồi?}
    H -->|Có| I[Cleanup / rollback / tiếp tục theo hợp đồng]
    H -->|Không| J[Fail-fast / terminate / restart]
~~~

### 8.1. Các lớp báo lỗi

- **CPU/architecture:** phát sinh exception và cung cấp thông tin về nguyên nhân, địa chỉ hoặc instruction tùy loại.
- **Kernel:** kiểm tra mapping, quyền, trạng thái tiến trình và chính sách hệ thống.
- **Process interface:** nhận signal, exception record, mã lỗi hoặc thông báo tương đương.
- **Runtime:** chuyển thành exception/object/error code, tạo stack trace hoặc áp dụng chính sách terminate.
- **Application:** quyết định trả lỗi, rollback, bỏ request, restart thành phần hoặc dừng tiến trình.

Một lỗi có thể bị chuyển đổi hoặc gộp khi đi qua các lớp. Mã lỗi ở cấp ứng dụng không nhất thiết giữ toàn bộ chi tiết của exception phần cứng ban đầu.

### 8.2. Không phải lỗi nào cũng có thể catch

Một runtime có thể cung cấp cơ chế bắt một số exception, nhưng điều đó không có nghĩa mọi lỗi CPU đều có thể biến thành exception ứng dụng an toàn. Một số lỗi xảy ra trước khi runtime có thể khởi tạo handler; một số làm hỏng stack/heap; một số khiến trạng thái tiến trình không còn đáng tin cậy.

Ngay cả khi runtime cho phép catch access violation, việc bắt được sự kiện chỉ cho biết chương trình có cơ hội quan sát nó. Nó không chứng minh có thể tiếp tục an toàn tại vị trí cũ.

## 9. Vì sao bắt lỗi rồi tiếp tục có thể nguy hiểm?

Khi một access violation xảy ra, lỗi có thể là triệu chứng của một invariant đã bị phá vỡ trước đó:

- Con trỏ sai do phép tính offset đã overflow.
- Vùng nhớ đã bị giải phóng hoặc tái sử dụng.
- Buffer đã bị ghi tràn và làm hỏng metadata lân cận.
- Một thread khác đang cập nhật cấu trúc dùng chung.
- Stack đã tràn và các frame/địa chỉ trả về không còn đáng tin.
- Dữ liệu đầu vào đã làm chương trình đi vào một trạng thái không hợp lệ.

Nếu handler chỉ bỏ qua exception và tiếp tục, chương trình có thể lặp lại lỗi hoặc sử dụng dữ liệu đã hỏng. Nguy cơ còn lớn hơn nếu lỗi xảy ra trong allocator, runtime, thư viện đồng bộ hoặc mã quản lý tài nguyên.

### 9.1. Catch được không có nghĩa là recover được

Phân biệt ba khả năng:

1. **Detect:** hệ thống nhận biết có điều kiện bất thường.
2. **Handle:** một thành phần có thể thực hiện hành động để xử lý sự kiện.
3. **Recover:** hệ thống đưa chương trình về một trạng thái đã biết, nhất quán và tiếp tục được theo hợp đồng.

Một lỗi có thể detect và handle nhưng không thể recover. Ví dụ, hệ điều hành có thể ghi dump rồi terminate process; đó là xử lý lỗi có chủ đích nhưng không phải phục hồi tiến trình đang chạy.

### 9.2. Khi nào tiếp tục có thể hợp lệ?

Tiếp tục chỉ phù hợp khi nền tảng xác định rõ cách khôi phục và chương trình có thể chứng minh invariant cần thiết được giữ. Ví dụ demand paging, copy-on-write hoặc một cơ chế kiểm tra dữ liệu có thể sửa trước khi lệnh được thử lại.

Với lỗi lập trình như dereference con trỏ dangling, không có một cách chung để suy ra địa chỉ đúng hoặc hoàn tác các lần ghi đã xảy ra trước khi fault.

## 10. Ranh giới phục hồi: thao tác, request, process và máy

Không phải lúc nào cũng nên phục hồi ở đúng nơi lỗi xuất hiện. Chọn ranh giới nhỏ nhất có trạng thái đủ tin cậy:

| Ranh giới | Ví dụ | Điều kiện |
|---|---|---|
| Thao tác | Thử lại một read tạm thời | Biết thao tác chưa tạo tác dụng phụ không thể đảo ngược |
| Giao dịch | Rollback một cập nhật dữ liệu | Có transaction hoặc journal bảo đảm |
| Request/task | Hủy request lỗi và trả lỗi cho caller | Trạng thái request được cô lập |
| Worker/process | Dừng worker hỏng và khởi động worker mới | Supervisor có thể thay thế process và dữ liệu bền vững nằm ngoài nó |
| Node/máy | Failover sang máy khác | Có replica, quorum hoặc cơ chế phục hồi phân tán |

### 10.1. Containment

Containment giới hạn phạm vi ảnh hưởng của lỗi. Ví dụ, chạy plugin không đáng tin trong process riêng giúp access violation của plugin không trực tiếp làm sập process chính. Worker có thể giao tiếp qua message protocol và được supervisor thay thế.

Containment không sửa lỗi bên trong thành phần; nó ngăn lỗi lan sang phần còn lại và tạo một ranh giới để restart.

### 10.2. Fail-fast

Nếu trạng thái bộ nhớ hoặc invariant nội bộ đã bị nghi ngờ hỏng, dừng sớm có thể an toàn hơn tiếp tục. Fail-fast giúp tránh ghi thêm dữ liệu sai, thực hiện giao dịch không nhất quán hoặc làm hỏng thêm trạng thái dùng chung.

Fail-fast nên đi kèm thông tin chẩn đoán đủ dùng và một cơ chế khởi động lại/khôi phục ở ranh giới cao hơn nếu hệ thống cần tiếp tục phục vụ.

### 10.3. Restart không tự phục hồi dữ liệu

Khởi động lại process chỉ tạo trạng thái thực thi mới. Nó không tự khôi phục file đã ghi dở, transaction đã commit một phần hoặc thông điệp đã gửi trùng. Dữ liệu cần được bảo vệ bằng transaction, journal, checkpoint, idempotency hoặc protocol phục hồi riêng.
## 11. Recovery cần trạng thái đã biết

Muốn phục hồi an toàn, hệ thống cần một điểm mà tại đó trạng thái được xác định và các invariant được bảo đảm. Nếu không biết thao tác nào đã hoàn tất, dữ liệu nào đã ghi hoặc lock nào còn giữ, việc tiếp tục có thể làm hỏng trạng thái nhiều hơn.

Một số kỹ thuật thường dùng:

- **Rollback:** đảo ngược thay đổi chưa commit.
- **Transaction:** gom nhiều thay đổi vào một đơn vị commit/abort theo hợp đồng.
- **Journal/write-ahead log:** ghi ý định hoặc thay đổi theo thứ tự để có thể replay hoặc undo.
- **Checkpoint:** lưu một trạng thái nhất quán để quay lại.
- **Idempotency:** thiết kế thao tác sao cho thực hiện lại không tạo thêm tác dụng phụ ngoài ý muốn.
- **Compensation:** thực hiện thao tác bù khi không thể rollback trực tiếp.

### 11.1. Không phải mọi thao tác đều có thể rollback

Gửi email, phát lệnh điều khiển thiết bị hoặc gửi request tới hệ thống bên ngoài có thể tạo tác dụng phụ không thể thu hồi. Trong trường hợp đó, hệ thống cần idempotency key, trạng thái xử lý, giao thức xác nhận hoặc thao tác bù.

### 11.2. Điểm phục hồi phải nằm trước khi invariant bị phá

Nếu lỗi bộ nhớ đã làm hỏng allocator metadata hoặc cấu trúc quản lý transaction, không thể mặc định gọi rollback bằng chính runtime đang bị ảnh hưởng là an toàn. Có thể cần dừng process và phục hồi từ journal bên ngoài.

## 12. Xử lý lỗi bộ nhớ ở cấp tiến trình

Khi một tiến trình nhận thông báo lỗi truy cập bộ nhớ, runtime có thể cung cấp exception handler, signal handler, crash callback hoặc cơ chế dump. Vai trò của chúng cần được giới hạn theo khả năng nền tảng.

Các hành động có thể phù hợp:

- Ghi nhận mã lỗi, địa chỉ gây lỗi và loại exception nếu hệ điều hành cung cấp.
- Thu thập stack trace hoặc crash dump bằng cơ chế được runtime hỗ trợ.
- Đánh dấu tiến trình hoặc worker là không còn an toàn để nhận công việc mới.
- Thông báo cho supervisor hoặc hệ thống giám sát ở một ngữ cảnh an toàn.
- Kết thúc process để supervisor khởi động instance mới.

Các hành động cần tránh nếu trạng thái runtime có thể đã hỏng:

- Tiếp tục chạy từ instruction gây access violation mà không có giao thức phục hồi.
- Cấp phát object, gọi logger phức tạp hoặc lấy lock trong handler đặc biệt.
- Thực hiện cleanup rộng bằng allocator hoặc thư viện có thể đang hỏng.
- Ghi tiếp vào dữ liệu nghiệp vụ trước khi xác minh trạng thái.
- Che lỗi bằng cách trả về một giá trị mặc định tùy tiện.

### 12.1. Crash dump và chẩn đoán

Crash dump có thể lưu register, stack, thread state, memory region hoặc metadata tùy cấu hình. Dump giúp phân tích nguyên nhân sau khi process đã dừng, nhưng có thể chứa dữ liệu nhạy cảm. Hệ thống cần kiểm soát quyền truy cập, thời hạn lưu và việc chia sẻ dump.

### 12.2. Handler tối thiểu và emergency path

Nếu runtime hỗ trợ callback lỗi nghiêm trọng, callback nên dùng đường xử lý tối thiểu đã được thiết kế trước. Không nên giả định allocator, logger, scheduler hoặc hệ thống exception vẫn hoạt động bình thường sau khi phát hiện corruption.

Với stack overflow, alternate stack hoặc vùng emergency có thể giúp ghi nhận thông tin tối thiểu. Cơ chế này phải được thiết lập trước khi lỗi xảy ra.

## 13. Bảo vệ bộ nhớ để giảm xác suất lỗi

Phục hồi tốt bắt đầu từ việc giảm các đường dẫn gây hỏng bộ nhớ:

- Kiểm tra giới hạn và kích thước trước khi truy cập buffer.
- Quản lý ownership và lifetime rõ ràng.
- Tránh giữ con trỏ sau khi đối tượng đã hết vòng đời.
- Dùng vùng nhớ chỉ đọc cho dữ liệu bất biến khi phù hợp.
- Bật cơ chế bảo vệ stack và heap của nền tảng.
- Dùng NX/DEP, ASLR và các biện pháp hardening phù hợp.
- Giới hạn đặc quyền và cô lập thành phần không đáng tin.
- Dùng công cụ kiểm tra bộ nhớ trong build/test.

### 13.1. Guard page

Guard page là trang bảo vệ được đặt cạnh vùng nhớ như stack hoặc buffer. Truy cập vào vùng guard có thể tạo fault để phát hiện vượt ranh giới. Guard page có ích cho phát hiện, nhưng không thay thế kiểm tra giới hạn; lỗi có thể xảy ra ở vùng khác trước khi chạm guard.

### 13.2. ASLR và NX/DEP

ASLR làm thay đổi vị trí vùng nhớ giữa các lần chạy để giảm khả năng đoán địa chỉ. NX/DEP ngăn thực thi lệnh từ một số vùng dữ liệu. Chúng là biện pháp giảm thiểu khai thác, không bảo đảm chương trình không có bug memory safety.

### 13.3. Memory-safe design và instrumentation

Runtime hoặc nền tảng có thể cung cấp kiểm tra bounds, ownership, reference validation, quarantine allocator, canary, sanitizer hoặc memory tagging. Các công cụ này có thể phát hiện lỗi sớm hơn và cung cấp bằng chứng tốt hơn, nhưng phạm vi phát hiện phụ thuộc cấu hình và đường chạy.

### 13.4. Kiểm tra bounds và phép tính kích thước

Trước khi truy cập buffer, cần kiểm tra cả offset lẫn độ dài yêu cầu. Tránh kiểm tra bằng phép cộng có thể overflow; dạng so sánh offset với tổng kích thước rồi trừ phần còn lại thường dễ kiểm tra hơn.

~~~text
if offset > buffer_length:
    return INVALID_RANGE
if requested_length > buffer_length - offset:
    return INVALID_RANGE

access(buffer, offset, requested_length)
~~~

Đây là pseudocode. Kiểu số và phép toán thực tế phải được chọn để không overflow, underflow hoặc bị chuyển kiểu ngoài ý muốn.

## 14. Phân biệt lỗi bộ nhớ với lỗi tài nguyên và lỗi nghiệp vụ

Một hệ thống có nhiều loại lỗi; không nên áp dụng cùng chiến lược cho tất cả:

| Loại lỗi | Ví dụ | Chiến lược thường phù hợp |
|---|---|---|
| Lỗi đầu vào/nghiệp vụ | Dữ liệu sai định dạng, không đủ quyền nghiệp vụ | Từ chối request và trả lỗi rõ ràng |
| Lỗi tài nguyên tạm thời | Hết quota, I/O timeout, kết nối bị ngắt | Retry có giới hạn, backoff, circuit breaker |
| Lỗi lập trình có thể cô lập | Plugin truy cập bộ nhớ sai trong process riêng | Dừng worker, thu thập dump, restart |
| Lỗi bộ nhớ trong process chính | Heap/stack hoặc invariant runtime bị nghi ngờ hỏng | Fail-fast thường an toàn hơn tiếp tục |
| Lỗi phần cứng nghiêm trọng | Uncorrectable memory error | Theo chính sách OS/hardware; có thể cô lập node |
| Lỗi dữ liệu bền vững | Record dở dang hoặc checksum sai | Journal, restore, replica hoặc repair đã xác minh |

### 14.1. Retry không sửa lỗi lập trình

Retry hữu ích khi lỗi có tính tạm thời và thao tác có thể thử lại an toàn. Lặp lại cùng một instruction truy cập con trỏ sai thường chỉ lặp lại fault. Cần sửa nguyên nhân hoặc khởi động lại từ ranh giới tin cậy.

### 14.2. Timeout không đồng nghĩa thao tác đã dừng

Một thao tác có thể timeout ở caller nhưng vẫn đang chạy trong worker hoặc thiết bị. Trước khi giải phóng buffer hay cấp phát lại tài nguyên, cần biết thao tác cũ đã được hủy hoặc hoàn tất thật sự chưa.

## 15. Quy trình phân tích một lỗi truy cập bộ nhớ

Khi nhận access violation hoặc exception bộ nhớ, hãy thu thập bằng chứng trước khi quyết định phục hồi:

1. **Loại exception:** page fault, protection fault, illegal instruction, stack overflow hay machine-check?
2. **Instruction gây lỗi:** địa chỉ lệnh, thread và call stack tại thời điểm lỗi là gì?
3. **Địa chỉ truy cập:** địa chỉ ảo nào được đọc, ghi hoặc thực thi?
4. **Loại thao tác:** read, write, execute hay truy cập đặc quyền?
5. **Mapping và quyền:** vùng nhớ có được ánh xạ không, quyền hiện tại là gì?
6. **Vòng đời vùng nhớ:** vùng đó đã cấp phát, giải phóng, unmap hoặc tái sử dụng chưa?
7. **Nguồn dữ liệu:** địa chỉ hoặc kích thước có đến từ đầu vào bên ngoài không?
8. **Các thread khác:** có race, use-after-free hoặc thay đổi đồng thời không?
9. **Trạng thái runtime:** allocator, stack, lock hoặc exception subsystem có thể đã bị hỏng không?
10. **Tác dụng phụ trước lỗi:** dữ liệu/file/request nào đã được thay đổi hoặc gửi ra ngoài?
11. **Ranh giới phục hồi:** thao tác, request, worker hay toàn process còn trạng thái tin cậy?
12. **Bằng chứng cần lưu:** dump, log tối thiểu, build identifier, symbol và cấu hình runtime nào cần giữ?

### 15.1. Đọc crash dump

Khi phân tích dump, cần đối chiếu địa chỉ instruction và stack với symbol của đúng build. Một địa chỉ số đơn lẻ thường không đủ để xác định nguyên nhân. Cần xem các register liên quan, call stack, loại truy cập, vùng nhớ và lịch sử cấp phát nếu công cụ có thể cung cấp.

### 15.2. Phân biệt nguyên nhân trực tiếp và nguyên nhân gốc

Instruction fault là nơi hệ thống phát hiện lỗi, nhưng bug có thể nằm trước đó. Ví dụ, một buffer overflow ở hàm trước có thể ghi hỏng con trỏ; lỗi chỉ xuất hiện nhiều thao tác sau khi con trỏ được dereference.

Vì vậy, sửa đúng dòng gây crash chưa chắc sửa nguyên nhân gốc. Cần tìm nơi invariant bị phá vỡ đầu tiên.

## 16. Kiểm thử và công cụ phát hiện lỗi bộ nhớ

Các công cụ có thể hỗ trợ phát hiện hoặc thu hẹp nguyên nhân:

- **Address/memory sanitizer:** phát hiện một số lỗi out-of-bounds, use-after-free hoặc truy cập không hợp lệ trong cấu hình được hỗ trợ.
- **Undefined-behavior instrumentation:** phát hiện một số phép toán hoặc hành vi vi phạm hợp đồng của compiler/runtime.
- **Guard allocator/page:** đặt vùng bảo vệ để phát hiện truy cập qua ranh giới.
- **Heap verifier:** kiểm tra metadata allocator và phát hiện corruption.
- **Crash dump/debugger:** xem trạng thái CPU, stack và memory khi lỗi xảy ra.
- **Fuzzing:** tạo đầu vào đa dạng để tìm đường chạy làm lộ lỗi.
- **Stress/concurrency test:** thay đổi lịch chạy và mức tải để tìm race hiếm.
- **Hardware error reporting:** theo dõi ECC, machine-check và sự kiện phần cứng nếu nền tảng cung cấp.

### 16.1. Công cụ không chứng minh chương trình hoàn toàn an toàn

Sanitizer chỉ phát hiện những lỗi nằm trong phạm vi và đường chạy mà nó quan sát được. Fuzzing không bao phủ mọi đầu vào; stress test không tạo ra mọi interleaving; crash dump chỉ cho thấy trạng thái tại thời điểm sự cố.

Kết quả tốt cần kết hợp kiểm thử, review lifetime/ownership, thiết kế ranh giới và theo dõi production.

### 16.2. Production diagnostics

Một hệ thống production nên ghi nhận đủ thông tin để phân tích nhưng không làm lỗi lan rộng. Có thể lưu mã lỗi, build ID, process/thread ID, timestamp, loại exception, địa chỉ truy cập và correlation ID. Tránh ghi toàn bộ memory hoặc dữ liệu nhạy cảm vào log nếu không có chính sách bảo vệ phù hợp.

## 17. Tình huống thực tế: plugin gây access violation

Một ứng dụng server nạp plugin để xử lý định dạng dữ liệu. Plugin nhận buffer từ host nhưng ghi vượt kích thước được cấp. Nếu plugin chạy trong cùng process, lỗi có thể làm hỏng heap hoặc dữ liệu của host.

### 17.1. Khi chạy cùng process

- OS có thể chặn một truy cập vượt sang trang không được phép và báo access violation.
- Nhưng nếu ghi tràn vẫn nằm trong trang được ánh xạ, dữ liệu lân cận có thể đã bị phá mà không có fault.
- Host có thể không còn tin cậy allocator, object graph hoặc trạng thái runtime.
- Catch exception rồi tiếp tục host có thể làm corruption lan rộng.

Trong trường hợp này, fail-fast có thể là lựa chọn an toàn hơn nếu không có cơ chế chứng minh trạng thái vẫn nguyên vẹn.

### 17.2. Khi plugin chạy trong process riêng

- Host gửi dữ liệu qua message protocol có giới hạn kích thước.
- Worker xử lý plugin trong address space riêng.
- Nếu worker fault, supervisor ghi nhận exit status/dump và loại worker khỏi pool.
- Host có thể khởi động worker mới và gửi lại request nếu thao tác idempotent.
- Dữ liệu dùng chung cần được xác thực và commit qua giao thức rõ ràng.

Containment giúp bảo vệ process chính. Tuy vậy, worker restart không tự hoàn tác tác dụng phụ bên ngoài đã xảy ra trước crash.

## 18. Tình huống thực tế: page fault hay access violation?

Một chương trình truy cập một địa chỉ ảo và nhận thông báo page fault. Cần phân tích nguyên nhân trước khi kết luận là bug:

| Quan sát | Diễn giải có thể | Hướng xử lý |
|---|---|---|
| Trang hợp lệ nhưng chưa resident | Demand paging | Kernel nạp trang và thử lại instruction |
| Trang chia sẻ, lần ghi đầu | Copy-on-write | Kernel tạo bản sao và cập nhật mapping |
| Trang thuộc stack có cơ chế mở rộng | Stack growth | Kernel/runtime mở rộng nếu điều kiện hợp lệ |
| Địa chỉ không thuộc vùng của process | Invalid mapping | Báo lỗi truy cập |
| Ghi vào trang read-only không có COW | Protection violation | Báo access violation |
| Thực thi trang NX | Execute protection | Báo lỗi thực thi bộ nhớ |

Tên exception mà ứng dụng nhận được có thể không giữ đủ chi tiết để phân biệt các trường hợp trên. Cần dùng thông tin hệ điều hành, debugger hoặc dump khi cần chẩn đoán chính xác.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Mọi page fault đều là bug. | Demand paging và copy-on-write có thể tạo page fault bình thường. |
| Page fault và access violation là một. | Kernel có thể xử lý page fault hợp lệ; access violation là truy cập sai quyền/địa chỉ theo hợp đồng. |
| Bắt được access violation thì có thể tiếp tục. | Catch chỉ quan sát sự kiện; heap, stack hoặc invariant có thể đã hỏng. |
| Nếu không có fault thì không có memory bug. | Out-of-bounds có thể chạm vùng vẫn được ánh xạ và gây corruption âm thầm. |
| Hàm thread-safe có thể gọi từ signal handler. | Handler bất đồng bộ có giới hạn riêng; hàm thread-safe vẫn có thể deadlock khi bị gọi lại trong lúc trạng thái nội bộ đang được giữ. |
| Retry luôn là cách phục hồi tốt. | Retry phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn; lỗi con trỏ sai thường lặp lại. |
| Restart process tự khôi phục dữ liệu. | Restart không rollback file, transaction hoặc tác dụng phụ bên ngoài. |
| Guard page ngăn mọi buffer overflow. | Guard page phát hiện một số lần vượt ranh giới khi chạm vùng bảo vệ. |
| ASLR/NX loại bỏ memory bug. | Chúng giảm khả năng khai thác, không sửa lỗi logic hoặc lifetime. |
| Mọi exception đều có trạng thái CPU chính xác để tiếp tục. | Một số abort hoặc lỗi phần cứng không thể phục hồi an toàn. |
| Fault luôn xảy ra tại nơi bug được tạo ra. | Lỗi có thể chỉ lộ ra sau khi trạng thái đã bị hỏng từ trước. |

## 20. Checklist thiết kế khả năng phục hồi

Khi thiết kế runtime hoặc ứng dụng cần chịu lỗi, hãy hỏi:

1. Loại exception nào được xử lý ở kernel, runtime và application?
2. Có phân biệt page fault có thể xử lý với access violation không?
3. Các vùng nhớ có mapping, quyền và lifetime rõ ràng không?
4. Có guard page hoặc cơ chế phát hiện stack/heap corruption không?
5. Handler có chạy trong ngữ cảnh giới hạn và dùng API an toàn không?
6. Có phân biệt detect, handle và recover không?
7. Sau lỗi, invariant nào còn được tin cậy và bằng chứng là gì?
8. Có nên fail-fast thay vì tiếp tục trong process hiện tại không?
9. Thành phần không đáng tin có được cô lập trong process riêng không?
10. Dữ liệu bền vững có journal, transaction, checkpoint hoặc replica không?
11. Retry có giới hạn và idempotent không?
12. Cleanup có thể chạy an toàn sau loại lỗi này không?
13. Supervisor có thể restart worker và kiểm tra health không?
14. Crash dump/log có đủ chẩn đoán mà vẫn bảo vệ dữ liệu nhạy cảm không?
15. Có kiểm thử sanitizer, fuzzing, stress và fault injection không?

## 21. Bài tập vận dụng

### Bài 1 — Phân loại exception

Một CPU phát hiện trang cần truy cập chưa được nạp vào RAM. Hãy giải thích vì sao đây có thể là page fault hợp lệ và mô tả đường đi để instruction được tiếp tục.

### Bài 2 — Page fault hay access violation

Một thread ghi vào vùng nhớ chỉ đọc. Hãy giải thích thông tin nào kernel cần kiểm tra để quyết định đây là copy-on-write hay protection violation.

### Bài 3 — Bắt lỗi rồi tiếp tục

Một runtime cho phép catch access violation. Hãy liệt kê các invariant có thể đã bị phá vỡ và giải thích vì sao việc tiếp tục chạy có thể không an toàn.

### Bài 4 — Out-of-bounds không tạo fault

Một buffer bị ghi vượt giới hạn nhưng địa chỉ ghi vẫn nằm trong trang được ánh xạ. Hãy giải thích vì sao CPU có thể không báo fault và công cụ nào có thể giúp phát hiện.

### Bài 5 — Stack overflow

Một chương trình tràn stack do recursion sâu. Hãy nêu vì sao handler có thể không đủ stack để chạy và những cơ chế emergency mà runtime có thể chuẩn bị trước.

### Bài 6 — Chọn ranh giới phục hồi

Một plugin xử lý dữ liệu không đáng tin thường gây access violation. So sánh việc chạy plugin trong process chính với process riêng, bao gồm containment, restart và tác dụng phụ bên ngoài.

### Bài 7 — Restart và dữ liệu dở dang

Một worker crash sau khi ghi một phần record vào file. Hãy đề xuất cách dùng journal, checksum, atomic replacement hoặc transaction để phát hiện và phục hồi trạng thái.

### Bài 8 — Retry hay fail-fast

Cho các trường hợp: I/O timeout, invalid pointer, uncorrectable memory error và checksum mismatch. Hãy chọn retry, rollback, restart hoặc fail-fast, giải thích điều kiện cần trước khi thực hiện.

## 22. Kết luận

Bộ xử lý và hệ điều hành cung cấp cơ chế phát hiện, cô lập và báo các điều kiện thực thi bất thường. Nhưng khả năng phát hiện không đồng nghĩa khả năng phục hồi. Page fault có thể là một phần bình thường của bộ nhớ ảo; access violation thường chỉ ra địa chỉ, quyền hoặc lifetime đã sai; còn lỗi phần cứng nghiêm trọng có thể khiến trạng thái tiến trình không còn đáng tin.

Thiết kế phục hồi cần xác định nguyên nhân, invariant còn đúng, tác dụng phụ đã xảy ra và ranh giới có thể quay lại. Khi trạng thái bộ nhớ đã bị nghi ngờ hỏng, fail-fast và restart từ dữ liệu bền vững thường an toàn hơn cố tiếp tục trong cùng process. Containment, transaction, journal, checkpoint, idempotency, crash dump và kiểm thử bộ nhớ là những thành phần giúp hệ thống chịu lỗi mà không giả định mọi lỗi đều có thể bắt rồi bỏ qua.
