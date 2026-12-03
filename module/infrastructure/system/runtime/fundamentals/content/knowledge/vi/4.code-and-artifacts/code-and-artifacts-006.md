# Thông tin gỡ lỗi và ánh xạ giữa mã nguồn với mã thực thi

> **Chương:** Mã và tạo tác  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, không gắn với một ngôn ngữ lập trình hay hệ sinh thái cụ thể. Bài học tập trung vào cách nối **những gì người phát triển viết** với **những gì hệ thống thực sự thực thi** để giải thích lỗi, dừng chương trình, theo dõi luồng điều khiển và phân tích hiệu năng.

## 1. Tại sao cần một bản đồ giữa mã nguồn và mã thực thi?

Người phát triển thường suy nghĩ bằng tên hàm, biểu thức, biến và số dòng trong tệp nguồn. Nhưng trong khi chạy, hệ thống có thể làm việc với mã máy theo địa chỉ, bytecode theo vị trí lệnh, cây cú pháp theo nút hoặc IR theo thao tác trừu tượng. Khi chương trình báo lỗi, một phép đo hiệu năng ghi nhận địa chỉ lệnh, hoặc trình gỡ lỗi dừng một luồng, cần có cách trả lời:

- **Vị trí thực thi hiện tại** tương ứng đoạn mã nguồn nào?
- **Tên hàm, biến, kiểu dữ liệu** nào giúp mô tả trạng thái đang quan sát?
- Tại sao **một dòng nguồn** tạo ra nhiều thao tác, hoặc một thao tác lại liên quan đến nhiều dòng?
- Sau khi tối ưu, có còn **vị trí nguồn chính xác** cho mỗi lệnh và giá trị của từng biến không?
- Làm thế nào để biết dữ liệu gỡ lỗi có **khớp đúng bản chương trình đang chạy**?

Các câu hỏi này là nội dung của **thông tin gỡ lỗi (debug information/debug metadata)** và **ánh xạ nguồn–thực thi (source-to-execution mapping)**. Chúng xuất hiện ở chương trình đã biên dịch, chương trình thông dịch, máy ảo, trình duyệt, hệ thống nhúng, dịch vụ hoặc môi trường có cơ chế biên dịch động.

Sau bài học, bạn cần có thể:

1. Nhận diện các loại tạo tác: mã nguồn, biểu diễn trung gian, mã thực thi và metadata phục vụ gỡ lỗi.
2. Mô tả cách một vị trí lệnh được ánh xạ về tệp, dòng, cột và ngữ cảnh lời gọi khi có thông tin phù hợp.
3. Phân biệt **bảng ánh xạ vị trí**, **ký hiệu/hàm**, **thông tin biến/kiểu** và **thông tin khôi phục ngăn xếp**.
4. Giải thích vì sao tối ưu, nội tuyến hàm, nạp mã động và khác phiên bản có thể khiến kết quả gỡ lỗi thiếu hoặc sai lệch.
5. Biết quy trình kiểm tra một stack trace hoặc mẫu profiler bằng **đúng tạo tác** của chương trình đang chạy.

## 2. Ranh giới giữa mã nguồn, tạo tác và trạng thái runtime

**Tạo tác (artifact)** là kết quả được lưu hoặc phân phối của một giai đoạn chuẩn bị chương trình. Một hệ thống có thể có nhiều tạo tác, hoặc có thể xây dựng một số tạo tác ngay trong lúc chạy.

| Lớp | Chứa gì? | Định danh/vị trí tiêu biểu | Chức năng chính |
|---|---|---|---|
| **Mã nguồn** | Câu lệnh, biểu thức, chú thích, khai báo | Tệp, dòng, cột, phạm vi ký tự | Biểu đạt chương trình theo cách người phát triển đọc |
| **Cấu trúc đã phân tích** | AST, nút ngữ nghĩa, phạm vi tên | Định danh nút, khoảng vị trí nguồn | Giúp kiểm tra và chuyển đổi chương trình |
| **IR/bytecode** | Lệnh trung gian, toán tử, khối hoặc thanh ghi ảo | Offset/opcode/chỉ số lệnh | Phục vụ tối ưu, biên dịch tiếp hoặc thông dịch |
| **Tạo tác thực thi** | Mã máy, module, ảnh thực thi, IR có thể chạy bởi VM | Module + offset, vị trí lệnh ảo | Được runtime/môi trường chủ đưa vào thực thi |
| **Thông tin gỡ lỗi** | Ánh xạ vị trí, tên ký hiệu, phạm vi biến, kiểu, mô tả lời gọi | Bảng địa chỉ–vị trí, ID ký hiệu, ID bản build | Giúp giải thích trạng thái thực thi dưới góc nhìn nguồn |
| **Trạng thái khi chạy** | PC, thanh ghi, stack, bộ nhớ, đối tượng, tác vụ | Địa chỉ hiện thời, luồng, phiên, thời điểm | Cho biết thực sự đang diễn ra điều gì |

Điểm quan trọng là **metadata gỡ lỗi không tạo ra hành vi chương trình**. Nó hỗ trợ công cụ giải thích hành vi đã xảy ra. Một chương trình có thể chạy bình thường khi thiếu metadata đó, nhưng debugger hoặc profiler sẽ ít khả năng hiển thị tên và dòng nguồn hữu ích.

Ngược lại, chỉ có metadata không đủ để tái tạo chính xác trạng thái một lần chạy: muốn biết giá trị biến thực tế, cần thêm dữ liệu runtime, quyền đọc trạng thái và ngữ nghĩa đúng của phiên bản chương trình.

### “Vị trí trong chương trình” phụ thuộc mô hình thực thi

Không nên mặc định mọi runtime đều có địa chỉ mã máy:

