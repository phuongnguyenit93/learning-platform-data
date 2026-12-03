# Mã độc lập vị trí, địa chỉ và thông tin tái định vị

Một chương trình đã được biên dịch có thể chứa chỉ dẫn truy cập dữ liệu, gọi hàm và nhảy đến những vị trí khác trong bộ nhớ. Nhưng **địa chỉ tại thời điểm tạo mã** có thể khác **địa chỉ thực tế khi mã được nạp để chạy**. Làm thế nào để chương trình vẫn hoạt động nếu hệ điều hành đặt nó ở một vị trí khác dự kiến, hoặc cùng một thư viện được nạp vào nhiều tiến trình tại những địa chỉ khác nhau?

Câu trả lời liên quan đến ba khái niệm: **địa chỉ**, **mã độc lập vị trí** (*position-independent code*, PIC) và **thông tin tái định vị** (*relocation information*). Chúng là nền tảng của cách các tạo tác chương trình được liên kết, nạp và thực thi.

Bài học thuộc chương **Mã và tạo tác** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là **runtime của chương trình và phần mềm nói chung**, gồm những cơ chế và điều kiện hỗ trợ chương trình thực thi; không gắn riêng với một ngôn ngữ lập trình, máy ảo hay định dạng tệp.

## 1. Vì sao vị trí của mã trong bộ nhớ lại quan trọng?

Xét một chương trình có hai công việc:

1. Đọc một giá trị lưu trong vùng dữ liệu.
2. Gọi một đoạn mã xử lý giá trị đó.

Để thực hiện, mã máy phải xác định **vị trí** của dữ liệu và chỉ dẫn cần gọi. Nếu mã đã chứa cứng địa chỉ `0x00401000` nhưng khi chạy vùng chứa dữ liệu lại nằm ở `0x70401000`, truy cập theo địa chỉ cũ có thể sai hoặc bị từ chối.

Tình huống này xảy ra khi:

- Hệ điều hành sắp xếp không gian địa chỉ khác nhau giữa các lần chạy.
- Một thư viện dùng chung được nạp ở vị trí khác trong các tiến trình.
- Một tạo tác được liên kết hoặc nạp cùng các thành phần khác, khiến vị trí của mã và dữ liệu thay đổi.
- Hệ thống có cơ chế **ASLR** (*Address Space Layout Randomization*) nhằm làm khó việc đoán trước vị trí của các vùng nhớ.
- Bootloader hoặc chương trình chủ đặt một khối mã tại địa chỉ khác với địa chỉ từng được dự kiến.

**Vấn đề cốt lõi:** chỉ dẫn có tham chiếu địa chỉ phải tiếp tục trỏ đến **đúng đối tượng** dù vị trí nạp thay đổi. PIC và relocation giải quyết các phần khác nhau của vấn đề này.

## 2. Phân biệt các loại địa chỉ và độ lệch

Trước khi nói về PIC, cần chỉ rõ **địa chỉ trong không gian nào**. Cùng một tạo tác có thể có nhiều cách xác định vị trí.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **File offset** | Vị trí byte tính từ đầu tệp trên đĩa | Byte tại offset `0x400` trong tệp |
| **Section/segment offset** | Vị trí tương đối trong một section hoặc vùng được nạp | Hàm nằm cách đầu vùng mã `0x1200` byte |
| **Địa chỉ ảo (virtual address)** | Địa chỉ mà mã trong tiến trình sử dụng theo mô hình địa chỉ của hệ thống | `0x70001200` trong không gian địa chỉ tiến trình |
| **Base address / load base** | Mốc tham chiếu mà loader dùng để xác định vị trí của một vùng hoặc image | `0x70000000` |
| **Địa chỉ hoặc vị trí tương đối** | Độ lệch tới một mốc như đầu image, thanh ghi đếm lệnh hoặc một bảng | `+0x1200` so với load base |
| **Địa chỉ vật lý** | Vị trí trong bộ nhớ vật lý hoặc hệ thống địa chỉ phần cứng | Thường không được ứng dụng user space truy cập bằng cùng địa chỉ ảo |
| **Symbol (ký hiệu)** | Tên logic cho hàm, dữ liệu hoặc một điểm liên kết, cần được ánh xạ sang vị trí cụ thể | `process_order`, `config_table` |

Hai lưu ý quan trọng:

