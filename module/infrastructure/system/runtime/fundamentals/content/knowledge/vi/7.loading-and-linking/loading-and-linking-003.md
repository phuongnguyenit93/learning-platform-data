# Ánh xạ tệp thực thi và thư viện vào không gian địa chỉ

Một tệp thực thi nằm trên ổ đĩa chưa phải là một chương trình đang hoạt động. Để CPU hoặc bộ thực thi có thể sử dụng nó, môi trường phải **đưa nội dung cần thiết vào một không gian địa chỉ**, thiết lập cách truy cập các vùng mã và dữ liệu, rồi kết nối những thành phần mà chương trình phụ thuộc. Quá trình đó liên quan đến **nạp mã** (*loading*) và **liên kết** (*linking*).

Khi chương trình dùng thư viện dùng chung, việc nạp còn bao gồm ánh xạ các thư viện vào không gian địa chỉ của tiến trình và giải quyết những tham chiếu giữa chương trình với thư viện. Các bước cụ thể tùy hệ điều hành, định dạng tệp, kiến trúc và mô hình thực thi.

Trong phạm vi **RUNTIME_FUNDAMENTALS**, đây là kiến thức về runtime của chương trình và phần mềm nói chung, **không gắn với một ngôn ngữ lập trình cụ thể**. Tập trung vào câu hỏi: một tệp thực thi và các thư viện trở thành những vùng địa chỉ có thể sử dụng như thế nào, và môi trường đảm bảo những điều kiện gì trước khi chương trình chạy.

## 1. Nạp mã và liên kết là hai công việc liên quan

### 1.1. Nạp mã (loading)

**Nạp mã** là quá trình chuẩn bị tạo tác thực thi để nó có thể được thực hiện trong một môi trường cụ thể. Với một tiến trình chạy dưới hệ điều hành, bộ nạp thường đọc thông tin định dạng, tạo hoặc thiết lập không gian địa chỉ, ánh xạ những vùng cần thiết, chuẩn bị dữ liệu ban đầu và chuyển quyền điều khiển đến điểm vào phù hợp.

Nạp mã không nhất thiết có nghĩa là **chép toàn bộ tệp từ ổ đĩa vào RAM ngay lập tức**. Nhiều hệ thống ánh xạ các vùng của tệp vào không gian địa chỉ ảo; trang dữ liệu có thể chỉ được đưa vào RAM khi chương trình lần đầu truy cập chúng.

### 1.2. Liên kết (linking)

**Liên kết** là quá trình kết nối các thành phần chương trình và giải quyết những tham chiếu giữa chúng. Một thành phần có thể gọi hàm, đọc dữ liệu hoặc dùng ký hiệu do thành phần khác cung cấp. Liên kết xác định tham chiếu đó trỏ đến định nghĩa nào và cách địa chỉ hoặc thông tin cần thiết được thiết lập.

Liên kết có thể diễn ra ở nhiều thời điểm:

- **Khi xây dựng:** công cụ liên kết kết hợp các tệp đối tượng và thư viện để tạo sản phẩm cuối.
- **Khi nạp:** bộ nạp hoặc dynamic linker tìm thư viện, ánh xạ chúng và xử lý các tham chiếu cần thiết trước khi chương trình bắt đầu.
- **Trong lúc chạy:** chương trình có thể yêu cầu nạp thêm module hoặc thư viện theo nhu cầu; hệ thống thực hiện liên kết động cho thành phần vừa nạp.

Do đó, *loading* và *linking* không phải hai tên gọi của cùng một thao tác. Một chương trình có thể đã được liên kết ở giai đoạn xây dựng nhưng vẫn cần được nạp và ánh xạ khi khởi chạy. Ngược lại, một số việc liên kết chỉ hoàn tất khi bộ nạp biết địa chỉ thực tế của các thành phần trong tiến trình.

### 1.3. Hình dung tổng quát

~~~text
Tệp thực thi ─────┐
                 │
Thư viện dùng chung ─┐
                     ├──► Loader / Dynamic linker
Thư viện phụ thuộc ──┘            │
                                  ▼
                       Không gian địa chỉ tiến trình
                       ├─ vùng mã và dữ liệu của ứng dụng
                       ├─ vùng mã và dữ liệu của thư viện
                       ├─ vùng heap, stack và runtime
                       └─ các vùng ánh xạ khác
                                  │
                                  ▼
                         Chuyển đến entry point
                                  │
                                  ▼
                           Chương trình chạy
~~~

Sơ đồ mô tả một trường hợp ứng dụng native chạy dưới hệ điều hành có hỗ trợ thư viện dùng chung. Một chương trình bare-metal, một máy ảo bytecode hoặc một định dạng thực thi khác có thể có chuỗi nạp và liên kết khác.

## 2. Không gian địa chỉ của tiến trình

### 2.1. Vì sao cần không gian địa chỉ?

CPU thực hiện chỉ thị và truy cập dữ liệu thông qua địa chỉ. Một tiến trình cần một cách tổ chức các địa chỉ để mã của nó có thể tham chiếu đến:

