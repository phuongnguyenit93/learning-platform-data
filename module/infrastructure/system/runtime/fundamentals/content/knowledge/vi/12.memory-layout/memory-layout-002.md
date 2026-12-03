# Vùng mã, dữ liệu tĩnh, ngăn xếp, heap và vùng ánh xạ

## 1. Chương trình được bố trí trong bộ nhớ như thế nào?

Khi một chương trình chạy, mã lệnh và dữ liệu cần thiết phải được đặt trong một không gian mà môi trường thực thi có thể truy cập. Những phần khác nhau có mục đích và vòng đời khác nhau: mã lệnh cần được đọc và thực thi; dữ liệu tĩnh tồn tại theo vòng đời của chương trình hoặc module; ngăn xếp hỗ trợ lời gọi và trạng thái tạm thời; heap phục vụ các vùng dữ liệu được cấp phát trong lúc chạy; còn vùng ánh xạ kết nối không gian địa chỉ với tệp, thư viện, bộ nhớ chia sẻ hoặc tài nguyên khác.

Việc hiểu cách bố trí này giúp giải thích các hiện tượng như:

- Vì sao một hàm có thể được gọi nhiều lần nhưng mỗi lần có dữ liệu cục bộ riêng.
- Vì sao dữ liệu được cấp phát động có thể tồn tại lâu hơn một lần gọi hàm.
- Vì sao nhiều tiến trình có thể dùng chung mã thư viện nhưng vẫn có dữ liệu riêng.
- Vì sao truy cập một địa chỉ không hợp lệ có thể gây lỗi bảo vệ bộ nhớ.
- Vì sao một chương trình có thể sử dụng nhiều bộ nhớ ảo hơn lượng RAM đang có.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Vì vậy, bài này mô tả bố trí bộ nhớ theo khái niệm chung, áp dụng cho chương trình native, máy ảo, bộ thông dịch, dịch vụ máy chủ và phần mềm nhúng. Cách bố trí thực tế phụ thuộc hệ điều hành, kiến trúc, bộ nạp, runtime và cấu hình triển khai.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt không gian địa chỉ ảo của tiến trình với RAM vật lý.
2. Giải thích vai trò của vùng mã, dữ liệu tĩnh, stack, heap và vùng ánh xạ.
3. Mô tả vòng đời của dữ liệu và quan hệ giữa stack frame với lời gọi hàm.
4. Giải thích cách bộ nạp và hệ điều hành chuẩn bị các vùng bộ nhớ.
5. Nhận biết quyền truy cập, vùng bảo vệ, ASLR và các lỗi quản lý bộ nhớ thường gặp.
6. Hiểu vì sao layout của runtime máy ảo có thể khác layout của một chương trình native.

## 2. Trước hết: không gian địa chỉ ảo và RAM vật lý

Trong nhiều hệ thống hiện đại, mỗi tiến trình nhìn thấy một **không gian địa chỉ ảo (virtual address space)**. Các địa chỉ mà chương trình sử dụng là địa chỉ trong không gian này. Hệ điều hành và phần cứng quản lý bộ nhớ phối hợp ánh xạ những địa chỉ đó tới các trang bộ nhớ vật lý, vùng lưu trữ hoặc cơ chế khác.

Điều này tạo ra một lớp trừu tượng quan trọng:

- Một tiến trình thường có không gian địa chỉ riêng, giúp cách ly bộ nhớ với tiến trình khác.
- Hai tiến trình có thể dùng cùng một địa chỉ ảo nhưng địa chỉ đó ánh xạ tới nội dung vật lý khác nhau.
- Nhiều tiến trình có thể cùng ánh xạ một trang vật lý, chẳng hạn trang mã thư viện chỉ đọc.
- Một vùng địa chỉ có thể được dành trước nhưng chỉ được cấp trang vật lý khi thực sự truy cập.
- Một phần dữ liệu có thể được đưa ra khỏi RAM và nạp lại theo cơ chế quản lý bộ nhớ của hệ thống.

Vì vậy, **địa chỉ ảo không phải số thứ tự của ô RAM vật lý**. Cũng không nên suy ra rằng toàn bộ không gian địa chỉ mà tiến trình nhìn thấy đang chiếm lượng RAM tương ứng.

### 2.1. Trang bộ nhớ và ánh xạ

Hệ thống thường quản lý bộ nhớ theo các đơn vị gọi là **trang (page)**. Một vùng địa chỉ ảo gồm một hoặc nhiều trang; bảng ánh xạ và cơ chế phần cứng xác định trang đó hiện được ánh xạ như thế nào.

Khi chương trình truy cập một trang chưa được thiết lập sẵn, có thể phát sinh **page fault**. Page fault không nhất thiết là lỗi chương trình: nó có thể là cơ chế bình thường để hệ thống cấp trang mới, nạp nội dung từ tệp hoặc xử lý copy-on-write. Nếu thao tác truy cập vi phạm quyền hoặc địa chỉ không hợp lệ, hệ thống có thể báo lỗi nghiêm trọng cho tiến trình.

### 2.2. Layout là sơ đồ logic, không phải bản đồ cố định

Một sơ đồ bố trí bộ nhớ thường chia thành các vùng theo chức năng. Tuy nhiên, ranh giới và thứ tự địa chỉ không giống nhau trên mọi hệ thống. ASLR có thể thay đổi vị trí nạp; kiến trúc có thể dùng cách tổ chức khác; một số runtime tạo thêm vùng riêng; hệ thống nhúng có thể không có bộ nhớ ảo.

Do đó, các hình trong bài là **mô hình khái niệm** để hiểu trách nhiệm và vòng đời, không phải địa chỉ hay thứ tự bắt buộc của mọi tiến trình.

## 3. Bức tranh tổng thể của một không gian địa chỉ tiến trình

Một không gian địa chỉ của tiến trình có thể chứa các vùng sau:

| Vùng | Nội dung thường gặp | Mục đích |
| --- | --- | --- |
| **Vùng mã (text/code)** | Lệnh máy hoặc mã thực thi đã nạp | Chứa mã cần được bộ xử lý thực thi. |
| **Dữ liệu chỉ đọc** | Hằng số, chuỗi cố định, bảng tra cứu không thay đổi | Cho phép đọc dữ liệu mà không cho ghi trong cấu hình bảo vệ phù hợp. |
| **Dữ liệu tĩnh đã khởi tạo** | Biến toàn cục/module có giá trị ban đầu | Giữ dữ liệu có vòng đời dài và giá trị khởi tạo xác định. |
| **Dữ liệu tĩnh chưa khởi tạo tường minh (BSS)** | Vùng biến tĩnh được quy ước bắt đầu bằng 0 | Tránh phải lưu toàn bộ byte 0 trong tệp tạo tác. |
| **Heap** | Các khối dữ liệu được cấp phát trong lúc chạy | Phục vụ dữ liệu có kích thước/vòng đời động. |
| **Stack của từng luồng** | Stack frame, địa chỉ trả về, dữ liệu tạm và trạng thái gọi | Hỗ trợ lời gọi, trả về và thực thi của luồng. |
| **Vùng ánh xạ** | Tệp ánh xạ, thư viện dùng chung, bộ nhớ ẩn danh, vùng chia sẻ | Kết nối nội dung bên ngoài hoặc vùng bộ nhớ được quản lý với địa chỉ tiến trình. |
| **Vùng runtime/hệ thống** | Bảng quản lý, mã runtime, dữ liệu nội bộ, vùng JIT hoặc cấu trúc hỗ trợ | Hỗ trợ bộ máy thực thi và hoạt động của tiến trình. |

Sơ đồ minh họa một cách sắp xếp thường được dùng để giảng giải:

~~~text
             KHÔNG GIAN ĐỊA CHỈ ẢO CỦA TIẾN TRÌNH

       +-----------------------------------------+
       | Stack của luồng A                       |
       | Stack của luồng B                       |
       | (mỗi luồng có vùng stack riêng)         |
       +-----------------------------------------+
       | Vùng ánh xạ                             |
       | - thư viện dùng chung                   |
       | - tệp ánh xạ / bộ nhớ chia sẻ           |
       | - vùng ẩn danh                          |
       +-----------------------------------------+
       | Heap                                    |
       | - các khối cấp phát động                |
       +-----------------------------------------+
       | BSS: dữ liệu tĩnh khởi tạo bằng 0       |
       +-----------------------------------------+
       | Data: dữ liệu tĩnh có giá trị ban đầu   |
       +-----------------------------------------+
       | Read-only data: hằng số                 |
       +-----------------------------------------+
       | Text/code: mã thực thi                  |
       +-----------------------------------------+

       Sơ đồ không biểu thị tỷ lệ, địa chỉ hay hướng
       tăng/giảm của các vùng trên mọi nền tảng.
~~~

Trong nhiều tiến trình native, stack thường nằm ở phía địa chỉ cao và có xu hướng phát triển về phía địa chỉ thấp; heap có thể phát triển theo hướng ngược lại. Đây chỉ là một cách bố trí thường gặp. Không nên dựa vào hướng tăng/giảm đó như một quy tắc phổ quát.

Một số vùng trong sơ đồ có thể được gộp, tách hoặc xen kẽ. Thư viện dùng chung và vùng ánh xạ thường được nạp ở vị trí do hệ thống chọn; runtime có thể tạo nhiều heap hoặc nhiều arena; mã được biên dịch lúc chạy có thể nằm trong vùng thực thi riêng.

## 4. Vùng mã (text/code segment)

**Vùng mã** chứa những lệnh mà bộ xử lý hoặc bộ máy thực thi cần thực hiện. Với chương trình native, đây thường là các lệnh máy phù hợp kiến trúc đích. Với máy ảo, mã thực thi có thể là bytecode hoặc dạng trung gian được bộ máy ảo đọc; nếu có biên dịch động, mã máy được tạo ra có thể nằm trong vùng khác do runtime quản lý.

### 4.1. Quyền truy cập của vùng mã

Vùng mã thường cần quyền **đọc và thực thi**, nhưng không cần quyền ghi trong quá trình chạy thông thường. Hệ điều hành và phần cứng có thể áp dụng quyền trang để ngăn chương trình sửa trực tiếp mã đang thực thi.

Việc tách quyền đọc, ghi và thực thi giúp giảm nguy cơ dữ liệu bị thực thi như mã hoặc mã bị thay đổi ngoài dự kiến. Một nguyên tắc bảo vệ phổ biến là **W^X (Write XOR Execute)**: vùng nhớ không đồng thời có quyền ghi và thực thi theo chính sách được áp dụng.

Đây là chính sách bảo vệ thường gặp, không phải bảo đảm giống nhau ở mọi nền tảng. Runtime có JIT có thể cần tạo mã động; khi đó nó phải sử dụng cơ chế cấp phát và đổi quyền vùng nhớ theo quy tắc bảo mật của hệ thống.

### 4.2. Mã có thể được chia sẻ

Nếu nhiều tiến trình chạy cùng một chương trình hoặc dùng cùng một thư viện, hệ điều hành có thể ánh xạ cùng các trang mã chỉ đọc vào nhiều không gian địa chỉ. Mỗi tiến trình vẫn có địa chỉ ảo riêng, nhưng các địa chỉ đó có thể cùng tham chiếu tới trang vật lý chứa mã.

Việc chia sẻ mã giúp tiết kiệm RAM. Dữ liệu riêng của từng tiến trình vẫn được tách biệt theo ánh xạ và quyền tương ứng.

### 4.3. Mã nguồn, mã trong tệp và vùng mã khi chạy khác nhau

Mã nguồn là nội dung trước khi được chuyển đổi. Tệp tạo tác có thể chứa mã máy, bytecode hoặc nhiều thành phần. Vùng mã trong không gian địa chỉ là phần được nạp hoặc tạo ra để thực thi. Ba khái niệm này liên quan nhưng không đồng nhất.

Ví dụ:

- Một tệp đối tượng có thể chứa mã chưa liên kết và thông tin tái định vị, chưa phải chương trình có thể chạy trực tiếp.
- Một tệp thực thi native có thể được bộ nạp ánh xạ vào bộ nhớ theo các vùng có quyền khác nhau.
- Một máy ảo có thể đọc bytecode và tạo mã máy tối ưu lúc chạy.

## 5. Dữ liệu tĩnh: vùng dữ liệu có vòng đời dài

**Dữ liệu tĩnh** là dữ liệu có vùng lưu trữ được xác định theo vòng đời của chương trình hoặc module, thay vì được tạo mới cho mỗi lần gọi hàm. Khái niệm này thường bao gồm dữ liệu toàn cục, biến cấp module, hằng số hoặc những vùng có thời gian tồn tại dài.

Tùy định dạng và hệ thống, dữ liệu tĩnh có thể được chia thành nhiều vùng để hỗ trợ khởi tạo và bảo vệ:

- **Read-only data:** dữ liệu chỉ đọc như hằng số hoặc chuỗi cố định.
- **Initialized data:** dữ liệu có giá trị ban đầu được lưu trong tạo tác.
- **BSS/zero-initialized data:** vùng dữ liệu được quy ước khởi đầu bằng 0 hoặc giá trị zero tương ứng, không cần lưu mọi byte trong tệp.

### 5.1. Dữ liệu tĩnh đã khởi tạo

Giả sử chương trình có một giá trị cấu hình mặc định:

~~~text
static retryLimit = 3
static serviceName = "report-worker"
~~~

Các giá trị ban đầu này có thể được lưu trong vùng dữ liệu của tạo tác. Khi chương trình được nạp, bộ nạp chuẩn bị vùng nhớ tương ứng và đặt giá trị ban đầu theo định dạng.

Nếu dữ liệu được phép thay đổi lúc chạy, vùng đó thường cần quyền ghi. Nếu là hằng số không thay đổi, nó có thể được đặt trong vùng chỉ đọc. Cách phân loại thực tế phụ thuộc công cụ xây dựng, định dạng và nền tảng.

### 5.2. BSS và dữ liệu khởi tạo bằng 0

Một chương trình có thể có vùng dữ liệu tĩnh cần bắt đầu bằng 0:

~~~text
static requestCount = 0
static errorFlags[1024] = all_zero
~~~

Định dạng tạo tác có thể mô tả kích thước vùng cần tạo mà không lưu toàn bộ 1024 byte zero trong tệp. Khi nạp, bộ nạp hoặc hệ thống chuẩn bị vùng bộ nhớ với giá trị ban đầu theo hợp đồng. Trong định dạng ELF, một vùng như vậy thường được biểu diễn bằng section .bss và có thể thuộc một segment được nạp.

Tên **BSS** có nguồn gốc lịch sử và thường dùng trong tài liệu hệ thống. Không phải mọi định dạng hoặc nền tảng đều có một vùng mang đúng tên đó.

### 5.3. Vòng đời của dữ liệu tĩnh

Dữ liệu tĩnh thường tồn tại trong suốt thời gian module hoặc tiến trình sở hữu nó được nạp. Một biến tĩnh không tự biến mất chỉ vì hàm đã sử dụng nó kết thúc.

Điều này khác với biến cục bộ nằm trong stack frame. Tuy nhiên, một số runtime có thể nạp/dỡ module động, tạo vùng dữ liệu theo từng instance hoặc quản lý trạng thái theo vòng đời khác. Vì vậy, cần xác định **chủ sở hữu thực tế** và thời điểm giải phóng thay vì suy luận chỉ từ tên “static”.

### 5.4. Dữ liệu tĩnh dùng chung và an toàn đồng thời

Nhiều luồng trong cùng tiến trình thường nhìn thấy cùng dữ liệu tĩnh. Nếu nhiều luồng cùng ghi mà không có cơ chế đồng bộ phù hợp, có thể xảy ra race condition, mất cập nhật hoặc trạng thái không nhất quán.

Dữ liệu tĩnh không tự động an toàn khi truy cập đồng thời. Cần chọn cách bảo vệ như khóa, thao tác nguyên tử, phân vùng dữ liệu hoặc thiết kế bất biến tùy yêu cầu.

## 6. Stack: ngăn xếp của các lời gọi và trạng thái tạm

**Stack** là vùng nhớ được tổ chức theo nguyên tắc vào sau ra trước (LIFO) trong nhiều mô hình thực thi. Nó thường được dùng để hỗ trợ lời gọi hàm/thủ tục, lưu thông tin quay về và dữ liệu cục bộ gắn với một lần gọi.

Khi một hàm được gọi, môi trường có thể tạo hoặc thiết lập một **stack frame**. Khi hàm kết thúc, frame tương ứng được thu hồi theo quy ước gọi.

### 6.1. Stack frame có thể chứa gì?

Một stack frame có thể chứa:

- Địa chỉ hoặc thông tin để quay về sau lời gọi.
- Tham số được truyền qua stack theo quy ước gọi.
- Biến cục bộ hoặc giá trị tạm không được giữ trong thanh ghi.
- Thanh ghi cần lưu và khôi phục.
- Thông tin hỗ trợ gỡ lỗi, ngoại lệ hoặc quản lý runtime.

Không phải mọi tham số hay biến cục bộ đều nhất thiết nằm trên stack. Trình biên dịch có thể giữ giá trị trong thanh ghi, tối ưu bỏ biến, hoặc đặt dữ liệu ở vùng khác nếu ngữ nghĩa cho phép.

### 6.2. Ví dụ lời gọi lồng nhau

~~~text
main()
  |
  +-- gọi calculate()
          |
          +-- gọi normalize()
                  |
                  +-- kết thúc
          |
          +-- tiếp tục calculate()
  |
  +-- tiếp tục main()
~~~

Mỗi lần gọi đang hoạt động cần có trạng thái để quay về đúng vị trí. Có thể hình dung stack frame:

~~~text
        Các lần gọi đang hoạt động
        +------------------------+
        | Frame của normalize    |
        +------------------------+
        | Frame của calculate    |
        +------------------------+
        | Frame của main         |
        +------------------------+
        | Trạng thái ban đầu     |
        +------------------------+

        normalize kết thúc:
        bỏ frame normalize
        quay lại calculate

        calculate kết thúc:
        bỏ frame calculate
        quay lại main
~~~

Hình này thể hiện thứ tự logic, không khẳng định địa chỉ stack tăng hay giảm theo một hướng cụ thể.

### 6.3. Đệ quy và stack

Một hàm gọi lại chính nó tạo ra nhiều lần gọi đang hoạt động. Mỗi lần gọi thường cần trạng thái riêng, vì vậy stack có thể tăng theo độ sâu đệ quy.

Nếu độ sâu quá lớn hoặc mỗi frame sử dụng quá nhiều bộ nhớ, stack có thể vượt giới hạn và gây **stack overflow** hoặc lỗi truy cập vùng bảo vệ. Một số runtime có thể dùng cơ chế khác như heap-allocated frame, coroutine stack hoặc tối ưu tail call, nhưng không nên mặc định mọi lời gọi đệ quy đều không giới hạn.

### 6.4. Mỗi luồng thường có stack riêng

Trong tiến trình đa luồng, mỗi luồng cần duy trì chuỗi lời gọi và trạng thái thực thi riêng. Vì vậy, hệ thống thường cấp stack riêng cho từng luồng. Dữ liệu trên stack của một luồng thường không được luồng khác truy cập trực tiếp qua tên biến, nhưng vẫn có thể bị chia sẻ nếu chương trình cố ý truyền địa chỉ hoặc tham chiếu ra ngoài và quyền truy cập cho phép.