- **File offset không mặc định bằng địa chỉ ảo hay độ lệch tương đối khi nạp.** Định dạng tệp có thể chứa header, khoảng trống căn chỉnh và những vùng không được nạp nguyên vẹn vào bộ nhớ. Loader dựa trên metadata của định dạng để ánh xạ các vùng.
- **Load base không phải lúc nào cũng là byte đầu tiên của tệp hoặc vùng đầu tiên được ánh xạ.** Tên gọi và phép tính cụ thể phụ thuộc định dạng và quy ước của loader; các ví dụ sau sử dụng mô hình giả định đơn giản để nhìn rõ nguyên tắc.

Trên hệ điều hành có bộ nhớ ảo, hai tiến trình có thể cùng báo một **địa chỉ ảo** nhưng địa chỉ ấy trỏ tới các trang vật lý khác nhau. Ngược lại, một trang mã dùng chung có thể được ánh xạ vào nhiều tiến trình tại các địa chỉ ảo khác nhau. Khi bàn về địa chỉ của chương trình, thường cần nói rõ **địa chỉ ảo trong tiến trình nào**.

## 3. Mã độc lập vị trí (PIC) là gì?

**Position-independent code (PIC)** là mã được tạo để có thể thực thi đúng khi **vị trí nạp của chính khối mã thay đổi**, mà không phải sửa trực tiếp các chỉ dẫn chỉ vì thay đổi vị trí ấy. Thiết kế thường ưu tiên **định địa chỉ tương đối** và những cơ chế gián tiếp thích hợp thay cho việc gắn cứng các địa chỉ tuyệt đối vào chỉ dẫn.

Giả sử hai đoạn mã cùng nằm trong một image:

```text
Tại vị trí nạp A:
  điểm gọi  : 0x70000300
  hàm đích  : 0x70000900
  chênh lệch: +0x600

Tại vị trí nạp B:
  điểm gọi  : 0x72000300
  hàm đích  : 0x72000900
  chênh lệch: +0x600
```

Nếu cả hai vị trí cùng dịch chuyển một lượng `+0x02000000`, **khoảng cách giữa chúng vẫn là `0x600`**. Một chỉ dẫn nhảy/gọi tương đối có thể tận dụng đặc điểm này. Trên kiến trúc mà displacement được tính từ cuối chỉ dẫn, giá trị máy thực tế còn phải trừ chiều dài chỉ dẫn; ví dụ dùng vị trí **đầu** lệnh ở trên chỉ để minh họa tính bất biến của khoảng cách.

### 3.1. Những kỹ thuật hỗ trợ PIC

Một hệ thống có thể kết hợp các kỹ thuật sau, tùy kiến trúc CPU và định dạng nhị phân:

- **Truy cập tương đối với bộ đếm lệnh** (*PC-relative addressing*): xác định đích bằng một độ lệch so với vị trí lệnh hiện tại hoặc vị trí tham chiếu do kiến trúc định nghĩa. Khi mã và đích cùng dịch chuyển, độ lệch có thể giữ nguyên.
- **Thanh ghi gốc hoặc điểm neo địa chỉ**: dùng một thanh ghi hay giá trị mốc, từ đó truy cập dữ liệu tại offset tương đối.
- **Bảng địa chỉ gián tiếp**, thường gọi là **GOT** (*Global Offset Table*) trong hệ sinh thái ELF: mã truy cập một ô bảng bằng cách phù hợp với PIC; ô bảng chứa địa chỉ thực tế của dữ liệu/hàm và có thể được loader điền hoặc cập nhật.
- **Stub hoặc bảng chuyển lời gọi**, ví dụ **PLT** (*Procedure Linkage Table*) trong nhiều hệ ELF: cung cấp đường gọi gián tiếp tới hàm ngoài module để hỗ trợ liên kết động.

Đây là **các cơ chế điển hình**, không phải yêu cầu rằng mọi PIC đều có GOT/PLT. Định dạng PE, Mach-O, firmware hoặc mã nạp tùy chỉnh có thể dùng bảng, stub hay bản ghi liên kết mang tên và cách tổ chức khác nhau.

### 3.2. PIC không có nghĩa mọi con trỏ đều là địa chỉ tương đối