- Mã lệnh của chính ứng dụng.
- Hằng số và dữ liệu được khởi tạo.
- Vùng dữ liệu zero-fill.
- Các thư viện và module được nạp.
- Heap, stack và dữ liệu runtime.
- Những tệp hoặc vùng nhớ được ánh xạ khi cần.

Trong hệ điều hành có quản lý bộ nhớ ảo, tiến trình thường nhìn thấy **không gian địa chỉ ảo riêng**. Hệ điều hành và MMU ánh xạ các trang ảo sang trang vật lý hoặc nguồn dữ liệu tương ứng, đồng thời kiểm soát quyền truy cập.

~~~text
Không gian địa chỉ ảo của tiến trình (minh họa)

Địa chỉ cao
┌───────────────────────────────────────────┐
│ Stack của các luồng                       │
├───────────────────────────────────────────┤
│ Vùng ánh xạ thư viện dùng chung            │
│ lib A: code / read-only data / data        │
│ lib B: code / read-only data / data        │
├───────────────────────────────────────────┤
│ Các tệp hoặc vùng nhớ được ánh xạ khác     │
├───────────────────────────────────────────┤
│ Heap                                      │
├───────────────────────────────────────────┤
│ DATA / BSS của chương trình chính          │
├───────────────────────────────────────────┤
│ RODATA của chương trình chính              │
├───────────────────────────────────────────┤
│ TEXT / CODE của chương trình chính         │
└───────────────────────────────────────────┘
Địa chỉ thấp
~~~

Đây là sơ đồ khái niệm, không phải một bố cục bắt buộc. Vị trí và thứ tự vùng thay đổi theo hệ điều hành, kiến trúc, trình nạp, ASLR, loại tạo tác và cách cấp phát. Stack có thể nằm ở vị trí khác; thư viện có thể được ánh xạ ở các vùng khác nhau; heap không nhất thiết nằm ngay sau BSS.

### 2.2. Địa chỉ ảo không phải vị trí vật lý cố định

Một địa chỉ ảo được chương trình sử dụng không nhất thiết tương ứng với một địa chỉ RAM cố định. MMU có thể dịch địa chỉ qua bảng trang; trang có thể hiện diện trong RAM, được nạp từ tệp, được chia sẻ hoặc chưa được đưa vào bộ nhớ vật lý.

~~~text
Lệnh của tiến trình truy cập địa chỉ ảo
                  │
                  ▼
           MMU tra bảng trang
                  │
          ┌───────┴────────┐
          │                │
     Trang hiện diện   Trang chưa hiện diện
          │                │
          ▼                ▼
    Truy cập RAM       Page fault
                           │
                           ▼
                 Hệ điều hành tìm nguồn
                 (tệp, zero-fill, swap...)
                           │
                           ▼
                  Nạp/ánh xạ trang và tiếp tục
~~~

**Page fault** không phải lúc nào cũng là lỗi nghiêm trọng. Đây có thể là cơ chế bình thường khi chương trình truy cập trang chưa được nạp vào RAM hoặc cần thiết lập ánh xạ mới. Nếu địa chỉ không hợp lệ hoặc quyền truy cập bị vi phạm, hệ điều hành có thể báo lỗi và kết thúc tiến trình.

### 2.3. Nhiều tiến trình có thể ánh xạ cùng một thư viện

Hai tiến trình có thể cùng sử dụng một thư viện dùng chung. Mỗi tiến trình có thể nhìn thấy thư viện tại địa chỉ ảo khác nhau, nhưng các trang mã chỉ đọc có thể được hệ điều hành dùng chung trong RAM nếu nội dung tương ứng giống nhau và chính sách cho phép.

Các trang dữ liệu cần thay đổi thường được ánh xạ riêng hoặc dùng cơ chế **copy-on-write**: ban đầu có thể cùng tham chiếu một trang; khi một tiến trình ghi vào trang đó, hệ thống tạo bản sao riêng để thay đổi không ảnh hưởng tiến trình khác.

Điều này giúp giảm việc nạp trùng mã thư viện, nhưng không có nghĩa mọi byte của thư viện luôn được chia sẻ. Trang dữ liệu, trạng thái khởi tạo, relocation và chính sách bảo mật có thể khiến một số vùng cần bản sao riêng.

## 3. Tệp thực thi được ánh xạ như thế nào?

### 3.1. Bộ nạp đọc cấu trúc tệp

Tệp thực thi thường chứa hoặc tham chiếu đến thông tin về:

- Kiến trúc và loại định dạng.
- Các vùng dữ liệu cần nạp hoặc ánh xạ.
- Địa chỉ ảo dự kiến hoặc quy tắc bố trí.
- Kích thước phần có dữ liệu trong tệp và kích thước vùng cần có khi chạy.
- Quyền đọc, ghi, thực thi của từng vùng.
- Điểm vào hoặc thông tin về bộ nạp tiếp theo.
- Danh sách thư viện và dữ liệu liên kết, nếu định dạng có hỗ trợ.