Một lỗi phổ biến là giữ tham chiếu tới dữ liệu thuộc frame đã kết thúc. Khi frame bị thu hồi, vùng nhớ đó có thể được tái sử dụng; việc tiếp tục truy cập có thể tạo lỗi use-after-return hoặc hành vi không hợp lệ theo mô hình của môi trường.

## 7. Heap: vùng cấp phát dữ liệu động

**Heap** là vùng hoặc tập hợp vùng bộ nhớ được dùng để cấp phát dữ liệu có kích thước hoặc vòng đời không gắn chặt với một stack frame cụ thể. Chương trình có thể yêu cầu cấp phát khi cần và giải phóng khi không còn sử dụng, hoặc để runtime tự quản lý vòng đời bằng cơ chế như garbage collection.

Ví dụ khái niệm:

~~~text
function createReport():
    report = allocateMemory(sizeForCurrentInput)
    fillReport(report)
    return report
~~~

Nếu dữ liệu báo cáo phải tồn tại sau khi hàm createReport kết thúc, nó cần được đặt trong vùng có vòng đời phù hợp. Heap là một cách phổ biến để đáp ứng nhu cầu đó.

### 7.1. Ai quản lý heap?

Heap có thể được quản lý bởi:

- Bộ cấp phát bộ nhớ của runtime hoặc thư viện nền tảng.
- Bộ quản lý heap của máy ảo.
- Bộ cấp phát tùy chỉnh của ứng dụng.
- Một allocator theo vùng (arena), pool hoặc slab dành cho nhóm đối tượng cụ thể.

Hệ điều hành thường cung cấp cơ chế để tiến trình nhận thêm vùng địa chỉ hoặc trang bộ nhớ. Nhưng **không phải mỗi lần cấp phát đối tượng đều tương ứng một lời gọi trực tiếp tới hệ điều hành**. Allocator có thể giữ sẵn các khối lớn rồi chia nhỏ cho nhiều yêu cầu.

### 7.2. Cấp phát và giải phóng

Trong mô hình quản lý thủ công, ứng dụng hoặc thành phần sở hữu phải bảo đảm:

1. Chỉ sử dụng vùng nhớ sau khi cấp phát thành công.
2. Không truy cập vượt phạm vi đã cấp.
3. Giải phóng đúng vùng và đúng một lần theo hợp đồng allocator.
4. Không tiếp tục dùng tham chiếu sau khi vùng đã được giải phóng.
5. Có chính sách khi cấp phát thất bại.

Trong runtime có garbage collector, bộ thu gom có thể thu hồi đối tượng không còn được xem là có thể truy cập theo quy tắc của runtime. Điều đó giảm một số lỗi giải phóng thủ công, nhưng không loại bỏ việc giữ tham chiếu ngoài ý muốn, tiêu thụ bộ nhớ quá mức hoặc quản lý tài nguyên ngoài heap như file handle và kết nối.

### 7.3. Heap không nhất thiết là một khối liên tục duy nhất

Trong cách hình dung đơn giản, heap thường được vẽ như một vùng liên tục. Thực tế allocator có thể dùng nhiều arena, vùng ánh xạ riêng, pool theo kích thước hoặc các vùng không liên tục. Bộ nhớ ảo cho phép các trang của một vùng logic không nhất thiết nằm liền nhau trong RAM vật lý.

Do đó, “heap” nên được hiểu là **khái niệm quản lý cấp phát động**, không nhất thiết là một đoạn vật lý duy nhất giữa data và stack.

### 7.4. Fragmentation

**Phân mảnh bộ nhớ (fragmentation)** xảy ra khi cách cấp phát và giải phóng tạo ra những khoảng trống khó tái sử dụng hiệu quả.

- **Phân mảnh ngoài:** tổng dung lượng trống có thể đủ nhưng bị chia thành nhiều khoảng nhỏ, không có khối liên tục phù hợp với yêu cầu.
- **Phân mảnh trong:** một khối được cấp phát lớn hơn nhu cầu thực tế do làm tròn kích thước hoặc quy tắc allocator.

Allocator có thể dùng pool, size class, arena hoặc gom vùng trống để giảm chi phí phân mảnh. Không có một chiến lược tốt nhất cho mọi kiểu tải; cần xét kích thước đối tượng, vòng đời và tính đồng thời.

## 8. Vùng ánh xạ: đưa tệp và tài nguyên vào không gian địa chỉ

**Vùng ánh xạ (mapped region)** là vùng địa chỉ ảo được liên kết với một nguồn nội dung hoặc một cơ chế cấp phát cụ thể. Nguồn đó có thể là tệp, thư viện dùng chung, bộ nhớ ẩn danh, bộ nhớ chia sẻ hoặc thiết bị được nền tảng hỗ trợ.

Khác với thao tác đọc tệp thông thường, **ánh xạ tệp vào bộ nhớ** cho phép chương trình truy cập nội dung thông qua địa chỉ trong không gian tiến trình. Hệ thống quản lý việc đưa các trang nội dung vào bộ nhớ khi cần theo cơ chế nền tảng.

### 8.1. Ánh xạ tệp

Một chương trình có thể ánh xạ một tệp dữ liệu lớn và truy cập từng phần như vùng bộ nhớ:

~~~text
Tệp dữ liệu trên lưu trữ
          |
          v
   Cơ chế ánh xạ tệp
          |
          v
Vùng địa chỉ ảo trong tiến trình
          |
          v
Đọc/ghi qua địa chỉ được ánh xạ
~~~

Lợi ích có thể gồm:

- Truy cập các vùng tệp theo vị trí mà không cần tự quản lý toàn bộ bộ đệm đọc/ghi.
- Chia sẻ nội dung chỉ đọc giữa nhiều tiến trình.
- Hỗ trợ truy cập dữ liệu lớn theo trang và theo nhu cầu.
- Có thể dùng ánh xạ chia sẻ để nhiều tiến trình trao đổi dữ liệu.

Tuy nhiên, ánh xạ tệp không làm mất đi các vấn đề về quyền, lỗi I/O, thay đổi tệp, đồng bộ dữ liệu và tính nhất quán. Ghi vào vùng ánh xạ không tự động bảo đảm dữ liệu đã được lưu bền vững ngay lập tức.

### 8.2. Thư viện dùng chung