Một đối tượng dữ liệu có thể chứa **con trỏ tuyệt đối** trỏ tới vị trí thực tế khi chạy. PIC có thể truy cập đối tượng này mà không cần sửa mã lệnh, nhưng địa chỉ trong đối tượng hoặc trong bảng gián tiếp vẫn cần được tính đúng. Loader có thể áp dụng relocation vào **dữ liệu hoặc bảng địa chỉ**.

Vì thế, phát biểu chính xác là: **PIC giảm hoặc tránh nhu cầu sửa những chỉ dẫn mã khi thay đổi vị trí nạp**. Nó **không mặc nhiên loại bỏ tất cả relocation**, mọi phụ thuộc địa chỉ hay mọi công việc liên kết lúc chạy.

## 4. Thông tin tái định vị (relocation information) giải quyết điều gì?

**Relocation** là quá trình điều chỉnh hoặc xác lập một tham chiếu địa chỉ khi vị trí thực tế của đối tượng, symbol hay vùng được nạp đã được biết. **Thông tin tái định vị** là metadata cho công cụ liên kết hoặc nạp biết **phải xử lý tham chiếu nào, theo quy tắc nào**.

Một bản ghi relocation thường mô tả hoặc cho phép suy ra:

- **Vị trí cần xử lý** (*relocation site*): vị trí của trường dữ liệu hoặc một phần chỉ dẫn phải cập nhật.
- **Loại relocation**: công thức hoặc kiểu tham chiếu, chẳng hạn địa chỉ tuyệt đối, tương đối với PC hoặc tương đối với base.
- **Symbol hoặc vùng đích**: thực thể cần định địa chỉ, nếu loại relocation có dùng symbol.
- **Addend (phụ số)**: hằng số tham gia phép tính; có định dạng lưu trực tiếp trong bản ghi, có định dạng lấy nó từ vị trí cần sửa.

Không phải bản ghi nào cũng chứa đủ bốn trường dưới cùng một hình thức. Sự diễn giải phụ thuộc **định dạng đối tượng, kiến trúc CPU và kiểu relocation cụ thể**.

### 4.1. Ba công thức thường gặp

Đặt:

- `S`: địa chỉ thực tế của symbol đích;
- `A`: addend;
- `P`: địa chỉ vị trí tham chiếu (*place*) theo quy tắc của loại relocation;
- `B`: load base theo quy ước của định dạng.

Trong nhiều định dạng và kiến trúc, có những kiểu phép tính tương tự:

| Kiểu tham chiếu | Công thức khái niệm | Đặc điểm |
| --- | --- | --- |
| Tuyệt đối | `S + A` | Trường nhận địa chỉ thực tế hoặc một giá trị phụ thuộc địa chỉ tuyệt đối |
| Tương đối với vị trí tham chiếu | `S + A - P` | Có thể không đổi nếu `S` và `P` cùng dịch chuyển |
| Tương đối với base | `B + A` | Thường dùng khi đã biết offset bên trong image và chỉ cần cộng base |

**Đây là công thức minh họa, không phải đặc tả chung cho mọi relocation.** Một relocation có thể yêu cầu bit shift, giới hạn độ rộng, mask bit, ghép nhiều trường chỉ dẫn hoặc xử lý đặc biệt. Một số lỗi relocation xuất hiện khi độ lệch không biểu diễn được trong độ rộng trường dành sẵn.

### 4.2. Relocation lúc liên kết và relocation lúc nạp

Hai thời điểm thường gặp:

**Liên kết tĩnh / link-time relocation.** Một hoặc nhiều *object file* chứa mã, dữ liệu, symbol và bản ghi relocation. **Linker** quyết định cách đặt các phần trong đầu ra, giải quyết những tham chiếu đã biết và ghi giá trị tương ứng. Nhiều relocation được xử lý hoàn toàn ở đây, không cần mang sang lần chạy.

**Nạp / load-time relocation.** Khi vị trí thực tế hoặc địa chỉ của symbol chỉ được xác định lúc nạp, **loader** hoặc **dynamic linker** xử lý các relocation còn lại trước khi những tham chiếu đó được sử dụng. Tùy hệ thống, một số liên kết động có thể được hoàn tất ở lần gọi đầu hoặc tại thời điểm khác khi chương trình đang chạy.

Một chương trình dùng mã vị trí cố định cũng có thể dùng relocation để thích ứng khi bị nạp ở địa chỉ khác, nhưng cách này thường đòi hỏi **sửa nội dung được nạp**. PIC ưu tiên giữ mã lệnh không cần sửa vì thay đổi base; các relocation còn lại có thể nằm ở vùng dữ liệu hoặc bảng địa chỉ.