Bộ nạp kiểm tra định dạng và xác định các vùng có thể được đưa vào không gian địa chỉ. Nếu định dạng hoặc kiến trúc không được hỗ trợ, tiến trình có thể thất bại ngay trước khi mã ứng dụng được thực thi.

### 3.2. Phân đoạn nạp (loadable segments) và section

Trong một số định dạng, đặc biệt là ELF, cần phân biệt:

- **Section:** nhóm nội dung theo vai trò trong quá trình biên dịch và liên kết, ví dụ mã, dữ liệu, bảng ký hiệu, thông tin gỡ lỗi.
- **Segment:** mô tả vùng mà bộ nạp có thể ánh xạ vào không gian địa chỉ khi chạy, với thông tin về offset, địa chỉ ảo, kích thước và quyền.

Bộ nạp thường quan tâm đến **các phân đoạn có thể nạp** (*loadable segments*). Nhiều section có thể được gom vào cùng một segment. Section phục vụ công cụ liên kết không nhất thiết được ánh xạ vào tiến trình khi chạy; dữ liệu gỡ lỗi thường có thể nằm ngoài các vùng cần nạp.

Tên và cấu trúc tương ứng khác nhau giữa các định dạng. Không phải mọi định dạng đều sử dụng chính thuật ngữ section/segment như ELF.

### 3.3. Offset trong tệp, địa chỉ ảo và kích thước vùng

Một phân đoạn nạp thường có các thông tin tương tự:

| Thông tin | Ý nghĩa |
|---|---|
| File offset | Vị trí bắt đầu của nội dung tương ứng trong tệp. |
| Virtual address | Địa chỉ ảo dự kiến của vùng trong tiến trình, trước hoặc theo quy tắc điều chỉnh relocation. |
| File size | Số byte thực sự có trong tệp cho phân đoạn đó. |
| Memory size | Số byte vùng cần chiếm trong không gian địa chỉ khi chạy. |
| Flags / permissions | Quyền truy cập dự kiến, thường gồm đọc, ghi, thực thi. |
| Alignment | Yêu cầu căn chỉnh khi ánh xạ hoặc nạp. |

Ví dụ minh họa một phân đoạn dữ liệu:

~~~text
Thông tin phân đoạn
  file offset    = 0x2000
  virtual addr   = 0x600000
  file size      = 0x0800
  memory size    = 0x1000
  permission     = read + write

Nội dung trong tệp: 0x0800 byte
Vùng địa chỉ khi chạy: 0x1000 byte

Phần 0x0800 byte đầu: lấy nội dung từ tệp
Phần 0x0800 byte còn lại: được zero-fill
~~~

Đây là ví dụ số học để giải thích quan hệ kích thước, không phải giá trị cố định của một định dạng. Phần memory size lớn hơn file size thường được dùng để dành chỗ cho dữ liệu ban đầu bằng zero, chẳng hạn vùng BSS.

### 3.4. Căn chỉnh theo trang

Hệ thống bộ nhớ ảo thường ánh xạ theo **trang** (*page*), không phải theo từng byte tùy ý. Do đó, bộ nạp cần xử lý yêu cầu căn chỉnh của phân đoạn và kích thước trang. Một vùng có thể được làm tròn đến ranh giới trang; các phần đầu hoặc cuối trang có thể chứa byte thuộc vùng lân cận theo cách định dạng và loader cho phép.

Một phân đoạn có thể cần ánh xạ từ một trang bắt đầu sớm hơn file offset logic của nó, rồi áp dụng độ lệch bên trong trang. Các định dạng thực thi thường đặt quy tắc để offset trong tệp và địa chỉ ảo tương thích với yêu cầu căn chỉnh.

Không nên nhầm **kích thước segment** với **số trang vật lý đã được nạp**. Vùng địa chỉ có thể đã được thiết lập nhưng một số trang chỉ được đưa vào RAM theo nhu cầu.

### 3.5. File-backed mapping và zero-fill

Với vùng có dữ liệu trong tệp, hệ thống có thể ánh xạ trang dựa trên nội dung tệp. Khi trang được truy cập, dữ liệu tương ứng được đọc vào bộ nhớ vật lý theo cơ chế paging.

Với phần vùng cần có trong bộ nhớ nhưng không có byte tương ứng trong tệp, bộ nạp hoặc hệ điều hành có thể cung cấp vùng **zero-fill**. Đây là cơ chế thường dùng cho BSS hoặc phần dữ liệu chưa khởi tạo.

~~~text
Vùng cần có trong bộ nhớ
┌──────────────────────────┬──────────────────────────┐
│ Byte lấy từ tệp          │ Phần bổ sung zero-fill   │
│ file-backed              │ không có byte trong tệp  │
└──────────────────────────┴──────────────────────────┘
       file size                    memory size - file size
~~~