Thư viện dùng chung thường được bộ nạp hoặc bộ liên kết động ánh xạ vào không gian địa chỉ của tiến trình. Mã thư viện có thể được chia sẻ giữa nhiều tiến trình, trong khi dữ liệu riêng hoặc trạng thái riêng của mỗi tiến trình được bố trí theo quy tắc tương ứng.

Một tiến trình có thể có nhiều vùng ánh xạ cho nhiều thư viện, module hoặc tài nguyên. Vị trí của chúng có thể thay đổi giữa các lần chạy do ASLR hoặc do cách nạp.

### 8.3. Bộ nhớ chia sẻ

Vùng bộ nhớ chia sẻ cho phép nhiều tiến trình cùng ánh xạ một vùng vật lý hoặc một đối tượng bộ nhớ chung. Đây là cách truyền dữ liệu nhanh giữa các tiến trình, nhưng cần đồng bộ để tránh race condition.

Việc cùng nhìn thấy một vùng nhớ không có nghĩa dữ liệu tự động nhất quán theo cách ứng dụng mong muốn. Các tiến trình vẫn cần giao thức đồng bộ như mutex liên tiến trình, semaphore, atomic operation hoặc cơ chế nền tảng tương ứng.

### 8.4. Vùng ánh xạ ẩn danh

Một vùng ánh xạ không gắn với tệp cụ thể có thể được dùng để cấp bộ nhớ, tạo vùng chia sẻ hoặc phục vụ allocator. Cơ chế này cho thấy heap và vùng ánh xạ có thể liên quan: allocator có thể lấy các vùng lớn từ hệ điều hành thông qua ánh xạ rồi chia nhỏ thành các khối heap.

Không nên xem heap và vùng ánh xạ là hai loại luôn tách rời. Chúng mô tả các khía cạnh khác nhau: heap nói về cách quản lý cấp phát; mapped region nói về cách vùng địa chỉ được tạo và liên kết với nguồn bộ nhớ.

## 9. Bộ nạp thiết lập các vùng bộ nhớ như thế nào?

Khi một chương trình được khởi chạy, bộ nạp và hệ điều hành có thể thực hiện nhiều công việc trước khi mã ứng dụng bắt đầu:

1. Nhận diện định dạng tạo tác và kiến trúc đích.
2. Xác định các vùng cần nạp hoặc ánh xạ.
3. Thiết lập vùng mã với quyền đọc/thực thi phù hợp.
4. Thiết lập dữ liệu có giá trị khởi tạo và vùng cần bắt đầu bằng 0.
5. Giải quyết thư viện hoặc phụ thuộc cần thiết theo cơ chế nạp.
6. Áp dụng tái định vị và chuẩn bị các tham chiếu nếu cần.
7. Tạo stack ban đầu và đưa tham số khởi chạy, môi trường hoặc thông tin cần thiết vào vị trí theo quy ước.
8. Thiết lập điểm bắt đầu thực thi và chuyển quyền điều khiển.

Không phải mọi nền tảng dùng một loader duy nhất hoặc thực hiện đúng thứ tự trên. Có hệ thống liên kết tĩnh phần lớn phụ thuộc; có hệ thống nạp module muộn; runtime máy ảo có thể tự nạp module và tạo heap riêng sau khi tiến trình đã bắt đầu.

### 9.1. Layout trong tệp không phải layout trong bộ nhớ

Tạo tác trên đĩa có thể gồm header, section, bảng ký hiệu, thông tin tái định vị và dữ liệu debug. Bộ nạp sử dụng một phần thông tin đó để tạo các vùng trong không gian địa chỉ. Một số section không cần nạp; một số vùng bộ nhớ cần tạo nhưng không chiếm cùng lượng byte trong tệp.

Vì vậy:

- Offset trong tệp không đồng nghĩa địa chỉ ảo.
- Kích thước tệp không bằng lượng bộ nhớ tiến trình sử dụng.
- Bảng debug hoặc ký hiệu có thể không được nạp vào vùng thực thi.
- Một vùng dữ liệu zero-initialized có thể chiếm bộ nhớ khi chạy mà không lưu toàn bộ byte zero trong tạo tác.

### 9.2. ASLR và vị trí nạp thay đổi

**ASLR (Address Space Layout Randomization)** là kỹ thuật ngẫu nhiên hóa một số vị trí trong không gian địa chỉ khi tiến trình hoặc module được nạp. Tùy nền tảng, các vùng như stack, thư viện và vùng ánh xạ có thể nhận vị trí khác nhau giữa các lần chạy.

ASLR làm cho việc đoán địa chỉ cố định khó hơn, góp phần giảm khả năng khai thác một số lỗi bộ nhớ. Nó không thay thế kiểm tra biên, quyền bộ nhớ, xác thực đầu vào hoặc các biện pháp bảo mật khác.

Do ASLR, chương trình không nên dựa vào địa chỉ tuyệt đối cố định trừ khi có hợp đồng đặc biệt. Bộ nạp và cơ chế tái định vị chịu trách nhiệm chuẩn bị các tham chiếu phù hợp.

## 10. Quyền bộ nhớ và vùng bảo vệ

Các trang hoặc vùng nhớ có thể được gắn quyền truy cập như:

- **Read:** được đọc.
- **Write:** được ghi.
- **Execute:** được thực thi như mã theo cơ chế của nền tảng.

Một vùng có thể có nhiều quyền cùng lúc, nhưng chính sách an toàn thường hạn chế những tổ hợp không cần thiết.

| Vùng ví dụ | Quyền thường gặp | Lý do |
| --- | --- | --- |
| Mã native | Đọc + thực thi | CPU cần đọc lệnh và thực thi; thông thường không cần ghi. |
| Hằng số | Chỉ đọc | Ngăn thay đổi dữ liệu cố định ngoài dự kiến. |
| Data/BSS | Đọc + ghi | Chứa trạng thái tĩnh có thể thay đổi. |
| Stack | Đọc + ghi, không thực thi trong cấu hình bảo vệ phổ biến | Lưu trạng thái gọi và dữ liệu tạm; giảm nguy cơ thực thi dữ liệu trên stack. |
| Heap | Đọc + ghi, không thực thi trong cấu hình phổ biến | Chứa dữ liệu động. |
| Vùng JIT | Quyền thay đổi theo giai đoạn tạo mã/thực thi | Runtime cần tạo mã động nhưng phải tuân thủ chính sách bảo vệ. |