- Trên **mã máy**, điểm quan sát có thể là địa chỉ lệnh hoặc offset so với module đang nạp.
- Trên **VM bytecode**, điểm quan sát có thể là chỉ số/offset bytecode và khung lời gọi ảo.
- Trên **AST interpreter**, điểm quan sát có thể là nút đang được đánh giá và khoảng mã nguồn gắn với nút đó.
- Khi **JIT** hoặc sinh mã động, các địa chỉ mã máy chỉ tồn tại sau khi tạo mã và có thể thay đổi khi mã được thay thế.

Vì vậy, khái niệm chung cần nắm là **tọa độ thực thi + ngữ cảnh đủ để xác định tạo tác + metadata ánh xạ**, thay vì chỉ học một loại địa chỉ hoặc một định dạng debug.

## 3. Những nhóm thông tin gỡ lỗi và mục đích riêng

### 3.1. Ánh xạ vị trí nguồn

Một bảng vị trí (*line table*, *source map* hoặc cấu trúc tương đương) có thể nối:

**Vị trí lệnh thực thi → tệp nguồn + dòng + cột + phạm vi hoặc thông tin bổ sung.**

Không phải định dạng nào cũng chứa tất cả trường trên. Một bảng đơn giản chỉ có số dòng; một bảng khác còn có cột, phạm vi mã, thông tin nội tuyến hoặc nhãn phân biệt nhiều biểu thức cùng dòng. Việc chọn vị trí nào để gắn cho một lệnh cũng phụ thuộc trình biên dịch, bộ chuyển đổi hoặc bộ thông dịch.

Ánh xạ hữu ích cho stack trace, breakpoint theo dòng, bước qua mã nguồn và profiler gán thời gian thực thi vào các đoạn mã. Nó **không bảo đảm có đúng một dòng cho từng lệnh**, cũng không bảo đảm mọi dòng sinh ra chỉ thị thực thi.

### 3.2. Ký hiệu và tên

**Ký hiệu (symbol)** có thể gắn tên với hàm, thủ tục, phương thức, module hoặc một thực thể khác. Một bộ ký hiệu phục vụ liên kết/tải mã thường chỉ chứa thông tin cần thiết cho việc đó; thông tin gỡ lỗi đầy đủ có thể có thêm tên, phạm vi, kiểu và vị trí nguồn.

Chuyển một địa chỉ lệnh thành tên hàm hay vị trí nguồn thường được gọi là **symbolization/symbolication**. Chỉ có tên hàm không nhất thiết đủ để tìm đúng dòng; chỉ có bảng dòng cũng chưa chắc cho biết tên hàm dễ đọc.

### 3.3. Biến, phạm vi, kiểu và vị trí lưu

Để trình gỡ lỗi hiển thị giá trị biến **x**, nó cần biết:

1. Tên **x** có hiệu lực trong phạm vi nào.
2. Tại điểm thực thi đang quan sát, giá trị **x** có thể nằm trong thanh ghi, stack, bộ nhớ hoặc được biểu diễn bằng một phép tính nào.
3. Nếu cần diễn giải nội dung nhị phân, kiểu/bố cục của giá trị là gì.

Một biến có thể thay đổi nơi lưu theo từng đoạn mã; metadata có thể phải mô tả **nhiều khoảng vị trí thực thi** với công thức tìm giá trị khác nhau. Một biến bị tối ưu loại bỏ có thể không còn nơi lưu vật lý tại điểm dừng. Kể cả khi tên biến còn trong mã nguồn, **không có nghĩa debugger luôn khôi phục được giá trị đó**.

### 3.4. Ngữ cảnh hàm và mã nội tuyến

Khi một hàm được **nội tuyến (inlining)**, thao tác của nó có thể được đặt trực tiếp vào đoạn mã của hàm gọi. Máy không nhất thiết tạo một khung gọi riêng cho hàm đã nội tuyến, nhưng metadata có thể lưu **chuỗi ngữ cảnh gọi logic** để debugger vẫn hiển thị “đang ở hàm được gọi từ đâu”.

Điểm cần phân biệt: **khung gọi vật lý** mà bộ máy thực thi duy trì và **khung gọi logic** mà công cụ có thể tái dựng từ metadata không phải lúc nào cũng tương ứng một-một.

### 3.5. Thông tin khôi phục ngăn xếp (unwind information)

Để đi từ một vị trí dừng đến các khung gọi trước, công cụ có thể cần thông tin **unwind**: cách xác định trạng thái khung trước, địa chỉ trở về và những thanh ghi hoặc vùng stack quan trọng.

Thông tin unwind và ánh xạ nguồn có mục tiêu khác nhau:

- **Unwind:** hỗ trợ xác định *chuỗi khung thực thi*.
- **Ký hiệu và vị trí nguồn:** hỗ trợ đặt *tên, tệp và dòng* lên những vị trí đã tìm được.

Một số công cụ dựa vào quy ước khung gọi, con trỏ khung hoặc các kỹ thuật khác khi không có metadata unwind. Kết quả khôi phục có thể không hoàn chỉnh nếu stack bị hỏng, quá trình tối ưu bỏ khung, thiếu metadata hoặc thông tin lấy mẫu không đủ.

### 3.6. Định danh tạo tác

**Build ID, UUID, mã băm hoặc định danh phiên bản tương đương** giúp liên kết một bản mã đang chạy với đúng bộ symbol/debug info. Phương pháp định danh tùy định dạng và hệ thống xây dựng, nhưng nguyên tắc bất biến:

> Metadata đúng về mặt cú pháp nhưng thuộc **bản build khác** có thể dẫn đến tên hàm, dòng nguồn và cách giải thích trạng thái **sai**.

## 4. Metadata gỡ lỗi được tạo và sử dụng như thế nào?