Zero-fill có thể được triển khai bằng trang zero dùng chung, trang mới được xóa trước khi cấp, hoặc cơ chế tương đương. Chi tiết không bắt buộc giống nhau; hợp đồng quan trọng là chương trình nhìn thấy giá trị ban đầu đúng theo định dạng và ABI.

## 4. Quyền truy cập của các vùng được ánh xạ

Khi ánh xạ, bộ nạp và hệ điều hành thiết lập quyền truy cập thích hợp cho từng vùng:

| Vùng điển hình | Quyền thường gặp | Mục đích |
|---|---|---|
| TEXT / CODE | Read + Execute | Đọc và thực hiện chỉ thị. |
| RODATA | Read | Đọc hằng số và dữ liệu cố định. |
| DATA / BSS | Read + Write | Đọc và thay đổi trạng thái dữ liệu. |
| Stack | Read + Write, thường không Execute | Lưu khung gọi và dữ liệu tạm. |
| Heap | Read + Write, thường không Execute | Cấp phát dữ liệu động. |

Đây là quy ước phổ biến; có nền tảng hoặc định dạng áp dụng chi tiết khác. Một số cơ chế bảo vệ còn chia nhỏ quyền theo trang, vùng nhớ hoặc chế độ đặc quyền.

**Không nên để vùng dữ liệu có quyền thực thi nếu không cần**, và cũng không nên để vùng mã có thể ghi tùy tiện. Cách đặt quyền này hỗ trợ nguyên tắc W^X (write xor execute), giúp giảm một số kiểu tấn công ghi dữ liệu rồi thực thi như mã.

Khi dynamic linker cần ghi địa chỉ đã hiệu chỉnh vào một số vùng, hệ thống có thể tạm thời cấp quyền ghi trong giai đoạn relocation rồi khóa lại theo chính sách. Các cơ chế như RELRO trên một số nền tảng minh họa cách bảo vệ dữ liệu liên kết sau khi hoàn tất khởi tạo.

## 5. Thư viện dùng chung được nạp vào tiến trình

### 5.1. Thư viện là một tạo tác có thể nạp

Thư viện dùng chung (*shared library*) là một thành phần phần mềm được xây dựng để nhiều chương trình có thể sử dụng mà không nhất thiết phải nhúng toàn bộ mã của thư viện vào từng tệp thực thi. Nó thường chứa mã, dữ liệu, thông tin ký hiệu và metadata liên kết.

Một chương trình có thể khai báo rằng nó phụ thuộc vào các thư viện nhất định. Khi khởi chạy, bộ nạp hoặc dynamic linker xác định thư viện cần có, tìm chúng theo quy tắc nền tảng và ánh xạ các vùng tương ứng vào không gian địa chỉ của tiến trình.

~~~text
                 Không gian địa chỉ tiến trình
┌───────────────────────────────────────────────────┐
│ Ứng dụng chính                                     │
│   CODE | RODATA | DATA                             │
├───────────────────────────────────────────────────┤
│ Thư viện A                                        │
│   CODE | RODATA | DATA                             │
├───────────────────────────────────────────────────┤
│ Thư viện B                                        │
│   CODE | RODATA | DATA                             │
├───────────────────────────────────────────────────┤
│ Loader / runtime data / heap / stack / mappings   │
└───────────────────────────────────────────────────┘
~~~

Các vùng trong sơ đồ không nhất thiết nằm liền nhau. Mỗi thư viện có thể gồm nhiều phân đoạn, được ánh xạ ở các địa chỉ khác nhau và có thể có phụ thuộc vào những thư viện khác.

### 5.2. Phụ thuộc thư viện có thể kéo theo phụ thuộc khác

Ví dụ, ứng dụng phụ thuộc thư viện A; thư viện A lại phụ thuộc thư viện B. Khi nạp A, bộ liên kết có thể cần tìm và nạp B trước khi quá trình khởi tạo hoàn tất.

~~~text
Ứng dụng
   │
   ▼
Thư viện A
   │
   ├────────► Thư viện B
   │
   └────────► Thư viện C
                 │
                 ▼
             Thư viện D
~~~

Đồ thị phụ thuộc thực tế có thể phức tạp hơn và có thể có nhiều đường cùng trỏ đến một thư viện. Bộ liên kết phải xử lý các phụ thuộc trùng, chu trình hoặc xung đột phiên bản theo quy tắc của nền tảng.

Nếu thiếu một thư viện bắt buộc, không tìm thấy phiên bản phù hợp hoặc kiến trúc/ABI không tương thích, tiến trình có thể không khởi chạy được. Việc tệp thực thi chính tồn tại và đúng định dạng vẫn chưa đủ.

### 5.3. Vì sao mã thư viện có thể được chia sẻ?

Mã của thư viện thường được ánh xạ với quyền chỉ đọc và thực thi. Nếu nhiều tiến trình sử dụng cùng một phiên bản tương thích, hệ điều hành có thể chia sẻ các trang vật lý chứa mã thư viện thay vì giữ nhiều bản sao.