Các quyền này chỉ là ví dụ phổ biến. Quyền chính xác phụ thuộc nền tảng, loại vùng và chính sách bảo vệ. Một truy cập không phù hợp có thể tạo page fault, exception hoặc tín hiệu lỗi; hệ điều hành có thể kết thúc tiến trình nếu không có cách xử lý hợp lệ.

### 10.1. Guard page

Hệ thống có thể đặt một **guard page** cạnh stack hoặc vùng cần bảo vệ. Nếu truy cập vượt qua ranh giới hợp lệ và chạm guard page, hệ thống phát hiện và báo lỗi thay vì âm thầm ghi vào vùng nhớ khác.

Guard page hỗ trợ phát hiện một số trường hợp stack overflow hoặc truy cập vượt vùng. Nó không thay thế việc kiểm tra giới hạn trong ứng dụng.

### 10.2. Bảo vệ giữa các tiến trình

Không gian địa chỉ riêng giúp ngăn một tiến trình đọc/ghi tùy tiện vùng nhớ của tiến trình khác. Việc truy cập chéo cần cơ chế đặc biệt và quyền phù hợp của hệ điều hành. Đây là một lớp cách ly quan trọng giữa các ứng dụng.

## 11. Vòng đời dữ liệu: stack, heap và dữ liệu tĩnh

Ba vùng thường được so sánh theo vòng đời:

| Đặc điểm | Dữ liệu tĩnh | Stack | Heap |
| --- | --- | --- | --- |
| **Thời điểm hình thành** | Khi module/tiến trình được nạp hoặc khởi tạo | Khi luồng và các lần gọi hoạt động | Khi ứng dụng/runtime yêu cầu cấp phát |
| **Vòng đời điển hình** | Theo module hoặc tiến trình | Theo lần gọi hoặc vùng stack của luồng | Theo quy tắc giải phóng hoặc thu gom |
| **Cách quản lý** | Loader/runtime và cơ chế dữ liệu tĩnh | Quy ước gọi và quản lý stack | Allocator, runtime hoặc garbage collector |
| **Truy cập đồng thời** | Thường được nhiều luồng cùng nhìn thấy | Mỗi luồng có stack riêng | Có thể được chia sẻ qua tham chiếu; cần đồng bộ nếu cùng sửa |
| **Lỗi điển hình** | Trạng thái toàn cục dùng chung không an toàn | Stack overflow, tham chiếu vượt vòng đời frame | Leak, use-after-free, double-free, fragmentation |

### 11.1. Ví dụ so sánh vòng đời

~~~text
static serviceCounter

function handleRequest():
    local requestId
    temporaryBuffer = allocateMemory(4096)
    ...
    releaseMemory(temporaryBuffer)
~~~

- serviceCounter là ví dụ dữ liệu tĩnh: tồn tại theo vòng đời vùng dữ liệu của module/tiến trình.
- requestId có thể nằm trong stack frame của lần gọi nếu không bị tối ưu hoặc đặt ở nơi khác.
- temporaryBuffer là dữ liệu cấp phát động; vòng đời phụ thuộc thao tác giải phóng hoặc cơ chế runtime quản lý.

Đây là phân loại theo ý nghĩa và vòng đời, không khẳng định mọi biến có tên như trên luôn nằm chính xác ở vùng vật lý nào. Trình biên dịch, runtime và tối ưu hóa có thể thay đổi cách lưu trữ miễn là bảo toàn hành vi theo hợp đồng.

### 11.2. Dữ liệu có thể di chuyển

Một số garbage collector có thể di chuyển đối tượng trong heap để giảm phân mảnh hoặc tối ưu quản lý. Khi đó, runtime phải cập nhật các tham chiếu mà nó quản lý theo quy tắc của môi trường. Một số vùng hoặc đối tượng có thể được ghim (pin) để địa chỉ không thay đổi trong khoảng thời gian cần thiết.

Điều này cho thấy **heap không nhất thiết là tập hợp đối tượng có địa chỉ bất biến**. Nếu một giao diện yêu cầu địa chỉ ổn định, runtime cần có cơ chế bảo đảm rõ ràng.

## 12. Bố trí bộ nhớ trong runtime máy ảo

Runtime của máy ảo thường có một lớp quản lý bộ nhớ riêng nằm bên trong không gian địa chỉ của tiến trình chủ. Vì vậy, có thể có hai tầng bố trí:

1. **Không gian địa chỉ của tiến trình chủ:** vùng mã của máy ảo, stack của các luồng native, heap native, thư viện và vùng ánh xạ.
2. **Không gian quản lý của máy ảo:** heap đối tượng, stack hoặc frame ảo, metadata kiểu, bảng module, mã JIT và vùng runtime nội bộ.

~~~text
       Không gian địa chỉ tiến trình chủ
       +----------------------------------+
       | Mã máy của VM / runtime          |
       | Stack của các luồng native       |
       | Heap và vùng ánh xạ native       |
       |                                  |
       |   Bộ máy thực thi ảo             |
       |   +--------------------------+   |
       |   | Heap đối tượng ảo        |   |
       |   | Frame/stack ảo           |   |
       |   | Metadata kiểu/module     |   |
       |   | Vùng mã JIT (nếu có)     |   |
       |   +--------------------------+   |
       +----------------------------------+
~~~

Đây là sơ đồ khái niệm; một số VM dùng native stack cho một phần frame, một số quản lý stack ảo riêng, và cách bố trí có thể thay đổi theo phiên bản hoặc cấu hình.

Một đối tượng trong heap của VM không nhất thiết tương ứng một vùng cấp phát trực tiếp từ hệ điều hành. VM có thể lấy các vùng lớn từ hệ điều hành rồi quản lý đối tượng bên trong. Khi garbage collector chạy, nó có thể đánh dấu, di chuyển hoặc thu hồi đối tượng theo chiến lược của VM.

## 13. Các lỗi thường gặp liên quan tới bố trí bộ nhớ