## 5. Từ object file đến bộ nhớ lúc chạy

Một đường đi phổ biến đối với phần mềm có khâu liên kết mã máy:

```mermaid
flowchart TD
    A["Mã nguồn hoặc logic chương trình"]
    B["Compiler / assembler"]
    C["Object file: mã, dữ liệu, symbol, relocation"]
    D["Linker"]
    E["Executable hoặc thư viện: các vùng nạp, symbol và relocation còn cần"]
    F["Loader / dynamic linker"]
    G["Không gian địa chỉ khi chạy"]
    H["Thực thi: CPU, bộ nhớ, dịch vụ hệ điều hành"]
    A --> B --> C --> D --> E --> F --> G --> H
    D -.->|"Giải quyết relocation tại link time"| E
    F -.->|"Ánh xạ vùng và giải quyết relocation còn lại"| G
```

Tùy nền tảng, bước nạp do hệ điều hành, một bộ nạp trong user space, firmware hoặc chương trình chủ đảm nhận. Không phải mọi hệ thống đều có assembler, linker hoặc object file theo đúng sơ đồ. **Mô hình nền tảng** vẫn là: tạo tác mang những tham chiếu cần liên kết với vị trí thực tế, và phải có thành phần xử lý những tham chiếu đó khi cần.

### Các vai trò cần phân biệt

| Thành phần | Trách nhiệm điển hình | Điều nó không tự bảo đảm |
| --- | --- | --- |
| **Compiler/assembler** | Tạo biểu diễn máy và tham chiếu cần được giải quyết | Không nhất thiết biết địa chỉ cuối cùng của mọi symbol |
| **Object file** | Lưu mã, dữ liệu, symbol và relocation chưa xử lý hết | Không đồng nghĩa với tiến trình đang chạy |
| **Linker** | Ghép các đơn vị, bố trí vùng, giải quyết tham chiếu đã biết | Không luôn biết vị trí nạp thực tế khi ASLR hoạt động |
| **Executable/shared library** | Tạo tác có metadata hướng dẫn nạp và liên kết | Không bảo đảm mọi phụ thuộc runtime đều có sẵn |
| **Loader/dynamic linker** | Ánh xạ vùng nhớ, xử lý relocation và symbol cần thiết, chuẩn bị chuyển điều khiển | Không làm cho mã sai ngữ nghĩa trở thành đúng |
| **Runtime/môi trường thực thi** | Cung cấp bối cảnh để mã đã nạp hoạt động: địa chỉ, quyền, thư viện, tài nguyên | Không đồng nhất với riêng một bộ linker hay loader |

Trong các định dạng ELF, PE/COFF hoặc Mach-O, tên section, bảng symbol và cách biểu diễn relocation có thể khác nhau. Cũng cần phân biệt **section dành cho tổ chức/link** với **segment hoặc vùng ánh xạ khi nạp**: chúng có quan hệ nhưng không tương đương một-một.

## 6. Ví dụ số: cùng một image tại hai load base

Giả định một image có **dữ liệu tại offset tương đối `0x1240`** so với load base. Một chương trình tham chiếu dữ liệu này. Ta không cần chọn kiến trúc CPU hay định dạng tệp cụ thể để tính địa chỉ khái niệm:

| Phiên chạy | Load base `B` | Offset `R` | Địa chỉ ảo `B + R` |
| --- | --- | --- | --- |
| Lần A | `0x70000000` | `0x1240` | `0x70001240` |
| Lần B | `0x72000000` | `0x1240` | `0x72001240` |

Điều giữ nguyên là **offset `0x1240`**, còn địa chỉ ảo thay đổi vì load base thay đổi.

### Trường hợp 1: truy cập tương đối bên trong image

Nếu mã có thể tìm dữ liệu bằng một offset tương đối thích hợp (ví dụ tương đối với PC hoặc thanh ghi gốc), cùng mã lệnh có thể hoạt động tại cả hai base. Loader không nhất thiết phải sửa chỉ dẫn đó.

### Trường hợp 2: một ô dữ liệu chứa địa chỉ tuyệt đối

Giả sử image có ô `pointer_slot` cần chứa **địa chỉ ảo tuyệt đối của dữ liệu trên**. Khi image được nạp, loader phải xác định `B + 0x1240` và điền vào ô này nếu đầu ra chưa chứa được địa chỉ đúng cho lần chạy đó.