Các vùng dữ liệu có thể cần bản riêng cho mỗi tiến trình, nhất là khi có relocation hoặc dữ liệu toàn cục có thể thay đổi. Copy-on-write có thể giúp trì hoãn việc tạo bản sao đến khi một tiến trình thực sự ghi.

Do đó, shared library là **thành phần dùng chung về tạo tác và có thể dùng chung một phần trang vật lý**, nhưng không có nghĩa toàn bộ trạng thái của thư viện được chia sẻ giữa mọi tiến trình.

## 6. Dynamic linker giải quyết tham chiếu như thế nào?

### 6.1. Symbol và tham chiếu

Khi một thành phần gọi hàm hoặc truy cập dữ liệu do thư viện cung cấp, mã đã biên dịch có thể chưa biết địa chỉ cuối cùng của định nghĩa đó. Thay vào đó, nó giữ một **tham chiếu ký hiệu** (*symbol reference*) hoặc thông tin relocation để bộ liên kết xác định vị trí thực tế.

Một ký hiệu thường có tên, loại, phạm vi nhìn thấy và thông tin về thành phần định nghĩa. Ví dụ khái niệm:

~~~text
Ứng dụng cần ký hiệu: calculate_total

Thư viện A cung cấp:
  calculate_total  → vị trí tương đối trong thư viện

Dynamic linker:
  tìm định nghĩa phù hợp
  xác định địa chỉ thư viện sau khi ánh xạ
  hoàn tất tham chiếu theo quy tắc liên kết
~~~

Tên ký hiệu trong ví dụ chỉ minh họa ý tưởng. Quy tắc tìm kiếm có thể phụ thuộc thứ tự thư viện, phạm vi symbol, versioning, visibility và cơ chế riêng của nền tảng.

### 6.2. Relocation: hiệu chỉnh địa chỉ

**Relocation** là quá trình điều chỉnh các tham chiếu địa chỉ trong mã hoặc dữ liệu để chúng phù hợp với vị trí mà thành phần thực sự được nạp. Khi thư viện hoặc chương trình được đặt tại một base address khác địa chỉ dự kiến, một số giá trị địa chỉ phải được hiệu chỉnh.

Ví dụ khái niệm:

~~~text
Địa chỉ tương đối trong thư viện: offset = 0x1200
Địa chỉ cơ sở khi được ánh xạ:  base  = 0x70000000

Địa chỉ cần tham chiếu:
base + offset = 0x70001200
~~~

Đây là phép cộng minh họa cho một kiểu tham chiếu tương đối đơn giản. Relocation thực tế có nhiều loại: absolute, relative, PC-relative, GOT/PLT hoặc dạng đặc thù kiến trúc. Không phải mọi relocation đều chỉ là cộng base vào offset.

### 6.3. Liên kết động khi nạp và khi gọi lần đầu

Một số hệ thống giải quyết tất cả tham chiếu cần thiết **ngay khi chương trình khởi chạy** (*eager binding*). Hệ thống khác có thể trì hoãn một phần việc tìm địa chỉ hàm cho đến khi hàm được gọi lần đầu (*lazy binding*).

~~~text
Eager binding
  Nạp chương trình
      → nạp thư viện
      → giải quyết tham chiếu
      → chạy logic ứng dụng

Lazy binding (nếu được hỗ trợ/cấu hình)
  Nạp chương trình
      → chuẩn bị cơ chế tra cứu
      → chạy logic ứng dụng
      → lần đầu gọi hàm thư viện
      → dynamic linker tra cứu và cập nhật đích gọi
      → các lần gọi sau dùng đích đã thiết lập
~~~

Lazy binding có thể giảm công việc khởi động nếu một số hàm không bao giờ được gọi, nhưng làm phát sinh công việc ở lần gọi đầu và có thể ảnh hưởng đến quan sát lỗi. Không phải nền tảng nào cũng hỗ trợ hoặc bật cơ chế này; chính sách bảo mật và cách liên kết có thể yêu cầu giải quyết sớm.

### 6.4. Dynamic linker không chỉ tìm tệp thư viện

Ngoài tìm tệp, bộ liên kết động có thể cần:

- Kiểm tra định dạng, kiến trúc và ABI của thư viện.
- Nạp các phụ thuộc của thư viện.
- Xây dựng phạm vi tra cứu ký hiệu.
- Xử lý symbol version hoặc quy tắc tương thích.
- Áp dụng relocation.
- Thiết lập bảng gọi gián tiếp hoặc vùng dữ liệu liên kết.
- Thực hiện các bước khởi tạo của thư viện theo quy ước.

Một thư viện có thể được tìm thấy nhưng vẫn không sử dụng được nếu thiếu symbol, sai phiên bản ABI, relocation không hợp lệ hoặc phụ thuộc của chính nó không thể nạp.

## 7. Static linking, dynamic linking và nạp module trong lúc chạy