Thông tin ánh xạ thường bắt đầu từ giai đoạn đọc mã nguồn: bộ phân tích biết token hoặc cấu trúc bắt nguồn từ tệp và khoảng ký tự nào. Các giai đoạn chuyển đổi có thể **đưa theo, tổng hợp, thay đổi hoặc bỏ** dấu nguồn. Khi tạo bytecode/mã máy, hệ thống có thể ghi lại tương quan giữa vị trí lệnh với vị trí nguồn và ký hiệu.

~~~mermaid
flowchart TD
    S["Mã nguồn kèm vị trí tệp / dòng / cột"] --> P["Phân tích và tạo AST"]
    P --> IR["Tạo và biến đổi IR / bytecode"]
    IR --> G["Tạo hoặc nạp dạng mã thực thi"]
    P -. "Dấu nguồn" .-> M["Thông tin gỡ lỗi"]
    IR -. "Dấu nguồn sau biến đổi" .-> M
    G -. "Địa chỉ / offset và ID tạo tác" .-> M
    G --> R["Runtime thực thi và tạo trạng thái"]
    R --> O["PC / khung / lỗi / mẫu profiler"]
    M --> D["Debugger / symbolizer / profiler"]
    O --> D
    D --> H["Tên hàm, dòng nguồn, ngữ cảnh"]
~~~

Sơ đồ là cách nhìn tổng quát. Với **interpreter AST**, dấu nguồn có thể đi kèm ngay trên nút được đánh giá. Với **VM bytecode**, bảng vị trí có thể gắn với offset bytecode. Với **mã máy** có liên kết/nạp động, công cụ cần quy đổi từ địa chỉ thực tế về tọa độ mà dữ liệu gỡ lỗi dùng. Với **JIT**, metadata có thể được sinh và đăng ký ngay trong phiên chạy.

### Tạo tác debug được lưu ở đâu?

Thông tin gỡ lỗi có thể:

- Nằm cùng với tạo tác thực thi.
- Được lưu thành **tệp debug tách riêng**, chỉ cài đặt ở máy phát triển hoặc kho phục vụ symbolization.
- Đi kèm các tệp **source map** nối mã đã chuyển đổi/rút gọn với mã nguồn.
- Được cung cấp cho trình gỡ lỗi qua dịch vụ hoặc giao diện hỗ trợ của runtime.

Những ví dụ về hệ định dạng thường gặp gồm **DWARF**, **PDB** và **source map** cho mã được biến đổi. Chúng minh họa các cách lưu metadata, **không phải ba thành phần bắt buộc của mọi runtime**. Cần tra cứu tài liệu của định dạng và công cụ cụ thể nếu muốn sử dụng một trường dữ liệu thực tế.

## 5. Ví dụ xuyên suốt: từ dòng nguồn đến lệnh VM

Xét chương trình giả định, không dùng cú pháp của một ngôn ngữ cụ thể. Số ở đầu mỗi dòng là **tọa độ nguồn**:

~~~text
1  hàm tinh_gia(goc, phi):
2      tong = goc + phi
3      nếu tong > 100:
4          trả_về tong * 0.9
5      trả_về tong
~~~

Giả sử một bước chuyển đổi tạo bytecode cho **máy ngăn xếp minh họa**. Mỗi lệnh trong ví dụ được đánh địa chỉ bằng một offset giả định, các offset không khẳng định độ dài mã hóa thực:

~~~text
Offset   Lệnh
0x000    LOAD_ARG 0
0x002    LOAD_ARG 1
0x004    ADD
0x006    STORE_LOCAL tong
0x008    LOAD_LOCAL tong
0x00A    PUSH_CONST 100
0x00C    GREATER_THAN
0x00E    JUMP_IF_FALSE 0x01A
0x010    LOAD_LOCAL tong
0x012    PUSH_CONST 0.9
0x014    MULTIPLY
0x016    RETURN
0x01A    LOAD_LOCAL tong
0x01C    RETURN
~~~

Lệnh nhảy tại **0x00E** có nghĩa: nếu điều kiện sai thì chuyển đến **0x01A**; nếu đúng thì tiếp tục ở **0x010**. Tập lệnh minh họa này cố ý không mô tả bytecode của một hệ sinh thái cụ thể.

### Bảng ánh xạ vị trí

| Khoảng/offset bytecode | Dòng nguồn minh họa | Cấu trúc tương ứng |
|---|---:|---|
| 0x000–0x006 | 2 | Đọc đối số, cộng và gán vào biến tong |
| 0x008–0x00E | 3 | Đọc tong, so sánh và rẽ nhánh |
| 0x010–0x016 | 4 | Tính giá trị giảm và trả về |
| 0x01A–0x01C | 5 | Trả về giá trị mặc định |

Ví dụ, VM bị lỗi khi đang thực hiện lệnh **0x014**. Công cụ có thể dùng thông tin vị trí gắn với lệnh để hiển thị **dòng 4 của tệp nguồn tương ứng**. Nếu chỉ có offset và không có metadata nguồn, công cụ có thể biết máy đã chạy ở **0x014** nhưng không biết đó là dòng nào trong mã người phát triển viết.

### Điều gì xảy ra khi đặt breakpoint?

Nếu người dùng yêu cầu “dừng tại dòng 3”, debugger có thể:

1. Xác định **đúng tạo tác** đang được nạp.
2. Tra bảng ánh xạ **từ vị trí nguồn sang các vị trí thực thi** có thể tương ứng.
3. Chọn một hoặc nhiều điểm đặt breakpoint, trong ví dụ có thể gồm **0x008**.
4. Khi runtime đến điểm đó, dừng luồng/tác vụ theo khả năng của môi trường.
5. Đọc trạng thái thực thi rồi dùng metadata để hiển thị các biến và khung liên quan.