| Lỗi | Ý nghĩa | Hậu quả có thể có |
| --- | --- | --- |
| **Stack overflow** | Stack vượt giới hạn hoặc không thể mở rộng | Tiến trình/luồng bị lỗi hoặc kết thúc. |
| **Heap exhaustion** | Không còn khả năng cấp phát theo yêu cầu | Lỗi cấp phát, garbage collection kéo dài hoặc tiến trình thiếu bộ nhớ. |
| **Memory leak** | Bộ nhớ không còn cần thiết nhưng vẫn bị giữ hoặc không được thu hồi | Mức dùng bộ nhớ tăng dần theo thời gian. |
| **Use-after-free** | Truy cập vùng heap sau khi đã giải phóng | Dữ liệu sai, hỏng cấu trúc hoặc lỗi bảo mật. |
| **Double-free** | Giải phóng cùng vùng nhiều lần trong mô hình quản lý thủ công | Hỏng allocator hoặc gây lỗi nghiêm trọng. |
| **Out-of-bounds access** | Đọc/ghi ngoài phạm vi vùng đã cấp | Gây hỏng dữ liệu khác hoặc lỗi bảo vệ. |
| **Dangling reference** | Tham chiếu còn tồn tại nhưng đối tượng/vùng nhớ đã hết vòng đời | Truy cập dữ liệu không hợp lệ. |
| **Data race** | Nhiều luồng truy cập chung mà thiếu đồng bộ cần thiết | Kết quả không nhất quán hoặc hành vi không được bảo đảm. |
| **Fragmentation** | Bộ nhớ trống bị chia nhỏ hoặc cấp phát lãng phí | Không cấp phát được khối cần thiết dù tổng vùng trống đáng kể. |
| **Permission violation** | Truy cập không đúng quyền trang | Page fault, exception hoặc tiến trình bị dừng. |

Không phải mọi lỗi bộ nhớ đều biểu hiện ngay tại thao tác gây lỗi. Một lần ghi sai có thể làm hỏng dữ liệu, còn lỗi chỉ xuất hiện về sau khi allocator, runtime hoặc một luồng khác sử dụng dữ liệu đã bị hỏng.

## 14. Quan sát và chẩn đoán bộ nhớ

Để hiểu mức dùng bộ nhớ, cần phân biệt một số chỉ số:

- **Virtual size/address space:** phạm vi địa chỉ ảo mà tiến trình đã dùng hoặc dành trước.
- **Resident set/RSS:** lượng trang hiện đang cư trú trong RAM theo cách đo của hệ điều hành.
- **Committed/reserved memory:** thuật ngữ và ý nghĩa tùy nền tảng; có thể phản ánh bộ nhớ đã cam kết hoặc vùng địa chỉ đã dành.
- **Heap usage:** lượng bộ nhớ allocator hoặc runtime ghi nhận là đang sử dụng.
- **Stack usage:** mức sử dụng stack của từng luồng hoặc tổng hợp theo công cụ.
- **Mapped files:** các vùng tệp và thư viện được ánh xạ vào không gian địa chỉ.

Không nên cộng các chỉ số từ những công cụ khác nhau nếu chúng đo phạm vi chồng lấp hoặc dùng định nghĩa khác nhau. Ví dụ, vùng heap có thể nằm trong các trang được tính vào RSS; cộng heap usage với RSS sẽ đếm trùng một phần.

### 14.1. Cách tiếp cận khi bộ nhớ tăng bất thường

1. Xác định chỉ số đang tăng: RSS, virtual size, heap usage, số luồng hay số vùng ánh xạ.
2. Quan sát xu hướng theo thời gian và theo tải, không chỉ một ảnh chụp tức thời.
3. Kiểm tra đối tượng hoặc vùng nào được giữ lại lâu hơn dự kiến.
4. Phân biệt leak thật với cache, pool hoặc allocator giữ vùng trống để tái sử dụng.
5. Kiểm tra stack theo từng luồng, độ sâu gọi và kích thước frame.
6. Xem số lượng và kích thước vùng ánh xạ, thư viện, tệp ánh xạ.
7. Dùng profiler, heap snapshot, công cụ phân tích dump hoặc bộ đếm hệ thống phù hợp với runtime.

Một allocator có thể giữ lại trang đã cấp từ hệ điều hành dù ứng dụng đã giải phóng các khối con. Do đó, **RSS không giảm ngay không đủ để kết luận có memory leak**. Cần xem trạng thái cấp phát và khả năng tái sử dụng của allocator.

## 15. Ví dụ tổng hợp: một dịch vụ xử lý yêu cầu

Giả sử một dịch vụ máy chủ nhận yêu cầu, tạo dữ liệu tạm, truy vấn thư viện và lưu kết quả. Một cách phân loại có thể là:

| Thành phần | Vùng có thể liên quan | Lý do |
| --- | --- | --- |
| Lệnh xử lý yêu cầu | Vùng mã của chương trình và thư viện | Chứa mã được thực thi. |
| Bảng cấu hình cố định | Dữ liệu chỉ đọc hoặc dữ liệu tĩnh | Được dùng trong suốt vòng đời module. |
| Bộ đếm tổng số yêu cầu | Dữ liệu tĩnh hoặc vùng quản lý dùng chung | Nhiều lần xử lý có thể cập nhật cùng trạng thái. |
| Tham số và biến tạm của một lần xử lý | Stack frame, thanh ghi hoặc vùng khác theo tối ưu hóa | Gắn với lần gọi hoặc tác vụ. |
| Nội dung yêu cầu lớn | Heap hoặc vùng buffer/pool | Kích thước và vòng đời thay đổi theo yêu cầu. |
| Thư viện xử lý | Vùng ánh xạ của module/thư viện | Được nạp và có thể dùng chung mã. |
| Tệp dữ liệu lớn | Có thể đọc bằng I/O thông thường hoặc ánh xạ tệp | Tùy yêu cầu truy cập và bộ nhớ. |
| Stack của worker | Stack riêng của từng luồng | Lưu trạng thái gọi cho worker. |

Luồng xử lý:

~~~text
Worker nhận yêu cầu
       |
       v
Stack frame cho lời gọi xử lý
       |
       +---- đọc cấu hình tĩnh
       |
       +---- cấp buffer trên heap/pool
       |
       +---- gọi mã thư viện đã nạp/ánh xạ
       |
       +---- truy cập dữ liệu qua I/O hoặc mapping
       |
       v
Ghi kết quả và giải phóng buffer
       |
       v
Lời gọi kết thúc, stack frame được thu hồi
~~~

Khi yêu cầu hoàn tất, stack frame của lần gọi có thể được thu hồi. Buffer heap cần được giải phóng hoặc trở thành đối tượng có thể thu gom. Dữ liệu tĩnh tiếp tục tồn tại. Mã thư viện và vùng ánh xạ có thể vẫn được giữ vì các worker khác còn sử dụng.

Ví dụ này giúp thấy rằng các vùng bộ nhớ có **vòng đời khác nhau**, dù cùng phục vụ một yêu cầu nghiệp vụ.

## 16. Các nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Stack luôn ở địa chỉ thấp và heap luôn ở địa chỉ cao.”**  
Hướng phát triển và vị trí vùng phụ thuộc kiến trúc, hệ điều hành và runtime. Sơ đồ chỉ mang tính minh họa.