| Cách tổ chức | Khi nào thành phần được kết nối? | Đặc điểm |
|---|---|---|
| **Static linking** | Chủ yếu trong giai đoạn xây dựng | Mã cần thiết từ thư viện được kết hợp vào tạo tác cuối; giảm phụ thuộc thư viện dùng chung lúc khởi chạy nhưng có thể làm sản phẩm lớn hơn. |
| **Dynamic linking** | Khi nạp hoặc theo cơ chế liên kết động | Tệp thực thi tham chiếu thư viện bên ngoài; có thể chia sẻ mã và cập nhật thư viện độc lập, nhưng cần tìm và tương thích thư viện lúc chạy. |
| **Runtime loading / plugin loading** | Trong khi chương trình đang hoạt động | Ứng dụng yêu cầu nạp thêm module hoặc thư viện theo nhu cầu; cần quản lý vòng đời, symbol và trạng thái module. |

Static linking không loại bỏ mọi công việc của loader: tệp kết quả vẫn cần được nạp, ánh xạ và chuẩn bị không gian địa chỉ. Dynamic linking cũng không có nghĩa mọi hàm đều được tra cứu lại ở mỗi lần gọi; sau khi tham chiếu đã được giải quyết, cơ chế gọi có thể dùng địa chỉ đã thiết lập.

### 7.1. Nạp module theo yêu cầu

Một ứng dụng có thể chỉ nạp plugin khi người dùng mở một chức năng:

~~~text
Ứng dụng khởi động
       │
       ▼
Chỉ nạp các thư viện nền tảng
       │
       ▼
Người dùng chọn tính năng mở rộng
       │
       ▼
Ứng dụng yêu cầu nạp plugin
       │
       ▼
Loader ánh xạ module
       │
       ▼
Dynamic linker xử lý symbol / relocation
       │
       ▼
Ứng dụng gọi giao diện plugin
~~~

Nạp theo yêu cầu có thể giảm thời gian khởi động hoặc bộ nhớ nếu module không được sử dụng. Tuy nhiên, chương trình phải xử lý lỗi nạp muộn, phiên bản plugin không tương thích, khởi tạo thất bại và việc giải phóng module an toàn khi không còn mã của module đang được sử dụng.

## 8. ASLR và vị trí thư viện thay đổi giữa các lần chạy

### 8.1. Address Space Layout Randomization

**ASLR** là kỹ thuật ngẫu nhiên hóa một số vị trí vùng địa chỉ khi khởi chạy, nhằm làm cho địa chỉ mã, thư viện, stack hoặc vùng khác khó dự đoán hơn. Điều này góp phần giảm độ tin cậy của một số kiểu khai thác dựa vào địa chỉ cố định.

~~~text
Lần chạy A                          Lần chạy B

Ứng dụng: 0x00400000               Ứng dụng: 0x55A00000
Thư viện: 0x70000000               Thư viện: 0x6F200000
Stack:    0x7FFF....               Stack:    0x7FFE....

Các địa chỉ minh họa, không phải dải địa chỉ thực tế.
~~~

Khi vị trí nạp thay đổi, relocation và cách tạo mã phải bảo đảm tham chiếu vẫn đúng. Tạo tác hỗ trợ vị trí tương đối hoặc dạng thực thi độc lập vị trí (*position-independent*) có thể được đặt ở nhiều base address khác nhau theo cơ chế của nền tảng.

ASLR không tự sửa được một tạo tác sai ISA hoặc ABI; nó cũng không bảo đảm mọi vùng đều ngẫu nhiên hóa với cùng mức độ. Phạm vi hỗ trợ phụ thuộc OS, định dạng, cách xây dựng và cấu hình.

### 8.2. Vì sao không nên giả định địa chỉ thư viện cố định?

Một ứng dụng không nên mã hóa cứng địa chỉ của hàm trong thư viện nếu giao diện chính thức chỉ cung cấp symbol hoặc API. Địa chỉ có thể đổi theo lần chạy, phiên bản thư viện, thứ tự nạp, ASLR hoặc môi trường khác.

Dynamic linker và cơ chế relocation tồn tại một phần để xử lý sự khác biệt về vị trí. Mã ứng dụng nên dựa vào **giao diện được công bố và quy tắc liên kết**, không dựa vào địa chỉ tình cờ quan sát được ở một lần chạy.

## 9. Nạp theo nhu cầu và page fault

### 9.1. Ánh xạ không đồng nghĩa tất cả trang đã nằm trong RAM

Sau khi loader thiết lập vùng địa chỉ, nhiều trang có thể vẫn chưa được đọc từ tệp vào RAM. Khi CPU truy cập một trang chưa hiện diện, page fault đưa quyền điều khiển đến hệ điều hành. Hệ điều hành xác định trang đó hợp lệ hay không, rồi có thể nạp nội dung từ tệp, tạo trang zero hoặc lấy dữ liệu từ nguồn lưu trữ khác.

Điều này được gọi là **demand paging** (nạp trang theo nhu cầu). Nó giúp tránh đọc toàn bộ nội dung tạo tác ngay khi khởi động, đặc biệt với chương trình lớn chỉ dùng một phần mã hoặc dữ liệu.