```text
Image có:
  offset dữ liệu        = 0x1240
  pointer_slot          = [cần địa chỉ thật]
  relocation            = "điền địa chỉ base + 0x1240 vào pointer_slot"

Lần chạy A: pointer_slot -> 0x70001240
Lần chạy B: pointer_slot -> 0x72001240
```

Trong hai trường hợp, **chỉ dẫn mã có thể không đổi**, trong khi một ô dữ liệu hoặc bảng địa chỉ phải mang giá trị khác nhau. Đây là cách hiểu quan trọng về mối liên hệ giữa **PIC** và **dynamic relocation**.

### Trường hợp 3: tham chiếu tới symbol ở thư viện khác

Giả sử chương trình gọi một hàm nằm trong thư viện được nạp riêng. Khoảng cách giữa chương trình và thư viện **không nhất thiết cố định** khi mỗi image được đặt ở một base khác nhau. Hệ thống có thể dùng một bảng địa chỉ hoặc stub đã được bố trí trong module gọi; dynamic linker giải quyết vị trí hàm ở thư viện đích và ghi địa chỉ thích hợp vào bảng.

Không nên suy ra rằng mọi lệnh gọi ngoài module đều bắt buộc dùng cùng một kiểu bảng hoặc giải quyết symbol vào cùng một thời điểm. Chi tiết phụ thuộc cơ chế liên kết động của nền tảng.

## 7. Phân biệt PIC, PIE, relocation và ASLR

Bốn thuật ngữ liên quan mật thiết nhưng trả lời những câu hỏi khác nhau:

| Thuật ngữ | Câu hỏi trọng tâm | Ý nghĩa |
| --- | --- | --- |
| **PIC** | Mã có thực thi đúng dù vị trí nạp thay đổi không? | Cách tạo **mã** hạn chế phụ thuộc vào địa chỉ tuyệt đối của chính nó |
| **PIE** (*Position-Independent Executable*) | Tệp thực thi có được xây dựng để nạp ở nhiều base khác nhau không? | Kiểu **tạo tác thực thi** có khả năng được đặt ở những vị trí nạp khác nhau |
| **Relocation** | Tham chiếu nào cần được giải quyết hoặc chỉnh khi bố trí mã? | Metadata và cơ chế tính/điền các giá trị địa chỉ |
| **ASLR** | Hệ thống có thay đổi vị trí các vùng nhớ giữa các lần chạy không? | Kỹ thuật ngẫu nhiên hóa cách bố trí không gian địa chỉ khi được hỗ trợ và bật |

Mối liên hệ thực tế:

- **Thư viện dùng chung** thường được xây dựng với mã hỗ trợ nạp vào nhiều vị trí. Điều này tạo điều kiện dùng chung nội dung các trang mã và tránh phải sửa chỉ dẫn ở mỗi lần nạp.
- **Tệp thực thi PIE** thường sử dụng những kỹ thuật PIC hoặc cơ chế tương đương để loader có thể đặt image ở base thay đổi. Khả năng ngẫu nhiên hóa còn phụ thuộc chính sách và cấu hình hệ điều hành.
- **ASLR không đồng nghĩa PIC.** ASLR là chính sách bố trí địa chỉ; PIC/PIE và relocation là các cơ chế giúp tạo tác tương thích với việc bố trí đó.
- **PIC không đồng nghĩa “không có relocation”.** Một image PIC vẫn có thể có các relocation trong bảng địa chỉ, vùng dữ liệu hoặc metadata khác.
- **Có relocation không tự làm mã trở thành PIC.** Nếu loader cần sửa chỉ dẫn mã do một tham chiếu tuyệt đối, image có thể chạy được sau khi sửa, nhưng mã đó vẫn có phụ thuộc vị trí trước bước sửa.

ASLR làm giảm khả năng đoán địa chỉ cố định trong một số kiểu tấn công, nhưng **không bảo đảm chống mọi khai thác bộ nhớ**. Tác dụng phụ thuộc độ ngẫu nhiên, các vùng được hỗ trợ và khả năng rò rỉ địa chỉ. Việc giảm relocation phải sửa trực tiếp trang mã cũng thường thuận lợi cho chia sẻ trang và chính sách bảo vệ bộ nhớ.