Đây không phải phép đảo ánh xạ luôn duy nhất: một dòng có thể có nhiều vị trí lệnh, có thể đã bị tối ưu loại bỏ hoặc không có vị trí có thể đặt breakpoint. Trình gỡ lỗi có thể chuyển breakpoint sang vị trí thực thi gần nhất phù hợp, hoặc báo rằng không thể gắn breakpoint.

### Một dòng nguồn có thể tạo nhiều lệnh

Dòng 2 chỉ mô tả một phép gán nhưng đã sinh ra bốn lệnh của VM. Một câu lệnh phức tạp có thể sinh nhiều đoạn mã ở các vị trí khác nhau; ngược lại, nhiều biểu thức nguồn có thể được gộp vào một thao tác sau tối ưu. **Số dòng nguồn không đo được số bước thực thi**.

## 6. Ánh xạ không phải quan hệ một–một

Trong thực tế, ánh xạ giữa nguồn và mã thực thi có thể là **một–nhiều, nhiều–một, một–không hoặc không–một**.

| Tình huống | Quan hệ có thể có | Hệ quả khi gỡ lỗi |
|---|---|---|
| Một phép toán nguồn được hạ thành nhiều lệnh | Một vị trí nguồn → nhiều vị trí thực thi | Bước theo lệnh có thể mất nhiều bước trong cùng một dòng |
| Nhiều thao tác nguồn được gộp/tối ưu | Nhiều vị trí nguồn → một hoặc ít vị trí thực thi | Khó gắn riêng thời gian hay điểm dừng cho từng thao tác |
| Chú thích, khai báo không sinh hành vi hoặc mã chết | Vị trí nguồn → không có lệnh tương ứng | Không có địa chỉ thực thi để dừng |
| Mã khởi tạo, kiểm tra hoặc dọn dẹp do hệ thống sinh | Lệnh thực thi → không có dòng nguồn trực tiếp | Stack/profiler có thể hiển thị vị trí tổng hợp hoặc không rõ nguồn |
| Hàm được nội tuyến ở nhiều chỗ gọi | Một hàm nguồn → nhiều vùng mã trong hàm gọi | Cần ngữ cảnh gọi nội tuyến để phân biệt |
| Mã được biến đổi nhiều bước | Nguồn gốc → IR → mã cuối | Cần giữ hoặc ghép nhiều lớp ánh xạ |

### 6.1. Nội tuyến hàm (inlining)

Giả sử nguồn có hàm **kiem_tra(x)** được gọi tại hai nơi. Một bộ tối ưu có thể đặt nội dung hàm vào cả hai nơi gọi. Trên máy, sẽ không nhất thiết có lời gọi vật lý đến **kiem_tra** tại thời điểm đó.

Metadata tốt có thể lưu hai thông tin khác nhau: **đoạn thao tác này bắt nguồn từ thân hàm kiem_tra** và **nó đã được nội tuyến vào điểm gọi nào**. Nhờ vậy debugger có thể dựng một *khung logic* phản ánh vị trí nguồn, dù khung vật lý tương ứng không tồn tại.

### 6.2. Loại bỏ và sắp xếp lại mã

Trình tối ưu có thể:

- Loại bỏ phép tính không ảnh hưởng đến hành vi có thể quan sát.
- Tính trước một giá trị không đổi.
- Gộp biểu thức hoặc di chuyển phép toán đến vị trí thuận lợi.
- Thay đổi bố cục lệnh, sắp xếp khối cơ bản hoặc áp dụng phép tối ưu lời gọi.

Khi đó, việc “chạy đến dòng N” có thể không tương ứng một bước rõ ràng. **Dòng đang hiển thị là chỉ dẫn về nguồn gốc ngữ nghĩa**, đôi khi không phản ánh đúng thứ tự văn bản mà người đọc hình dung.

### 6.3. Biến “optimized out” và vị trí thay đổi

Một biến có thể:

- Chỉ tồn tại như hằng số trong mã máy.
- Có giá trị nằm ở một thanh ghi trong một đoạn và ở stack trong đoạn khác.
- Bị gộp với biến khác hoặc biến mất khỏi trạng thái vật lý.
- Có giá trị không thể tái dựng ở một điểm dừng cụ thể.

Thông tin gỡ lỗi có thể mô tả nơi tìm giá trị theo từng khoảng lệnh; nếu không đủ dữ liệu, công cụ nên báo biến **không sẵn có/đã tối ưu loại bỏ**. Không thể yêu cầu metadata biến một giá trị không còn tồn tại thành dữ liệu chắc chắn.

## 7. Debugger sử dụng ánh xạ như thế nào?

### 7.1. Breakpoint theo nguồn và theo lệnh

**Breakpoint theo nguồn** bắt đầu từ tệp + dòng/cột và phải được chuyển thành điểm thực thi phù hợp. **Breakpoint theo địa chỉ/lệnh** bắt đầu từ tọa độ thực thi; công cụ có thể ánh xạ ngược để giải thích nó bằng ngôn ngữ nguồn.

Kết quả phụ thuộc:

- Debugger có nạp đúng metadata không.
- Mã có bị tối ưu, dời vị trí hoặc tạo động không.
- Một dòng có nhiều điểm vào/nhánh hay không.
- Runtime có cho phép tạm dừng tại vị trí cụ thể không.

### 7.2. Step into, step over và step out

Các thao tác bước theo mã nguồn thường dùng metadata để tìm *vị trí nguồn tiếp theo có ý nghĩa*. Nhưng CPU hoặc VM vẫn chuyển trạng thái theo lệnh thực thi:

- **Step into:** cố gắng vào thao tác lời gọi ở mức nguồn, nếu công cụ có thể biểu diễn.
- **Step over:** cố gắng thực hiện lời gọi mà không dừng ở các bước bên trong.
- **Step out:** cố gắng chạy đến khi rời khỏi ngữ cảnh hàm đang quan sát.

