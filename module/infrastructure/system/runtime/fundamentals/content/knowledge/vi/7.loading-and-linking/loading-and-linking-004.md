# Tái định vị và xác định địa chỉ có thể sử dụng khi chạy

## 1. Vì sao địa chỉ phải được xác định lại?

Mã chương trình thường được tạo ra trước khi biết chính xác nó sẽ nằm ở đâu trong bộ nhớ khi chạy. Khi biên dịch hoặc đóng gói, công cụ có thể biết vị trí tương đối của một hàm hay một vùng dữ liệu trong tạo tác, nhưng chưa biết địa chỉ thực tế mà hệ thống sẽ cấp cho chương trình. Đến lúc nạp, hệ điều hành, firmware hoặc bộ nạp có thể đặt các phần của chương trình ở một vị trí khác với vị trí dự kiến ban đầu.

Để mã vẫn tham chiếu đúng đến hàm, dữ liệu và thành phần phụ thuộc, hệ thống cần **tái định vị (relocation)** và **xác định địa chỉ (address resolution)**. Đây là phần quan trọng của quá trình nạp mã và liên kết, áp dụng cho chương trình/phần mềm nói chung, không phụ thuộc vào một ngôn ngữ lập trình cụ thể.

Bài thuộc chương **Nạp mã và liên kết** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là những cơ chế giúp phần mềm thực thi nói chung. Tùy kiến trúc, công việc nạp và tái định vị có thể do linker, loader, dynamic linker, firmware, bộ khởi động hoặc thành phần runtime phối hợp thực hiện.

Sau bài này, người học có thể:

- Phân biệt địa chỉ trong tệp, địa chỉ tương đối trong tạo tác, địa chỉ ảo và địa chỉ vật lý.
- Giải thích vì sao một tạo tác có thể cần tái định vị khi được đặt vào bộ nhớ.
- Đọc ý nghĩa khái quát của relocation entry và phép tính địa chỉ đích.
- Phân biệt tái định vị với phân giải ký hiệu (symbol resolution) và liên kết tĩnh/động.
- Giải thích vai trò của load bias, mã độc lập vị trí và ASLR.
- Nhận diện các vấn đề địa chỉ trong chương trình native, thư viện dùng chung và firmware nhúng.

## 2. Những loại địa chỉ không được nhầm lẫn

Một con số được gọi là “địa chỉ” có thể chỉ những không gian khác nhau. Trước khi tính relocation, cần xác định địa chỉ đó đang thuộc phạm vi nào.

| Loại địa chỉ/vị trí | Ý nghĩa | Ví dụ khái niệm |
| --- | --- | --- |
| **File offset** | Vị trí byte tính từ đầu tệp tạo tác. | Nội dung mã bắt đầu tại byte thứ N của tệp. |
| **Section offset** | Vị trí tương đối bên trong một section hoặc vùng logic của tạo tác. | Một hàm bắt đầu cách đầu vùng mã 0x120 byte. |
| **Địa chỉ trong mô hình liên kết** | Địa chỉ hoặc vị trí mà linker dùng theo cách bố trí dự kiến của ảnh chương trình. | Một biểu tượng được đặt tại địa chỉ liên kết 0x401200. |
| **Địa chỉ ảo khi chạy (virtual address)** | Địa chỉ mà mã trong tiến trình hoặc môi trường thực thi dùng để truy cập. | Một vùng mã được ánh xạ tại 0x7A... trong không gian địa chỉ tiến trình. |
| **Địa chỉ vật lý (physical address)** | Vị trí trong bộ nhớ vật lý hoặc miền địa chỉ phần cứng sau khi dịch địa chỉ, nếu kiến trúc có cơ chế dịch. | Trang RAM vật lý mà một địa chỉ ảo đang ánh xạ tới. |
| **Địa chỉ thiết bị/MMIO** | Địa chỉ trong miền ánh xạ thiết bị, dùng để giao tiếp với ngoại vi. | Vùng thanh ghi điều khiển của bộ điều khiển thiết bị. |