## 8. GOT, PLT và bảng gián tiếp: địa chỉ được biết lúc nào?

Xét một chương trình gọi hàm `process_order` nằm ở thư viện khác. Nếu địa chỉ của hàm chưa biết khi biên dịch, việc ghi cứng địa chỉ tuyệt đối vào chỉ dẫn gọi sẽ gây khó khăn cho tính di động theo vị trí.

Một cơ chế phổ biến dùng **bảng địa chỉ gián tiếp**:

```text
Chỉ dẫn gọi / stub của module A
    -> truy cập một ô trong bảng nội bộ của A
    -> ô bảng chứa địa chỉ thực tế của process_order
    -> chuyển điều khiển tới thư viện B
```

Trong ELF, hai thuật ngữ thường gặp là:

- **GOT (Global Offset Table):** chứa những ô địa chỉ để mã PIC truy cập dữ liệu hoặc đích liên kết động qua một điểm tham chiếu thích hợp.
- **PLT (Procedure Linkage Table):** tập hợp các stub hỗ trợ gọi hàm trong một số cách liên kết động; thường phối hợp với các ô GOT.

Loader/dynamic linker có thể giải quyết symbol **trước khi chương trình bắt đầu thực thi logic chính** (*eager binding*) hoặc **khi một lời gọi được thực hiện lần đầu**, nếu nền tảng và chính sách cho phép (*lazy binding*). Những hệ thống khác có thể dùng cơ chế không mang tên GOT/PLT và cách giải quyết symbol khác. Không nên áp dụng các thuật ngữ riêng của ELF như một đặc tả chung cho mọi chương trình.

**Đánh đổi:** bảng gián tiếp hỗ trợ địa chỉ thay đổi và giảm sửa mã, nhưng có thể thêm lượt tra bảng, yêu cầu bảo vệ/kiểm soát các ô địa chỉ và chi phí giải quyết symbol. Cơ chế bảo vệ bảng sau giai đoạn relocation có thể được dùng để giảm rủi ro bị ghi đè trái phép.

## 9. Mã, dữ liệu và chính sách bảo vệ bộ nhớ

Tại runtime, hệ điều hành hoặc loader thường bố trí các vùng nhớ với quyền khác nhau:

- **Vùng mã:** thường cần quyền thực thi và đọc; cố gắng hạn chế ghi sau khi đã nạp.
- **Dữ liệu chỉ đọc:** có thể chứa hằng số và metadata không cần chỉnh trong quá trình chạy thông thường.
- **Dữ liệu có thể ghi:** chứa trạng thái chương trình, con trỏ và các ô bảng cần cập nhật.
- **Heap/stack và các vùng riêng:** phục vụ cấp phát động và thực thi, theo chính sách nền tảng.

Nếu relocation đòi hỏi chỉnh trực tiếp trang mã, hệ thống có thể phải sử dụng một quy trình đặc biệt để sửa và sau đó bảo vệ lại vùng liên quan. Những **text relocation** như vậy thường kém thuận lợi cho chia sẻ trang và chính sách hạn chế bộ nhớ vừa ghi vừa thực thi. Thiết kế PIC thường hướng đến việc giữ vùng mã ít phải chỉnh theo base, nhưng không nên mặc định mọi image PIC đều có cùng bố cục và quyền bộ nhớ.

Một nguyên tắc bảo vệ thường gặp là **W^X**: vùng bộ nhớ không đồng thời có quyền ghi (*writable*) và thực thi (*executable*). Đây là **chính sách an toàn**, không phải định nghĩa PIC hay relocation. Hệ thống có thể cần những bước nạp, relocation và điều chỉnh quyền thích hợp để đáp ứng chính sách.

## 10. Trường hợp không có loader hay hệ điều hành phổ thông

**Runtime** vẫn có ý nghĩa trên firmware, hệ thống nhúng, bootloader hoặc chương trình chạy trực tiếp trên phần cứng, dù không có hệ điều hành đa nhiệm và không có ASLR.

Một chương trình nhúng có thể:

- Được **liên kết cho địa chỉ cố định**, rồi nạp đúng vào vùng ROM/RAM đã biết. Khi đó nhiều tham chiếu được giải quyết trước, việc tái định vị lúc chạy có thể không cần thiết.
- Được **copy từ flash sang RAM** hoặc đặt ở một trong nhiều vùng nhớ; bootloader có thể dựa trên relocation hoặc cơ chế mã độc lập vị trí để bảo đảm các tham chiếu đúng.
- Dùng **bảng vector, địa chỉ ngoại vi và bản đồ bộ nhớ cố định** theo phần cứng; PIC không có nghĩa mọi địa chỉ phần cứng đều được thay bằng tham chiếu tương đối.