Đó là **hành vi do debugger định nghĩa trên cơ sở runtime và metadata**, không phải lệnh máy phổ quát. Tối ưu và nội tuyến có thể làm những bước này khác kỳ vọng, còn mã bất đồng bộ có thể chuyển giữa nhiều ngữ cảnh.

### 7.3. Hiển thị biến và biểu thức

Khi dừng chương trình, debugger kết hợp **trạng thái hiện tại** với metadata về **phạm vi**, **kiểu** và **vị trí lưu**. Nếu trình gỡ lỗi có tính năng đánh giá biểu thức tùy ý, hành vi của biểu thức có thể phụ thuộc runtime và đôi khi có tác dụng phụ; cần hiểu cơ chế trước khi sử dụng trên môi trường nhạy cảm.

Không được nhầm **giá trị được trình gỡ lỗi tái dựng** với một bản sao bất biến của mọi giá trị đã tồn tại trong quá khứ. Khi chỉ có một snapshot tại điểm dừng, một số giá trị trước đó có thể không thể khôi phục.

## 8. Stack trace: khôi phục khung và gắn thông tin nguồn

Một stack trace hiển thị tên hàm, vị trí gọi hoặc chuỗi khung thực thi, nhưng để tạo nó có thể cần **hai công việc độc lập**:

1. **Unwinding:** tìm những khung/địa chỉ trả về liên quan từ trạng thái stack, thanh ghi và thông tin unwind hoặc quy ước thực thi.
2. **Symbolization:** biến những vị trí đó thành tên hàm, tệp và dòng thông qua ký hiệu, bảng vị trí và đúng tạo tác.

~~~mermaid
flowchart LR
    A["Trạng thái lúc dừng: PC, stack, thanh ghi"] --> U["Khôi phục các khung"]
    U --> F["Chuỗi vị trí thực thi"]
    F --> S["Tra ký hiệu + bảng vị trí"]
    M["Debug info của đúng bản build"] --> S
    S --> O["Tên hàm, tệp, dòng, ngữ cảnh nội tuyến"]
~~~

**Ví dụ giả định:** Hệ thống ghi lại:

~~~text
Chương trình: service-worker
Build ID: build-7c2
Frame 0: module-X + 0x02A4
Frame 1: module-X + 0x0150
~~~

Nếu có tạo tác debug mang **đúng ID build-7c2** và mô tả **module-X**, công cụ có thể ánh xạ hai offset này thành hàm và dòng nguồn. Nếu chỉ có file debug của **build-7c1**, kết quả có thể trông hợp lý nhưng sai về vị trí, nhất là khi bố cục mã đã đổi.

Lưu ý: địa chỉ trả về trong một khung không nhất thiết chính là địa chỉ của lệnh gọi. Cách chọn địa chỉ dùng để tra vị trí nguồn có thể cần quy ước riêng của công cụ/kiến trúc. Không nên tự ý áp một phép cộng/trừ cố định vào mọi địa chỉ mà chưa hiểu ý nghĩa mẫu đo hoặc địa chỉ khung.

### Stack thực thi và chuỗi nguyên nhân bất đồng bộ

Trong phần mềm có tác vụ, callback, coroutine hay cơ chế bất đồng bộ, một thao tác có thể được khởi tạo ở thời điểm khác hoặc trên luồng khác so với nơi phát sinh lỗi. Stack vật lý tại thời điểm lỗi có thể không chứa toàn bộ **chuỗi yêu cầu logic**.

Runtime hoặc thư viện quan sát có thể ghép **async stack trace**, dấu quan hệ cha–con hoặc trace phân tán. Đây là **thông tin bổ sung về quan hệ nguyên nhân**, không đồng nghĩa mọi khung đó cùng tồn tại vật lý trên một ngăn xếp máy tại thời điểm đo.

## 9. Từ địa chỉ runtime về vị trí trong tạo tác

Đối với mã máy, vị trí lệnh khi chạy đôi khi là **địa chỉ ảo đã được nạp**, trong khi thông tin gỡ lỗi mô tả offset hoặc địa chỉ theo cách khác. Công cụ cần xác định:

1. **Module/tạo tác nào** chứa địa chỉ đang quan sát.
2. **Vị trí nạp hoặc bảng ánh xạ segment** áp dụng cho module đó.
3. **Tọa độ tương ứng trong tạo tác** mà metadata có thể tra cứu.
4. **Định danh bản build** của module và bộ debug info.

Ví dụ tư duy đơn giản: nếu một module được nạp vào địa chỉ cơ sở **0x500000** và một vị trí thuộc module ở **0x5002A4**, offset tương đối là **0x2A4** *trong mô hình địa chỉ tuyến tính đơn giản đó*. Trong các hệ thống thực tế, phép chuyển có thể phụ thuộc segment, cách bố trí module, định dạng ảnh thực thi, relocations và quy tắc của công cụ. **Không mặc định luôn lấy địa chỉ trừ một base duy nhất là đúng.**

### ASLR và nạp động

Một module có thể được nạp ở địa chỉ khác giữa hai lần chạy, chẳng hạn do **Address Space Layout Randomization (ASLR)** hoặc bố cục bộ nhớ thay đổi. Vì vậy, địa chỉ tuyệt đối có thể khác dù mã không đổi. Thông thường phải ghi nhận **module + offset/định danh tạo tác** hoặc có đủ dữ liệu để quy đổi địa chỉ của đúng phiên chạy.

Đối với VM, việc quy đổi có thể đơn giản hơn vì tọa độ đã là **offset bytecode + định danh hàm/module**, nhưng vẫn cần phân biệt phiên bản bytecode đang được thực thi.

## 10. Mã được thông dịch, sinh động và tối ưu khi đang chạy