Các giá trị trên không thể thay thế cho nhau. Một file offset không phải địa chỉ RAM; một địa chỉ ảo không nhất thiết bằng địa chỉ vật lý; địa chỉ của một hàm trong tệp đối tượng có thể chỉ là vị trí tương đối cần được linker hoặc loader xử lý thêm.

### Ví dụ về ánh xạ

Giả sử một phần mã nằm tại offset 0x400 trong tệp. Khi nạp, loader ánh xạ segment tương ứng vào không gian địa chỉ bắt đầu ở 0x50000000. Nếu nội dung segment bắt đầu ở file offset 0x200 và được ánh xạ tại địa chỉ ảo 0x50000000, thì byte ở file offset 0x400 tương ứng với địa chỉ ảo:

[
0x50000000 + (0x400 - 0x200) = 0x50000200
]

Đây chỉ là ví dụ đơn giản để minh họa phép chuyển từ file offset sang địa chỉ ảo. Tệp thực tế có thể có nhiều segment, phần dữ liệu không chiếm byte trong tệp nhưng cần cấp phát khi chạy, căn chỉnh trang và quy tắc ánh xạ phức tạp hơn.

## 3. Tái định vị là gì?

**Tái định vị** là quá trình điều chỉnh những tham chiếu địa chỉ trong mã hoặc dữ liệu để chúng tiếp tục trỏ đến đúng mục tiêu sau khi các thành phần được đặt ở vị trí thực tế. Tùy mô hình, việc này có thể diễn ra:

- Trong lúc liên kết tạo tệp thực thi cuối cùng.
- Khi loader nạp chương trình vào bộ nhớ.
- Khi dynamic linker nạp thư viện phụ thuộc.
- Khi runtime tạo hoặc nạp một mô-đun bổ sung trong lúc chương trình đang chạy.
- Khi bootloader sao chép firmware từ vùng lưu trữ sang RAM hoặc đặt ảnh chương trình tại địa chỉ khác.

Ví dụ, một đoạn mã cần gọi hàm nằm trong thư viện. Khi tạo tệp đối tượng, địa chỉ hàm có thể chưa được biết. Công cụ ghi lại thông tin về vị trí cần sửa và biểu tượng cần tham chiếu. Khi linker hoặc loader biết vị trí thực tế của hàm, nó tính giá trị thích hợp và cập nhật nội dung tại vị trí đó.

**Relocation không đơn giản là cộng một số vào mọi địa chỉ.** Cách tính phụ thuộc loại tham chiếu, kiến trúc CPU, định dạng tạo tác, cách liên kết và địa chỉ đích. Có tham chiếu tuyệt đối, tham chiếu tương đối với vị trí hiện tại, tham chiếu qua bảng gián tiếp và nhiều dạng đặc thù khác.

## 4. Vì sao tạo tác chưa luôn biết địa chỉ cuối cùng?

Khi mã được tạo ra, nhiều quyết định về vị trí vẫn chưa hoàn tất:

1. **Các mô-đun chưa được ghép:** một tệp đối tượng có thể tham chiếu đến hàm hoặc dữ liệu nằm trong tệp đối tượng khác.
2. **Thư viện chưa được chọn hoặc nạp:** địa chỉ hàm phụ thuộc phiên bản và vị trí của thư viện thực tế.
3. **Vị trí nạp chưa biết:** hệ điều hành có thể cấp một vùng địa chỉ khác nhau giữa các lần chạy.
4. **Bố trí bộ nhớ phụ thuộc môi trường:** chương trình có thể chạy trong tiến trình, container, máy ảo, firmware hoặc một vùng RAM cụ thể.
5. **Bảo vệ và căn chỉnh:** vùng nhớ phải đáp ứng ranh giới trang, quyền đọc/ghi/thực thi và giới hạn của kiến trúc.

Vì thế, tạo tác có thể chứa **địa chỉ tạm, vị trí tương đối, biểu tượng chưa phân giải và relocation record**. Những thông tin này giúp linker/loader hoàn tất các tham chiếu ở giai đoạn phù hợp.

## 5. Relocation entry chứa thông tin gì?

Một relocation entry là bản ghi mô tả một vị trí cần xử lý và cách xác định giá trị tại đó. Tên trường và định dạng thực tế khác nhau giữa các định dạng tệp và kiến trúc, nhưng về mặt khái niệm thường cần:

| Thành phần | Ý nghĩa |
| --- | --- |
| **Vị trí cần sửa (relocation place)** | Offset hoặc địa chỉ của trường trong mã/dữ liệu cần được cập nhật. |
| **Loại relocation** | Quy tắc tính giá trị, độ rộng trường, cách mã hóa và cách diễn giải kết quả. |
| **Biểu tượng đích (symbol)** | Hàm, biến, vùng dữ liệu hoặc đối tượng mà tham chiếu cần trỏ tới, nếu có. |
| **Addend** | Giá trị cộng thêm hoặc điều chỉnh được lưu trong bản ghi hay ngay tại vị trí cần sửa. |
| **Ngữ cảnh liên kết/nạp** | Thông tin cần để tính địa chỉ cuối, như địa chỉ biểu tượng, vị trí nạp hoặc cơ sở ảnh. |

Một bản ghi có thể mô tả tham chiếu đến biểu tượng bên ngoài, hoặc chỉ cần điều chỉnh một địa chỉ nội bộ khi toàn bộ ảnh được chuyển đến nơi khác. Một số định dạng lưu addend riêng; một số mã hóa addend trong nội dung tại vị trí relocation. Không nên giả định tất cả relocation record có cấu trúc giống nhau.

### Công thức khái quát

Đặt:

- (S): địa chỉ thực tế của biểu tượng đích sau khi được xác định.
- (A): addend, tức phần điều chỉnh thêm.
- (P): địa chỉ của vị trí cần sửa theo quy ước của relocation.
- (B): độ dịch của ảnh chương trình so với địa chỉ cơ sở dự kiến.

Một tham chiếu tuyệt đối đơn giản có thể cần giá trị:

[
V = S + A
]

Một tham chiếu tương đối theo vị trí có thể cần giá trị dạng:

[
V = S + A - P
]

Với relocation dựa trên cơ sở ảnh, một địa chỉ nội bộ có thể được điều chỉnh theo:

[
V_{runtime} = V_{preferred} + B
]

Đây là các công thức **mô hình hóa ý tưởng**, không phải bảng công thức dùng trực tiếp cho mọi kiến trúc. Một loại relocation cụ thể có thể định nghĩa P theo địa chỉ trường, địa chỉ lệnh kế tiếp hoặc quy ước riêng; kết quả có thể cần chia theo đơn vị, dịch bit, kiểm tra tràn hoặc ghi vào nhiều trường lệnh. Khi triển khai thật, phải theo tài liệu ABI, định dạng và CPU tương ứng.

## 6. Ví dụ tính relocation đơn giản

Giả sử một ảnh chương trình được thiết kế với địa chỉ cơ sở dự kiến 0x10000000. Một dữ liệu nội bộ có địa chỉ dự kiến 0x10001200. Nhưng khi chạy, loader đặt ảnh tại cơ sở 0x30000000.

Độ dịch của ảnh:

[
B = 0x30000000 - 0x10000000 = 0x20000000
]

Địa chỉ mới của dữ liệu:

[
V_{runtime} = 0x10001200 + 0x20000000 = 0x30001200
]

Nếu một trường địa chỉ tuyệt đối trong ảnh phải trỏ đến dữ liệu đó, loader hoặc cơ chế relocation cần cập nhật trường theo quy tắc thích hợp.

Ví dụ khác: lệnh tại địa chỉ 0x30000100 cần tham chiếu một mục tiêu tại 0x30000240. Nếu loại tham chiếu là PC-relative và quy ước minh họa dùng địa chỉ trường làm P, độ lệch là:

[
V = 0x30000240 - 0x30000100 = 0x140
]

CPU hoặc định dạng lệnh có thể mã hóa độ lệch này theo số byte, số word, trường có dấu hoặc một dạng khác. Ví dụ chỉ cho thấy lợi ích của tham chiếu tương đối: nếu cả lệnh và mục tiêu cùng dịch một lượng như nhau, độ lệch vẫn giữ nguyên.

## 7. Phân giải biểu tượng khác với tái định vị

Hai công việc thường diễn ra gần nhau nhưng trả lời hai câu hỏi khác nhau:

- **Phân giải biểu tượng (symbol resolution):** tên hoặc định danh mà mã tham chiếu sẽ được ánh xạ tới định nghĩa cụ thể nào?
- **Tái định vị (relocation):** tại vị trí cần tham chiếu, phải ghi giá trị địa chỉ hoặc độ lệch nào để truy cập đúng mục tiêu?

Ví dụ, một mô-đun tham chiếu biểu tượng “ghi_log”. Linker tìm thấy định nghĩa của biểu tượng này trong một thư viện. Đó là phân giải biểu tượng. Sau khi biết địa chỉ hoặc cơ chế truy cập hàm, linker/loader cập nhật tham chiếu trong mã hoặc bảng gián tiếp. Đó là relocation.

~~~mermaid
flowchart TD
    A["Mô-đun có tham chiếu chưa hoàn chỉnh"]
    B["Phân giải biểu tượng<br/>Tìm định nghĩa phù hợp"]
    C["Xác định địa chỉ / vị trí truy cập"]
    D["Áp dụng relocation<br/>Tính và ghi giá trị tham chiếu"]
    E["Mã / dữ liệu đã có thể dùng khi chạy"]
    A --> B --> C --> D --> E
~~~

Trong một số thiết kế, relocation có thể được thực hiện mà không cần tra cứu biểu tượng, chẳng hạn chỉ cộng load bias cho các tham chiếu nội bộ. Ngược lại, việc tìm được định nghĩa biểu tượng chưa có nghĩa mọi tham chiếu đã được ghi giá trị cuối cùng.

## 8. Liên kết tĩnh và liên kết động ảnh hưởng thế nào?

### 8.1. Liên kết tĩnh

Với **liên kết tĩnh (static linking)**, các thành phần cần thiết được ghép vào ảnh chương trình cuối trong giai đoạn build/link. Linker có thể giải quyết nhiều biểu tượng và relocation ngay lúc tạo ảnh. Khi chạy, loader vẫn phải nạp ảnh vào bộ nhớ, thiết lập ánh xạ và có thể xử lý các điều chỉnh còn lại tùy định dạng và mô hình nạp.

Điều này không có nghĩa địa chỉ vật lý hoặc địa chỉ ảo luôn cố định. Một ảnh được liên kết tĩnh vẫn có thể được nạp tại một địa chỉ khác nếu được thiết kế hỗ trợ relocation hoặc dùng tham chiếu tương đối phù hợp.

### 8.2. Liên kết động

Với **liên kết động (dynamic linking)**, một số thư viện hoặc biểu tượng được xác định khi chương trình nạp hoặc trong lúc chạy. Dynamic linker/loader tìm thư viện tương thích, ánh xạ nó vào không gian địa chỉ và xử lý các tham chiếu cần thiết.

Quá trình tổng quát:

1. Loader đọc thông tin phụ thuộc của ảnh chương trình.
2. Tìm thư viện theo quy tắc tìm kiếm và chính sách môi trường.
3. Nạp/ánh xạ thư viện và các phụ thuộc của nó.
4. Xác định biểu tượng cần dùng theo quy tắc ưu tiên/phạm vi nhìn thấy.
5. Áp dụng relocation hoặc thiết lập cơ chế gián tiếp để mã truy cập được mục tiêu.
6. Hoàn tất khởi tạo cần thiết và chuyển điều khiển cho chương trình.

Một số hệ thống có **lazy binding**: chỉ phân giải một số tham chiếu hàm khi lần đầu gọi đến; hệ thống khác phân giải sớm khi nạp. Chính sách này ảnh hưởng thời điểm phát sinh lỗi thiếu biểu tượng và thời gian khởi động.