Trên một số hệ thống, địa chỉ mà CPU dùng gần với địa chỉ phần cứng hơn so với mô hình bộ nhớ ảo của tiến trình. Vì vậy, không nên áp dụng máy móc quy tắc `địa chỉ ảo của tiến trình = load base + offset` cho mọi thiết bị. Bản chất bài toán vẫn là **tham chiếu địa chỉ phải nhất quán với nơi mã và dữ liệu thực sự tồn tại**.

## 11. Chẩn đoán lỗi liên quan đến địa chỉ và relocation

Khi chương trình chạy bình thường trong một cấu hình nhưng lỗi khi chuyển máy, đổi cách liên kết hoặc bật ASLR, hãy kiểm tra những lớp sau:

| Triệu chứng | Khả năng cần khảo sát | Cách suy luận |
| --- | --- | --- |
| Linker báo thiếu symbol | Symbol và phụ thuộc liên kết chưa được giải quyết | Xác định symbol được khai báo/cung cấp ở đâu, phiên bản thư viện và quy tắc liên kết |
| Linker báo relocation không phù hợp | Kiểu relocation không dùng được cho đầu ra, vị trí hoặc độ rộng trường | Kiểm tra chế độ tạo mã, loại object, yêu cầu PIC/PIE và kiến trúc |
| Chạy được tại địa chỉ cố định nhưng lỗi khi nạp base khác | Có tham chiếu tuyệt đối chưa được xử lý hoặc bản ghi relocation thiếu/sai | Xem các vị trí phụ thuộc địa chỉ và thời điểm relocation được áp dụng |
| Dynamic loader không nạp được thư viện | Không tìm thấy phụ thuộc, symbol/ABI không khớp hoặc định dạng không tương thích | Xác định chính xác lỗi nạp, kiến trúc, đường dẫn thư viện và phiên bản |
| Crash chỉ xảy ra khi ASLR bật | Có thể có giả định địa chỉ cố định, lỗi bộ nhớ hoặc lỗi khác bộc lộ do bố trí khác | Tìm địa chỉ thực tế và nguyên nhân lỗi; không mặc định bản thân ASLR bị lỗi |
| Loader cần sửa trang mã | Có text relocation hoặc cơ chế nạp đặc biệt | Kiểm tra kiểu mã và relocation, chính sách bảo vệ và khả năng chia sẻ trang |
| Thư viện chạy đúng riêng lẻ nhưng lỗi khi kết hợp | Va chạm symbol, sai ABI, giả định thứ tự nạp hoặc trạng thái | Quan sát symbol được giải quyết tới bản nào và kiểu/phiên bản giao diện |

Một quy trình phân tích thực tế:

1. **Xác định tạo tác:** executable hay shared library, kiến trúc đích, định dạng, chế độ PIC/PIE và phiên bản build.
2. **Tách địa chỉ trong tệp với địa chỉ khi chạy:** ghi nhận file offset, offset tương đối và load base của đúng image đang được xem.
3. **Xác định kiểu tham chiếu lỗi:** tuyệt đối, tương đối, qua bảng, tới symbol trong image hay tới symbol bên ngoài.
4. **Xem relocation và symbol liên quan:** kiểm tra vị trí cần sửa, loại relocation, symbol/addend và thành phần chịu trách nhiệm giải quyết.
5. **Kiểm tra loader và quyền bộ nhớ:** xem image có được nạp đúng, phụ thuộc có sẵn, relocation có được áp dụng và vùng nhớ có quyền phù hợp không.
6. **Tái hiện với cấu hình tương đương:** phân biệt nguyên nhân từ tạo tác, linker/loader, cách bố trí địa chỉ và lỗi logic chương trình.

Với ELF, công cụ phân tích tệp có thể hiển thị **relocation**, **symbol** và **segment**; với PE/COFF hoặc Mach-O, công cụ và cách trình bày khác. **Không cần đoán lỗi từ một địa chỉ hex đứng riêng**: ý nghĩa của nó phụ thuộc định dạng, vùng, thời điểm và tiến trình.