Không phải metadata gỡ lỗi nào cũng được tạo từ một bước build trước khi khởi chạy.

### 10.1. Bộ thông dịch AST

Một trình thông dịch có thể biết ngay **nút AST nào đang được đánh giá**, vì nút đã giữ thông tin vị trí nguồn. Stack trace ở mức ngôn ngữ được thông dịch có thể được xây từ khung lời gọi ảo và tọa độ nút; không nhất thiết cần địa chỉ máy của từng biểu thức.

### 10.2. Máy bytecode

Một VM có thể lưu bảng **offset bytecode → vị trí nguồn** và metadata khung của chương trình đang chạy. Nếu bộ thực thi của VM chính nó là mã máy được biên dịch, debugger ở mức máy chủ và debugger ở mức bytecode có thể thấy **hai lớp stack khác nhau**.

### 10.3. JIT và mã được tái tạo

Khi JIT biên dịch bytecode/IR thành mã máy, vị trí lệnh máy mới có thể được ánh xạ ngược đến IR và nguồn. Runtime có thể đăng ký các vùng mã và metadata với debugger/profiler. Khi một đoạn mã được tối ưu lại, thay thế hoặc giải phóng, các ánh xạ trước đó có thể hết hiệu lực.

Điều này tạo nhu cầu gắn metadata với **phiên bản và vòng đời vùng mã**, đặc biệt khi phân tích mẫu profiler thu được ở nhiều thời điểm. Một địa chỉ được tái sử dụng ở thời điểm khác không mặc nhiên đại diện cùng một đoạn chương trình.

### 10.4. Chuyển lại từ mã tối ưu sang trạng thái ít tối ưu

Một số runtime tối ưu động có cơ chế quay về cách thực thi ít tối ưu hơn khi giả định tối ưu không còn đúng. Để làm điều đó, runtime có thể cần metadata giúp tái dựng trạng thái logic phù hợp. Đây là **một chức năng của một số runtime**, khác với việc chỉ có một line table đơn giản.

## 11. Metadata nào cần có ở môi trường phát hành?

Một hệ thống cần cân bằng khả năng vận hành, dung lượng tạo tác và bảo vệ thông tin.

| Chiến lược | Lợi ích | Điểm cần lưu ý |
|---|---|---|
| Giữ debug info đầy đủ trong tạo tác thực thi | Thuận tiện cho chẩn đoán tại chỗ | Tăng kích thước; có thể tiết lộ tên, cấu trúc, đường dẫn nguồn |
| Tách debug info khỏi tạo tác chạy | Giảm dữ liệu trên máy chạy, vẫn symbolization được khi có kho thích hợp | Phải giữ quan hệ chính xác giữa bản chạy và bản debug |
| Chỉ giữ một số ký hiệu và unwind | Đủ cho một phần stack trace hoặc crash reporting | Dòng/biến/kiểu có thể thiếu |
| Dùng kho symbol/source map có kiểm soát | Hỗ trợ phân tích crash sau khi phát hành | Cần phân quyền, lưu trữ theo build ID và giữ dữ liệu đúng phiên bản |
| Không phát hành metadata gỡ lỗi | Có thể giảm kích thước và mức lộ thông tin | Việc điều tra crash, đặt breakpoint và phân tích profiler khó hơn |

**Strip** là thao tác loại bỏ một phần thông tin không cần để chạy khỏi tạo tác; mức độ loại bỏ tùy công cụ và định dạng. Không nên mặc định “đã strip” nghĩa là mất mọi tên, mọi unwind hoặc mọi khả năng chẩn đoán. Cũng không nên cho rằng giữ metadata đầy đủ là vô hại về bảo mật: nó có thể chứa tên nội bộ, cấu trúc kiểu và đường dẫn tệp nguồn.

Với một bản phát hành, nên có **quy trình lưu trữ metadata theo định danh tạo tác**, quản lý quyền truy cập và thời hạn giữ đủ để phân tích lỗi của các phiên bản còn đang sử dụng.

## 12. Chẩn đoán sai ánh xạ: quy trình kiểm tra

Giả sử hệ thống báo lỗi tại một dòng được hiển thị, nhưng đoạn nguồn hiện tại ở dòng đó không có thao tác tương ứng. Trước khi kết luận debugger sai, hãy kiểm tra theo thứ tự:

1. **Xác nhận bản chương trình đang chạy.** Đọc build ID, phiên bản và module thực sự được nạp; đừng suy từ tên file giống nhau.
2. **Xác nhận nguồn đúng bản.** Mã trong thư mục hiện tại có cùng revision/đầu vào sinh mã với bản chạy không? Mã sinh tự động hoặc bước biến đổi có được lưu phiên bản không?
3. **Xác nhận đúng metadata.** Bộ symbol/source map có ID tương ứng với tạo tác không? Có bị ghép dữ liệu của bản triển khai khác không?
4. **Kiểm tra tọa độ thực thi.** Đó là địa chỉ runtime, offset trong module, bytecode PC hay nút AST? Phép quy đổi về tạo tác có đúng không?
5. **Xem ngữ nghĩa vị trí.** Địa chỉ đang quan sát có thể là điểm trả về, vị trí mẫu profiler hoặc điểm kế tiếp sau một lệnh; các loại vị trí không hoàn toàn tương đương.
6. **Xem tối ưu và biến đổi.** Có inline, đổi thứ tự lệnh, loại bỏ mã hoặc chuyển từ bytecode sang JIT không?
7. **Xem unwind và bất đồng bộ.** Stack vật lý có bị thiếu khung, sai khung hoặc khác chuỗi logic do tác vụ bất đồng bộ không?
8. **Đối chiếu bằng chứng khác.** Log có phiên bản, trace hành vi, giá trị đầu vào, thời điểm phát sinh và đo lường I/O có khớp với giả thuyết không?