### 9.2. Ví dụ

Một ứng dụng có ba vùng mã:

- Vùng khởi tạo và xử lý giao diện được dùng ngay.
- Vùng xuất báo cáo chỉ được dùng khi người dùng chọn chức năng.
- Vùng phân tích dữ liệu lớn chỉ được dùng trong một số phiên làm việc.

Nếu các vùng được ánh xạ theo cơ chế demand paging, trang chứa mã của chức năng chưa dùng có thể chưa cần được đưa vào RAM. Khi chức năng được gọi lần đầu, page fault hợp lệ có thể khiến trang được nạp rồi chương trình tiếp tục.

Điều này khác với **runtime loading một module**. Demand paging thường đưa các trang thuộc vùng đã ánh xạ vào RAM khi cần; runtime loading có thể thay đổi cấu trúc thành phần được nạp và thêm một thư viện/module mới vào tiến trình.

### 9.3. Page fault hợp lệ và lỗi truy cập

| Tình huống | Kết quả có thể |
|---|---|
| Trang thuộc vùng hợp lệ nhưng chưa có trong RAM | Hệ điều hành nạp hoặc tạo trang rồi tiếp tục lệnh. |
| Trang hợp lệ nhưng truy cập lần đầu cần thiết lập copy-on-write | Hệ điều hành tạo bản sao riêng rồi cho tiếp tục. |
| Đọc vùng chỉ có quyền ghi hoặc thực thi | Có thể bị từ chối do quyền không phù hợp. |
| Truy cập địa chỉ chưa được ánh xạ hoặc ngoài vùng hợp lệ | Có thể phát sinh lỗi truy cập và tiến trình bị dừng. |
| Thư viện không được nạp hoặc symbol không được liên kết | Lỗi thường xuất hiện ở giai đoạn nạp/liên kết hoặc khi gọi, tùy cơ chế. |

Page fault là cơ chế của bộ nhớ ảo; lỗi thiếu thư viện là vấn đề nạp và phụ thuộc. Hai lỗi có thể cùng được phát hiện trong giai đoạn khởi chạy nhưng cần cách chẩn đoán khác nhau.

## 10. Theo dấu toàn bộ quá trình từ tệp đến lệnh đầu tiên

Xét một chương trình native có phụ thuộc vào thư viện dùng chung:

~~~text
1. Hệ điều hành nhận yêu cầu khởi chạy
             │
             ▼
2. Loader kiểm tra định dạng và kiến trúc
             │
             ▼
3. Tạo không gian địa chỉ và ánh xạ segment chính
             │
             ▼
4. Xác định dynamic linker nếu tạo tác yêu cầu
             │
             ▼
5. Dynamic linker tìm và ánh xạ thư viện phụ thuộc
             │
             ▼
6. Xử lý symbol và relocation cần thiết
             │
             ▼
7. Thiết lập quyền trang và trạng thái khởi tạo
             │
             ▼
8. Chuẩn bị stack, đối số và môi trường
             │
             ▼
9. Chuyển quyền tới entry point / startup code
             │
             ▼
10. Runtime hoàn tất khởi tạo và gọi logic ứng dụng
~~~

Đây là trình tự khái quát. Một số bước có thể diễn ra theo thứ tự khác, do kernel loader, dynamic linker hoặc startup code thực hiện; một số bước có thể được trì hoãn đến khi chương trình sử dụng thành phần tương ứng.

### 10.1. Những gì có thể thất bại ở mỗi giai đoạn?

| Giai đoạn | Ví dụ lỗi |
|---|---|
| Kiểm tra định dạng | Tệp hỏng, định dạng không được hỗ trợ, sai kiến trúc. |
| Tạo không gian địa chỉ | Không đủ tài nguyên địa chỉ hoặc bộ nhớ, ánh xạ xung đột. |
| Nạp segment | Không đọc được tệp, vùng không hợp lệ, quyền hoặc alignment không phù hợp. |
| Nạp dynamic linker/thư viện | Không tìm thấy loader, thiếu thư viện, sai phiên bản hoặc ABI. |
| Symbol/relocation | Thiếu symbol, xung đột định nghĩa, relocation không được hỗ trợ. |
| Thiết lập stack/runtime | Stack không hợp lệ, cấu hình khởi tạo sai, initializer thất bại. |
| Chạy ứng dụng | Lỗi logic, thiếu quyền/tài nguyên hoặc phụ thuộc chỉ được dùng ở nhánh xử lý sau đó. |

Không phải mọi lỗi đều có thông báo rõ ràng cho người dùng. Khi chẩn đoán, cần lấy log từ loader, dynamic linker, hệ điều hành hoặc bộ thực thi tương ứng.