**Nhầm lẫn 2 — “Heap là một vùng RAM liên tục duy nhất.”**  
Allocator có thể quản lý nhiều arena, pool hoặc vùng ánh xạ không liên tục; heap là khái niệm cấp phát động.

**Nhầm lẫn 3 — “Mọi biến cục bộ đều nằm trên stack.”**  
Trình biên dịch có thể dùng thanh ghi, tối ưu bỏ biến hoặc đặt dữ liệu ở vùng khác nếu hành vi vẫn đúng theo hợp đồng.

**Nhầm lẫn 4 — “Dữ liệu tĩnh là dữ liệu chỉ đọc.”**  
Dữ liệu tĩnh có thể thay đổi. Chỉ một số hằng số hoặc vùng được bảo vệ mới thường đặt ở vùng chỉ đọc.

**Nhầm lẫn 5 — “Mỗi lần cấp phát heap đều gọi hệ điều hành.”**  
Allocator thường giữ vùng lớn rồi chia nhỏ; một lần cấp phát đối tượng có thể chỉ được xử lý nội bộ.

**Nhầm lẫn 6 — “Bộ nhớ ảo là RAM thật.”**  
Địa chỉ ảo được ánh xạ qua cơ chế quản lý bộ nhớ. Không gian địa chỉ nhìn thấy không đồng nghĩa toàn bộ trang đang nằm trong RAM.

**Nhầm lẫn 7 — “Vùng ánh xạ và heap là hai vùng không liên quan.”**  
Allocator có thể dùng vùng ánh xạ để lấy bộ nhớ cho heap; chúng mô tả hai góc nhìn khác nhau.

**Nhầm lẫn 8 — “Mỗi tiến trình có một stack duy nhất.”**  
Tiến trình đa luồng thường có stack riêng cho từng luồng.

**Nhầm lẫn 9 — “Garbage collector loại bỏ mọi lỗi quản lý tài nguyên.”**  
GC quản lý vòng đời đối tượng theo quy tắc runtime nhưng không tự đóng mọi file, socket, handle hoặc loại bỏ tham chiếu được giữ ngoài ý muốn.

**Nhầm lẫn 10 — “Layout luôn cố định giữa các lần chạy.”**  
ASLR, nạp thư viện động và cách cấp phát có thể làm vị trí vùng thay đổi.

## 17. Tự kiểm tra kiến thức

### Tình huống A: dữ liệu sống lâu hơn lời gọi

Một hàm tạo một cấu trúc dữ liệu cần được sử dụng sau khi hàm kết thúc. Vì sao không nên mặc định đặt toàn bộ cấu trúc trong stack frame của hàm?

**Gợi ý:** stack frame thường được thu hồi khi hàm kết thúc. Dữ liệu cần sống lâu hơn phải có vùng lưu trữ và chủ sở hữu với vòng đời phù hợp, chẳng hạn heap hoặc vùng quản lý khác.

### Tình huống B: hai luồng cùng cập nhật biến

Hai worker cùng cập nhật một bộ đếm dùng chung của dịch vụ. Biến này nằm trong vùng dữ liệu tĩnh. Chỉ vị trí lưu trữ đó có bảo đảm thao tác cập nhật an toàn không?

**Gợi ý:** không. Dữ liệu tĩnh có thể được chia sẻ; cần đồng bộ hoặc thao tác nguyên tử theo hợp đồng.

### Tình huống C: RSS không giảm

Ứng dụng giải phóng nhiều đối tượng nhưng RSS vẫn giữ ở mức cao. Có thể kết luận ứng dụng bị leak không?

**Gợi ý:** chưa thể. Allocator có thể giữ trang để tái sử dụng. Cần xem heap snapshot, thống kê cấp phát và xu hướng theo thời gian.

### Tình huống D: dùng chung thư viện

Hai tiến trình nạp cùng một thư viện. Có thể hệ thống chỉ giữ một bản trang mã vật lý nhưng ánh xạ vào cả hai không gian địa chỉ không?

**Gợi ý:** có thể, nếu các trang mã phù hợp để chia sẻ và có quyền chỉ đọc/thực thi. Mỗi tiến trình vẫn có ánh xạ và dữ liệu riêng theo cơ chế của hệ thống.

### Tình huống E: runtime máy ảo

Một đối tượng nằm trong heap của máy ảo. Nó có nhất thiết tương ứng một vùng cấp phát trực tiếp từ hệ điều hành không?

**Gợi ý:** không. VM thường lấy vùng lớn từ hệ điều hành rồi quản lý nhiều đối tượng bên trong.

### Tình huống F: địa chỉ thay đổi

Địa chỉ của một thư viện khác nhau giữa hai lần chạy. Đây có nhất thiết là lỗi nạp không?

**Gợi ý:** không. ASLR và cơ chế nạp động có thể làm vị trí thay đổi; tham chiếu cần được giải quyết theo cơ chế phù hợp.

## 18. Ghi nhớ cốt lõi

Không gian bộ nhớ của một chương trình thường được tổ chức thành các vùng có **mục đích, quyền truy cập và vòng đời khác nhau**:

- **Vùng mã** chứa lệnh thực thi, thường được bảo vệ khỏi ghi ngoài ý muốn.
- **Dữ liệu tĩnh** giữ trạng thái có vòng đời dài; có thể gồm dữ liệu chỉ đọc, dữ liệu đã khởi tạo và BSS.
- **Stack** hỗ trợ lời gọi, stack frame và trạng thái tạm; mỗi luồng thường có stack riêng.
- **Heap** phục vụ cấp phát động; allocator hoặc runtime quản lý việc cấp phát, tái sử dụng và thu hồi.
- **Vùng ánh xạ** liên kết địa chỉ ảo với tệp, thư viện, bộ nhớ chia sẻ hoặc vùng ẩn danh.

Các vùng này nằm trong một không gian địa chỉ do hệ thống và runtime phối hợp quản lý. Layout cụ thể không cố định: loader, quyền trang, ASLR, thư viện động, allocator và mô hình máy ảo đều có thể ảnh hưởng vị trí và vòng đời.

Hiểu sự khác nhau giữa code, dữ liệu tĩnh, stack, heap và vùng ánh xạ giúp giải thích cách chương trình sử dụng bộ nhớ, vì sao các lỗi quản lý bộ nhớ xảy ra và cách quan sát tài nguyên lúc chạy. Đây là kiến thức nền tảng về **runtime của chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