Quy trình này giúp tránh hai lỗi vận hành phổ biến: **gắn nhầm biểu tượng cho một bản phát hành** và **đọc dòng nguồn hiện tại như thể nó là nguồn đã tạo ra mã đang chạy**.

### Ví dụ xử lý sự cố phiên bản

Giả sử hai bản tạo tác có cùng tên **runtime-service**:

~~~text
Bản triển khai A:
  build ID = release-a17
  crash   = module-core + 0x02A4

Bản debug hiện có:
  build ID = release-a18
  tra offset 0x02A4 -> ten_ham_khac, dòng 88
~~~

Không thể khẳng định lỗi ở **dòng 88** chỉ vì công cụ đã trả kết quả. Cần **debug info của release-a17** hoặc bằng chứng xác thực khác về ánh xạ. Khi thiếu dữ liệu đúng phiên bản, báo cáo hợp lý hơn là **đã quan sát offset 0x02A4 nhưng chưa xác định được vị trí nguồn đáng tin cậy**.

## 13. Tương tác với log, trace và profiler

Thông tin gỡ lỗi là một nguồn giúp giải thích các dấu vết thực thi, nhưng mỗi loại quan sát có mục đích riêng:

| Dữ liệu quan sát | Ghi nhận gì? | Metadata gỡ lỗi giúp gì? | Giới hạn cần hiểu |
|---|---|---|---|
| **Crash dump / trạng thái lúc lỗi** | Một phần stack, thanh ghi, bộ nhớ và vị trí dừng | Khôi phục tên hàm/dòng/biến nếu còn đủ dữ liệu | Snapshot không phản ánh đầy đủ mọi thời điểm trước đó |
| **Stack trace** | Chuỗi khung hoặc ngữ cảnh gọi được dựng lại | Symbolization và nguồn gốc vị trí | Có thể thiếu khung vật lý hoặc không chứa toàn bộ chuỗi bất đồng bộ |
| **Sampling profiler** | Các vị trí thực thi được lấy mẫu theo thời gian/sự kiện | Gom mẫu theo hàm, dòng, ngữ cảnh nội tuyến | Mẫu là ước lượng; không phải đếm chính xác số lần chạy mỗi dòng |
| **Tracing/instrumentation** | Chuỗi sự kiện hoặc span được ứng dụng/runtime ghi nhận | Gắn sự kiện với tên mã và phiên bản | Chỉ quan sát được nơi đã instrument hoặc trace có mặt |
| **Log ứng dụng** | Thông điệp/sự kiện theo điểm ghi log | Nối thông điệp với vị trí mã trong phiên bản phù hợp | Log có thể thiếu sự kiện, sai thứ tự giữa tác vụ hoặc thiếu ngữ cảnh |

Khi profiler báo một “dòng nóng”, hãy hiểu rằng thời gian có thể được **quy về** dòng đó qua lấy mẫu và ánh xạ; không nhất thiết tất cả thời gian đều là CPU thực thi đúng một biểu thức ở dòng ấy. Với trình biên dịch tối ưu, vài dòng nguồn có thể chia sẻ cùng đoạn mã; với I/O, phần lớn độ trễ có thể là thời gian chờ.

Đo lường cũng có chi phí. Việc theo dõi từng lệnh, mỗi truy cập biến hoặc ghi toàn bộ giá trị vào log có thể làm thay đổi thời gian chạy và tạo rủi ro lộ dữ liệu. Chọn mức quan sát phù hợp với câu hỏi cần trả lời.

## 14. Quy tắc thiết kế metadata dễ kiểm chứng

Khi xây một interpreter, máy ảo, bộ chuyển đổi mã hoặc hệ thống phân phối tạo tác, hãy cân nhắc:

**Ở bước tạo mã:**

1. Gắn vị trí nguồn vào cấu trúc ngay khi parsing nếu cần gỡ lỗi theo nguồn.
2. Đưa thông tin nguồn qua các phép biến đổi IR hoặc ghi rõ khi không thể giữ quan hệ chính xác.
3. Gắn định danh tạo tác/bản build vào mã chạy và metadata tương ứng.
4. Lưu thông tin nội tuyến, tên ký hiệu, vị trí biến và unwind khi chức năng chẩn đoán cần chúng.
5. Kiểm tra bảng vị trí trên **chính tạo tác cuối**, không chỉ trên biểu diễn trung gian trước tối ưu.

**Ở bước nạp và thực thi:**

1. Ghi nhận module nào đã nạp, offset/địa chỉ và phiên bản cụ thể.
2. Nếu có mã sinh động, công bố đăng ký/hủy metadata theo vòng đời của đoạn mã.
3. Phân biệt stack vật lý, khung lời gọi ảo và chuỗi nguyên nhân bất đồng bộ.
4. Thiết lập mức quyền phù hợp khi truy cập symbol, mã nguồn và dữ liệu trạng thái.

**Ở bước chẩn đoán:**

1. Chỉ symbolization bằng metadata **khớp đúng build ID** hoặc tiêu chí tương đương được xác thực.
2. Khi thiếu dữ liệu, hiển thị **địa chỉ/offset chưa giải được** thay vì đoán tên hàm hoặc dòng.
3. Ghi rõ điều kiện tối ưu và loại địa chỉ đo (PC lúc dừng, return address, mẫu profiler...).
4. Tách **quan sát chắc chắn** khỏi **suy luận về nguồn gốc/nguyên nhân**.

### Kiểm tra minh họa đối với máy bytecode

Một bộ chuyển đổi có thể tự kiểm tra bằng cách thực thi cùng một đầu vào với hai chế độ: có và không có metadata gỡ lỗi. **Kết quả và tác dụng phụ của chương trình phải tuân thủ cùng ngữ nghĩa**, còn chế độ có metadata bổ sung khả năng giải thích tọa độ lệnh.