## 12. Những nhầm lẫn thường gặp

**“PIC nghĩa là chương trình không có địa chỉ tuyệt đối.”** Không đúng. Chương trình vẫn cần địa chỉ thực tế để truy cập tài nguyên; PIC tập trung vào cách mã tham chiếu những địa chỉ đó khi vị trí nạp thay đổi.

**“Có PIC thì không cần relocation.”** Không đúng. PIC có thể dùng relocation cho dữ liệu hoặc bảng địa chỉ và vẫn cần giải quyết symbol bên ngoài.

**“Relocation chỉ có ở runtime.”** Không đúng. Linker thường giải quyết nhiều relocation trước khi chương trình chạy; loader hoặc dynamic linker chỉ xử lý những tham chiếu còn cần giải quyết về sau.

**“ASLR tự biến mọi chương trình thành mã độc lập vị trí.”** Không đúng. ASLR là cơ chế bố trí, còn sự tương thích của tạo tác tùy loại mã và khả năng relocation.

**“File offset bằng địa chỉ ảo trừ load base.”** Không luôn đúng. Quy tắc ánh xạ từ tệp lên bộ nhớ phụ thuộc header, segment, căn chỉnh, vùng không có dữ liệu trong tệp và định dạng của image.

**“Một địa chỉ ảo có cùng ý nghĩa ở mọi tiến trình.”** Không đúng. Cần gắn địa chỉ với tiến trình và thời điểm quan sát, đặc biệt khi dùng bộ nhớ ảo.

**“PIC, PIE, GOT và PLT là tính năng của một ngôn ngữ.”** Không đúng. Chúng chủ yếu liên quan đến cách tạo mã, liên kết, định dạng tạo tác, kiến trúc CPU và loader. Những thành phần của nhiều ngôn ngữ hoặc công cụ có thể tham gia tạo ra cùng một loại tạo tác.

## 13. Tự kiểm tra

**Câu 1.** Cùng một image được nạp tại `0x50000000` và `0x60000000`. Một dữ liệu có offset tương đối `0x280` sẽ nằm ở địa chỉ ảo nào trong từng trường hợp?

**Trả lời:** Theo mô hình `base + offset`, lần lượt là `0x50000280` và `0x60000280`. Offset không đổi, địa chỉ ảo thay đổi.

**Câu 2.** Hai vị trí nằm trong cùng image và đều dịch chuyển `+0x100000` khi nạp. Độ lệch từ vị trí này sang vị trí kia có thay đổi không?

**Trả lời:** Không, nếu cả hai dịch chuyển cùng một lượng và phép tính dùng cùng hệ quy chiếu. Đây là nguyên tắc làm cho tham chiếu tương đối hữu ích trong PIC.

**Câu 3.** Một thư viện chứa PIC nhưng có relocation cập nhật các ô GOT khi nạp. Có mâu thuẫn không?

**Trả lời:** Không. Các chỉ dẫn mã vẫn có thể không cần sửa theo base; những ô bảng địa chỉ trong dữ liệu được điền theo địa chỉ thực tế.

**Câu 4.** Tại sao PIE hỗ trợ ASLR cho executable?

**Trả lời:** PIE là cách tạo executable có thể nạp tại các base khác nhau; ASLR có thể tận dụng khả năng đó để thay đổi vị trí của image, tùy nền tảng và chính sách.

**Câu 5.** Một chương trình bare metal được liên kết cho địa chỉ firmware cố định có nhất thiết cần PIC và relocation lúc khởi động không?

**Trả lời:** Không. Nếu vị trí và bản đồ bộ nhớ đã được xác định ổn định, tham chiếu có thể được giải quyết trước. PIC hoặc relocation khi nạp trở nên hữu ích khi chương trình thực sự cần chạy ở nhiều vị trí hoặc có tham chiếu chưa biết trước.

**Ghi nhớ:** **Địa chỉ** định danh vị trí trong một không gian cụ thể; **PIC** giúp mã hoạt động khi vị trí nạp thay đổi; **relocation** mô tả cách giải quyết những tham chiếu phụ thuộc địa chỉ; **linker và loader** áp dụng các phép giải quyết đó vào những thời điểm thích hợp. Hiểu bốn yếu tố này giúp phân tích đúng tạo tác chương trình, thư viện dùng chung và môi trường thực thi trên nhiều nền tảng.