| Tiêu chí | Liên kết tĩnh | Liên kết động |
| --- | --- | --- |
| Thời điểm ghép thành phần | Chủ yếu trong build/link. | Một phần khi nạp hoặc trong lúc chạy. |
| Thư viện dùng chung | Nội dung cần thiết thường được đưa vào ảnh cuối theo cấu hình. | Thư viện có thể được ánh xạ và chia sẻ giữa nhiều tiến trình. |
| Phụ thuộc môi trường lúc chạy | Có thể giảm một số phụ thuộc thư viện bên ngoài, nhưng vẫn phụ thuộc OS/ABI/tài nguyên. | Cần tìm được thư viện tương thích và phân giải được biểu tượng. |
| Vị trí địa chỉ | Có thể vẫn cần relocation khi nạp nếu ảnh hỗ trợ. | Thư viện thường cần được đặt tại vị trí thực tế và xử lý các tham chiếu phù hợp. |
| Lỗi thường gặp | Thành phần bị thiếu khi build, relocation không phù hợp hoặc định dạng không tương thích. | Không tìm thấy thư viện/biểu tượng, phiên bản không tương thích hoặc relocation thất bại. |

Không nên hiểu “tĩnh” là không có bất kỳ công việc nào ở lúc chạy, hoặc “động” là tất cả địa chỉ đều được tra cứu lại mỗi lần gọi. Cách làm thực tế tùy định dạng và hệ thống.

## 9. Mã độc lập vị trí, load bias và ASLR

Nếu chương trình luôn được nạp tại một địa chỉ cố định, các tham chiếu tuyệt đối có thể được tính trước theo địa chỉ ấy. Nhưng hệ điều hành hiện đại thường muốn có khả năng đặt ảnh chương trình ở những vị trí khác nhau, chẳng hạn để sử dụng không gian địa chỉ linh hoạt hoặc hỗ trợ bảo vệ.

### 9.1. Load bias

**Load bias** là độ dịch giữa địa chỉ mà ảnh được liên kết hoặc giả định ban đầu với vị trí ánh xạ thực tế của nó trong tiến trình. Khi ảnh được nạp lệch so với vị trí dự kiến, các relocation cần thiết có thể dùng độ dịch này để điều chỉnh tham chiếu nội bộ.

Load bias không phải lúc nào cũng là một phép cộng đơn giản cho toàn bộ địa chỉ. Segment có thể có cách ánh xạ, căn chỉnh và quan hệ địa chỉ riêng; định nghĩa chính xác do định dạng và loader quy định.

### 9.2. Position-independent code

**Mã độc lập vị trí (position-independent code, PIC)** được tổ chức để có thể chạy ở nhiều vị trí mà không phải sửa mọi tham chiếu mã theo địa chỉ tuyệt đối. Nó thường sử dụng tham chiếu tương đối, cơ sở tính toán hoặc bảng gián tiếp để truy cập dữ liệu/hàm.

PIC hữu ích cho thư viện dùng chung vì cùng một nội dung mã có thể được ánh xạ ở những địa chỉ khác nhau trong nhiều tiến trình. Tuy vậy, PIC không loại bỏ mọi relocation: tham chiếu tới dữ liệu toàn cục, thư viện phụ thuộc, cấu trúc runtime hoặc bảng gián tiếp vẫn có thể cần được thiết lập khi nạp.

### 9.3. ASLR

**Address Space Layout Randomization (ASLR)** là kỹ thuật thay đổi vị trí ánh xạ của các vùng trong không gian địa chỉ giữa các lần chạy hoặc theo chính sách hệ thống, nhằm làm khó việc dự đoán địa chỉ. ASLR có thể áp dụng cho ảnh chương trình, thư viện, stack, heap hoặc các vùng khác tùy nền tảng.

Để một ảnh có thể được đặt ở nhiều địa chỉ, nó cần hỗ trợ cách tham chiếu/relocation phù hợp. Ví dụ, ảnh thực thi dạng PIE hoặc mã PIC có thể hỗ trợ nạp ở vị trí thay đổi. Một ảnh chứa tham chiếu tuyệt đối cố định mà không có thông tin relocation thích hợp có thể không thể chuyển đến vị trí tùy ý.

ASLR là một lớp giảm rủi ro, không phải cơ chế mã hóa hay bảo đảm không thể khai thác. Nó cũng không thay thế kiểm tra quyền bộ nhớ, kiểm soát luồng điều khiển hoặc quản lý thư viện an toàn.

## 10. Bảng gián tiếp và phân giải khi sử dụng