## 11. Các khái niệm gần nhau cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Phân biệt với |
|---|---|---|
| **Loading** | Thành phần được đưa vào hoặc ánh xạ vào môi trường thực thi như thế nào? | Linking giải quyết quan hệ và tham chiếu giữa các thành phần. |
| **Linking** | Symbol và tham chiếu giữa các thành phần được kết nối ra sao? | Loading chuẩn bị vùng địa chỉ và trạng thái để thực thi. |
| **Mapping** | Vùng địa chỉ ảo liên hệ với tệp, RAM hoặc nguồn dữ liệu nào? | Copying là chép byte; mapping không nhất thiết sao chép ngay. |
| **Relocation** | Tham chiếu địa chỉ được điều chỉnh theo vị trí nạp ra sao? | Symbol lookup tìm định nghĩa; relocation cập nhật tham chiếu theo quy tắc. |
| **Page fault** | Trang được truy cập nhưng chưa sẵn sàng hoặc quyền không phù hợp? | Missing library là lỗi phụ thuộc/nạp thư viện. |
| **Demand paging** | Trang nào chỉ được đưa vào RAM khi cần? | Dynamic module loading có thể bổ sung thành phần mới vào tiến trình. |
| **Dynamic linking** | Thư viện dùng chung và tham chiếu được kết nối lúc nạp hoặc trong lúc chạy? | Static linking kết hợp mã thư viện chủ yếu ở giai đoạn xây dựng. |
| **ASLR** | Vị trí vùng địa chỉ được ngẫu nhiên hóa như thế nào? | Relocation giúp tham chiếu vẫn đúng khi vị trí nạp thay đổi. |

Những khái niệm này thường phối hợp trong một lần khởi chạy. Hiểu đúng vai trò của từng khái niệm giúp xác định lỗi đang nằm ở định dạng, địa chỉ, trang nhớ, phụ thuộc thư viện hay tham chiếu liên kết.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Loader có bắt buộc phải chép toàn bộ tệp thực thi vào RAM trước khi chạy không?

**Trả lời:** Không. Nhiều hệ thống ánh xạ các vùng của tệp vào không gian địa chỉ và chỉ nạp trang vào RAM khi cần truy cập.

**Câu 2.** Section và loadable segment có phải cùng một khái niệm không?

**Trả lời:** Không. Section thường tổ chức nội dung cho công cụ xây dựng/liên kết; segment mô tả vùng có thể nạp hoặc ánh xạ khi chạy trong những định dạng có phân biệt hai khái niệm này.

**Câu 3.** Vì sao memory size của một vùng có thể lớn hơn file size?

**Trả lời:** Vùng trong bộ nhớ có thể cần thêm không gian zero-fill, ví dụ cho dữ liệu BSS, dù các byte zero không được lưu tường minh trong tệp.

**Câu 4.** Nhiều tiến trình dùng cùng thư viện có nghĩa mọi dữ liệu thư viện đều được chia sẻ không?

**Trả lời:** Không. Các trang mã chỉ đọc có thể được chia sẻ; dữ liệu cần thay đổi, relocation hoặc trạng thái riêng thường cần ánh xạ riêng hay copy-on-write.

**Câu 5.** Dynamic linker làm gì khi cần giải quyết một symbol?

**Trả lời:** Nó tìm định nghĩa phù hợp theo quy tắc liên kết, xác định vị trí thành phần sau khi nạp và xử lý relocation hoặc cơ chế gọi tương ứng để tham chiếu trỏ đến đúng nơi.

**Câu 6.** Vì sao ASLR không làm chương trình tự hỏng khi thư viện được đặt ở địa chỉ khác?

**Trả lời:** Tạo tác và bộ liên kết sử dụng relocation hoặc cách tham chiếu tương đối phù hợp để điều chỉnh địa chỉ theo vị trí nạp thực tế. Mã phụ thuộc địa chỉ cố định không được xử lý đúng có thể không tương thích.

**Câu 7.** Demand paging có giống nạp plugin khi người dùng mở chức năng không?

**Trả lời:** Không. Demand paging thường đưa trang thuộc vùng đã ánh xạ vào RAM khi truy cập. Nạp plugin có thể bổ sung module mới và thực hiện liên kết động trong lúc chương trình hoạt động.

## 13. Tóm lược tư duy

Nạp mã chuẩn bị các vùng địa chỉ và trạng thái để tạo tác có thể được thực thi. Liên kết kết nối những thành phần phụ thuộc và giải quyết tham chiếu giữa chương trình với thư viện. Với hệ thống dùng bộ nhớ ảo, loader thường ánh xạ các phân đoạn của tệp vào không gian địa chỉ tiến trình; trang thực tế có thể được nạp theo nhu cầu. Dynamic linker tiếp tục nạp thư viện, tìm symbol và xử lý relocation theo quy tắc của nền tảng.

Điều cần ghi nhớ là **ánh xạ không đồng nghĩa chép toàn bộ tệp vào RAM**, **liên kết không đồng nghĩa với nạp**, và **thư viện dùng chung không có nghĩa mọi trạng thái dữ liệu đều dùng chung**. Khi một chương trình không khởi chạy được, hãy lần theo định dạng, phân đoạn, địa chỉ, quyền, thư viện, symbol và relocation để xác định điều kiện nào chưa được đáp ứng.