Đối với ví dụ ở mục 5, bộ kiểm tra có thể đặt VM dừng tại offset **0x014**, rồi xác nhận bảng ánh xạ dẫn về **dòng 4** của đúng tệp nguồn. Kiểm tra cần lặp với rẽ nhánh và đoạn mã bị tối ưu để tránh chỉ kiểm tra đường chạy tuyến tính.

## 15. Bài tập vận dụng

### Bài 1 — Đọc ánh xạ bytecode

Dùng bảng ở mục 5 để trả lời:

1. Nếu PC của VM là **0x00C**, vị trí nguồn minh họa thuộc dòng nào?
2. Nếu PC là **0x01C**, dòng nguồn và nhánh điều khiển có thể là gì?
3. Vì sao đặt breakpoint ở dòng 2 không đồng nghĩa chỉ có một offset thực thi?
4. Nếu dòng 1 chỉ là khai báo theo mô hình biên dịch đang dùng, tại sao có thể không có lệnh riêng gắn với dòng 1?

**Đáp án định hướng:** 0x00C thuộc **dòng 3**; 0x01C thuộc **dòng 5** sau khi nhánh điều kiện không được chọn. Dòng 2 tạo nhiều lệnh nên công cụ phải chọn các điểm dừng theo ngữ nghĩa; khai báo có thể không sinh thao tác độc lập ở mô hình này.

### Bài 2 — Phân biệt unwind và symbolization

Một crash dump chứa vài địa chỉ khung, nhưng công cụ chỉ hiển thị tên module và offset. Hãy nêu hai nhóm dữ liệu cần kiểm tra riêng:

- Dữ liệu nào giúp **khôi phục thêm khung gọi**?
- Dữ liệu nào giúp **hiển thị tên hàm, tệp và dòng** cho những khung đã biết?

**Đáp án định hướng:** Unwind/quy ước khung phục vụ khôi phục khung; ký hiệu và bảng vị trí nguồn phục vụ symbolization. Có một loại không đảm bảo có loại còn lại.

### Bài 3 — Tối ưu và giá trị biến

Một trình gỡ lỗi hiện tên biến trong mã nguồn nhưng ghi **value unavailable**. Hãy nêu ba giải thích có thể xảy ra và thêm thông tin cần có để phân biệt: phạm vi sống đã kết thúc, biến bị tối ưu loại bỏ, vị trí lưu không được mô tả hoặc dữ liệu runtime không đọc được. Vì sao không nên tự gán giá trị “0” khi công cụ không tìm được biến?

### Bài 4 — Debug metadata của sai phiên bản

Một hệ thống nhận crash báo **module-Z + 0x0300**, build ID **b42**; kho ký hiệu chỉ có **b41**. Hãy viết báo cáo tạm thời với phần:

- **Bằng chứng đã có:** module, offset, build ID.
- **Thông tin chưa thể kết luận:** tên hàm, dòng nguồn cụ thể.
- **Bước cần làm:** tìm debug info khớp **b42**, xác minh tạo tác chạy và revision nguồn.

### Bài 5 — Thiết kế nguồn–thực thi cho interpreter

Bạn xây máy bytecode có các lệnh **LOAD, ADD, JUMP, CALL, RETURN**. Hãy đề xuất:

1. Cấu trúc bảng **(hàm, offset) → (tệp, dòng, cột)**.
2. Cách biểu diễn nhiều offset cùng một dòng nguồn.
3. Cách giữ thông tin dòng nguồn khi một lời gọi được nội tuyến.
4. Cách kiểm tra phiên bản của bytecode và bảng ánh xạ.
5. Cách hiển thị lỗi nếu không có ánh xạ, nhưng vẫn còn offset và tên module.

**Tiêu chí đánh giá:** Câu trả lời đúng cần phân biệt **tọa độ thực thi, tọa độ nguồn, danh tính tạo tác và trạng thái tại thời điểm quan sát**. Không được giả định một dòng luôn sinh ra một lệnh.

## 16. Bộ câu hỏi tổng kết

Trước khi tin một tên hàm hoặc dòng nguồn do công cụ chẩn đoán trả ra, hãy tự hỏi:

1. **Sự kiện thực tế được quan sát ở đâu?** PC mã máy, bytecode PC, nút AST, địa chỉ trả về hay mẫu profiler?
2. **Sự kiện thuộc tạo tác và bản build nào?** Có xác định chính xác module đang nạp không?
3. **Metadata nào được dùng?** Line table, source map, ký hiệu, thông tin biến/kiểu hay unwind?
4. **Phép quy đổi vị trí có đúng không?** Đã tính đến nạp động, địa chỉ tương đối, VM hoặc mã sinh khi chạy chưa?
5. **Quan hệ nguồn–thực thi có duy nhất không?** Có inline, tối ưu, mã sinh hoặc dòng không tạo lệnh không?
6. **Công cụ đang trình bày điều gì là dữ kiện, điều gì là suy luận?** Có biến hay khung nào không thể tái dựng không?
7. **Có đủ bằng chứng độc lập để chẩn đoán nguyên nhân?** Log, trace, đầu vào, trạng thái và số đo có nhất quán không?

**Thông tin gỡ lỗi và ánh xạ nguồn–thực thi tạo thành cầu nối giữa hai góc nhìn:** góc nhìn *cấu trúc chương trình* của người phát triển và góc nhìn *vị trí lệnh, trạng thái, sự kiện* của runtime. Cầu nối này hữu ích khi đúng **tạo tác, đúng phiên bản, đúng ngữ cảnh và đúng giới hạn ánh xạ**. Hiểu các nguyên tắc đó cho phép gỡ lỗi và phân tích phần mềm mà không phụ thuộc vào ngôn ngữ lập trình nào.