Không phải mọi lời gọi hàm hoặc truy cập dữ liệu đều phải sửa trực tiếp lệnh máy tại mỗi lần sử dụng. Một số hệ thống dùng **bảng gián tiếp** để lưu địa chỉ mục tiêu. Mã gọi truy cập một ô trong bảng; loader hoặc dynamic linker cập nhật ô đó khi biết địa chỉ phù hợp.

~~~mermaid
flowchart LR
    A["Mã ứng dụng<br/>gọi qua tham chiếu gián tiếp"]
    B["Bảng địa chỉ<br/>GOT hoặc cấu trúc tương đương"]
    C["Hàm trong thư viện đã nạp"]
    A -->|"Đọc địa chỉ từ bảng"| B
    B -->|"Chuyển đến mục tiêu"| C
    L["Loader / dynamic linker"] -->|"Thiết lập hoặc cập nhật"| B
~~~

Trong một số họ hệ thống, **GOT (Global Offset Table)** lưu địa chỉ cần truy cập cho dữ liệu/hàm; **PLT (Procedure Linkage Table)** hỗ trợ chuyển tiếp lời gọi hàm qua cơ chế liên kết động. Đây là tên gọi của một số thiết kế cụ thể, không phải thành phần bắt buộc của mọi runtime hay định dạng.

Khi dùng lazy binding, một mục trong bảng có thể ban đầu trỏ tới đường đi phân giải. Lần gọi đầu tiên kích hoạt dynamic linker tìm địa chỉ hàm và cập nhật mục phù hợp; những lần sau có thể đi thẳng tới mục tiêu. Cách thức cụ thể phụ thuộc ABI, loader và chính sách bảo mật.

## 11. Tái định vị trong chương trình nhúng và firmware

Trong thiết bị nhúng, địa chỉ đích có thể được xác định bởi bản đồ bộ nhớ của chip và thiết kế phần cứng. Firmware thường được liên kết cho một vùng flash hoặc vùng nhớ xác định. Tuy nhiên, một số bootloader có thể sao chép ảnh vào RAM, khởi chạy nhiều ảnh hoặc đặt firmware tại một vị trí khác với địa chỉ liên kết ban đầu.

Ví dụ, firmware được lưu trong flash nhưng cần chạy từ RAM để đạt hiệu năng hoặc vì yêu cầu phần cứng:

1. Bootloader xác định ảnh firmware và kiểm tra điều kiện nạp.
2. Nội dung một số vùng được sao chép từ flash vào RAM.
3. Nếu địa chỉ chạy khác địa chỉ liên kết, bootloader hoặc startup code áp dụng bảng relocation theo định dạng ảnh.
4. Thiết lập stack, vùng dữ liệu khởi tạo, vùng không khởi tạo và vector ngắt theo yêu cầu.
5. Chuyển điều khiển đến điểm khởi động của firmware.

Không phải firmware nào cũng cần relocation. Nếu ảnh luôn chạy tại đúng địa chỉ đã liên kết và không có tham chiếu phụ thuộc vị trí khác, có thể không cần bước này. Nếu CPU không có MMU, điều đó không ngăn firmware sử dụng relocation; nó chỉ có nghĩa địa chỉ chạy được ánh xạ theo bản đồ bộ nhớ vật lý/thiết bị thay vì không gian địa chỉ ảo của tiến trình.

### Địa chỉ ngoại vi không giống địa chỉ của mô-đun phần mềm

Một thanh ghi thiết bị có thể được ánh xạ tại một địa chỉ phần cứng cố định. Địa chỉ này thường được quy định bởi kiến trúc chip hoặc cấu hình bo mạch. Việc tái định vị mã chương trình không tự làm thay đổi địa chỉ vật lý của thanh ghi. Firmware phải dùng đúng bản đồ thiết bị; nếu nền tảng có cơ chế ánh xạ khác, nó cần thiết lập theo tài liệu phần cứng.

## 12. Khi relocation diễn ra và quyền bộ nhớ liên quan

Tái định vị có thể cần ghi vào các trường trong vùng mã hoặc dữ liệu. Điều này tạo ra một yêu cầu phối hợp với bảo vệ bộ nhớ:

- Trong giai đoạn nạp, loader có thể cần cập nhật một số trường relocation.
- Sau khi cập nhật xong, vùng mã có thể được đặt về quyền chỉ đọc/thực thi phù hợp.
- Vùng dữ liệu có thể được đặt đọc/ghi; dữ liệu chỉ đọc có thể được bảo vệ chỉ đọc.
- Mã sinh động cần một quy trình riêng để chuyển vùng từ giai đoạn ghi sang giai đoạn thực thi nếu chính sách W^X được áp dụng.

Không nên giả định loader luôn được phép ghi lên mọi trang mã, hoặc mọi nền tảng đều dùng cùng một trình tự quyền. Cách thực hiện phải phù hợp với định dạng, OS, CPU và chính sách bảo mật. Những hệ thống có cơ chế relocation đặc biệt có thể tránh phải sửa trực tiếp trang mã, chẳng hạn dùng tham chiếu tương đối hoặc bảng gián tiếp.

## 13. Lỗi thường gặp khi nạp và xác định địa chỉ

| Hiện tượng | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Không tìm thấy hàm hoặc dữ liệu được tham chiếu | Biểu tượng chưa được định nghĩa, thư viện thiếu, sai phiên bản hoặc sai phạm vi phân giải. | Danh sách phụ thuộc, bảng biểu tượng, thứ tự tìm kiếm và phiên bản thư viện. |
| Địa chỉ sau nạp không trỏ đúng mục tiêu | Load bias, addend, relocation type hoặc địa chỉ cơ sở bị tính sai. | Relocation record, địa chỉ nạp thực tế, quy ước ABI và bản đồ segment. |
| Ảnh chạy ở một vị trí nhưng lỗi ở vị trí khác | Mã còn tham chiếu tuyệt đối chưa được xử lý hoặc không hỗ trợ vị trí tùy ý. | PIC/PIE, relocation còn lại và cấu hình ASLR. |
| Thư viện nạp được nhưng gọi hàm thất bại | Biểu tượng được phân giải sai, ABI không tương thích hoặc lazy binding phát hiện lỗi khi gọi lần đầu. | Phiên bản, loại biểu tượng, quy tắc phân giải và thời điểm binding. |
| Lỗi truy cập bộ nhớ sau relocation | Trường địa chỉ sai, vùng đích chưa ánh xạ hoặc quyền vùng không phù hợp. | Địa chỉ truy cập, quyền trang, loại relocation và thứ tự thiết lập bảo vệ. |
| Firmware chạy sai sau khi sao chép sang RAM | Ảnh được liên kết cho địa chỉ khác, bảng relocation thiếu/sai hoặc startup chưa thiết lập vùng nhớ. | Bản đồ flash/RAM, địa chỉ liên kết/địa chỉ chạy, bảng relocation và mã khởi động. |
| Chỉ lỗi trên một kiến trúc CPU | Khác biệt độ rộng địa chỉ, endianness, cách mã hóa lệnh, alignment hoặc loại relocation hỗ trợ. | Kiến trúc đích, ABI, toolchain và định dạng tạo tác. |

Một địa chỉ sai có thể làm chương trình truy cập nhầm dữ liệu, gọi nhầm hàm hoặc vi phạm bảo vệ bộ nhớ. Khi chẩn đoán, cần ghi nhận **địa chỉ liên kết, địa chỉ nạp, địa chỉ tham chiếu, loại relocation và biểu tượng đích** thay vì chỉ xem thông báo lỗi cuối.

## 14. Quy trình tư duy khi phân tích một tham chiếu địa chỉ

Khi gặp một địa chỉ cần được xác định lúc chạy, hãy lần lượt trả lời:

1. **Tham chiếu nằm ở đâu?** Trong mã, dữ liệu, bảng gián tiếp, relocation table hay metadata của loader?
2. **Mục tiêu là gì?** Một biểu tượng nội bộ, hàm/thành phần trong thư viện, dữ liệu, vùng thiết bị hay địa chỉ tuyệt đối?
3. **Địa chỉ đang ở hệ quy chiếu nào?** File offset, section offset, địa chỉ liên kết, địa chỉ ảo hay địa chỉ vật lý?
4. **Ai có thông tin để giải quyết?** Static linker, loader, dynamic linker, runtime, bootloader hay firmware?
5. **Khi nào giải quyết?** Lúc build, lúc nạp, lúc nạp thư viện hay lần đầu sử dụng?
6. **Cần sửa gì?** Trường tuyệt đối, độ lệch tương đối, mục trong bảng gián tiếp hay toàn bộ load bias?
7. **Vùng nhớ có quyền phù hợp không?** Loader có được phép ghi relocation? CPU có được phép đọc hoặc thực thi sau khi hoàn tất?

Trình tự này giúp phân biệt lỗi thiếu biểu tượng với lỗi tính địa chỉ, lỗi nạp với lỗi truy cập bộ nhớ, và lỗi của tạo tác với lỗi của môi trường chạy.

## 15. Tình huống tự kiểm tra

**Tình huống A — Ảnh được nạp lệch cơ sở.** Chương trình được liên kết cho 0x10000000 nhưng loader đặt tại 0x30000000. Một tham chiếu tuyệt đối nội bộ cần được điều chỉnh theo thông tin relocation. Độ dịch khái niệm là 0x20000000. Có phải mọi tham chiếu đều chỉ cần cộng số này? **Không.** Chỉ những loại relocation có quy tắc tương ứng mới dùng phép điều chỉnh đó; tham chiếu tương đối có thể không đổi.

**Tình huống B — Gọi hàm từ thư viện.** Mã có tham chiếu đến một biểu tượng nhưng chưa biết thư viện nào sẽ cung cấp. Bước tìm định nghĩa là gì? **Phân giải biểu tượng.** Khi đã biết vị trí hoặc cơ chế truy cập, việc ghi địa chỉ/độ lệch thích hợp là relocation.

**Tình huống C — Thư viện dùng chung ở hai tiến trình.** Cùng một thư viện được ánh xạ tại hai địa chỉ ảo khác nhau. Mã có thể dùng tham chiếu tương đối để hoạt động ở cả hai vị trí không? **Có, nếu mã và cơ chế liên kết được thiết kế độc lập vị trí.** Những tham chiếu khác vẫn có thể cần relocation hoặc bảng gián tiếp.

**Tình huống D — ASLR bật.** Tạo tác chứa địa chỉ tuyệt đối cố định nhưng không có relocation phù hợp. Có thể tùy ý chuyển ảnh đến vị trí khác không? **Không thể mặc nhiên.** Ảnh phải hỗ trợ relocation hoặc cách tham chiếu vị trí độc lập; nếu không, địa chỉ sẽ sai.

**Tình huống E — Firmware copy từ flash sang RAM.** Địa chỉ chạy khác địa chỉ liên kết. Thành phần nào có thể thực hiện relocation? **Bootloader hoặc startup/runtime của firmware**, tùy thiết kế ảnh và nền tảng. Không bắt buộc phải có OS đa nhiệm.

**Tình huống F — Mục tiêu đã tìm thấy nhưng vẫn crash.** Biểu tượng đã được phân giải thành công. Điều đó có đảm bảo lệnh gọi sẽ chạy đúng? **Không.** Địa chỉ, độ lệch, quyền vùng nhớ, ABI, trạng thái khởi tạo và tính tương thích vẫn phải đúng.

## 16. Ghi nhớ

**Phân giải biểu tượng** xác định tham chiếu đang nói đến thành phần nào. **Tái định vị** tính và cập nhật giá trị địa chỉ hoặc độ lệch để tham chiếu hoạt động tại vị trí thực tế. Công việc này có thể được thực hiện khi liên kết, khi nạp, khi nạp thư viện hoặc trong lúc runtime hoạt động.

Để hiểu một địa chỉ, trước hết phải biết nó thuộc không gian nào: vị trí trong tệp, vị trí tương đối, địa chỉ liên kết, địa chỉ ảo hay địa chỉ vật lý. Sau đó xác định load bias, loại relocation, biểu tượng đích, thời điểm giải quyết và quyền bộ nhớ. Cách tiếp cận này áp dụng cho chương trình trên máy cục bộ, máy chủ, môi trường nhúng và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
