# Thiết lập không gian địa chỉ, ngăn xếp ban đầu và vùng dữ liệu

Trước khi logic chính của một chương trình có thể hoạt động, môi trường thực thi phải chuẩn bị **nơi chương trình được phép truy cập**, **vị trí lưu dữ liệu trong bộ nhớ** và **trạng thái ban đầu để bắt đầu thực hiện**. Công việc này thuộc giai đoạn khởi động (*startup*) của một lần chạy.

Một chương trình không tự nhiên có sẵn ngăn xếp hợp lệ, dữ liệu toàn cục đã được khởi tạo hay các vùng mã được đặt đúng địa chỉ. Những điều kiện đó phải được thiết lập bởi một hoặc nhiều thành phần như bộ nạp của hệ điều hành, firmware, bootloader, mã khởi động, bộ liên kết động và bộ runtime.

Trong phạm vi **RUNTIME_FUNDAMENTALS**, nội dung này nói về runtime của chương trình và phần mềm nói chung, **độc lập với một ngôn ngữ lập trình cụ thể**. Tên vùng nhớ, thứ tự khởi tạo và cách phân công trách nhiệm thay đổi theo kiến trúc, hệ điều hành, ABI và công cụ xây dựng; các nguyên tắc về địa chỉ, dữ liệu và ngăn xếp vẫn có thể được hiểu ở mức tổng quát.

## 1. Startup là gì và vì sao cần chuẩn bị bộ nhớ?

**Startup** là chuỗi hoạt động đưa môi trường từ trạng thái chưa sẵn sàng đến trạng thái chương trình có thể bắt đầu thực hiện logic của nó. Tùy nền tảng, chuỗi này có thể bắt đầu từ reset của phần cứng, từ bootloader, từ bộ nạp của hệ điều hành hoặc từ một bộ thực thi đã hoạt động.

Có thể hình dung các việc chính:

1. Xác định tạo tác và cách nạp phù hợp.
2. Bố trí mã và dữ liệu vào các vùng địa chỉ thích hợp.
3. Thiết lập không gian địa chỉ hoặc bản đồ bộ nhớ mà chương trình sử dụng.
4. Chuẩn bị dữ liệu ban đầu, ngăn xếp và các trạng thái nền tảng.
5. Hoàn tất các bước khởi tạo phụ thuộc, rồi chuyển quyền điều khiển đến điểm vào của chương trình.

~~~text
Yêu cầu khởi chạy / reset phần cứng
                │
                ▼
       Loader / firmware / bootloader
                │
                ▼
     Bố trí mã, dữ liệu và bộ nhớ
                │
                ▼
     Thiết lập stack và trạng thái nền
                │
                ▼
      Khởi tạo runtime cần thiết
                │
                ▼
        Điểm vào chương trình
                │
                ▼
         Logic ứng dụng hoạt động
~~~

Sơ đồ là luồng khái niệm. Trong hệ thống có hệ điều hành, một số việc do nhân hệ điều hành và bộ nạp thực hiện trước khi mã khởi động của ứng dụng được gọi. Trên thiết bị bare-metal, firmware hoặc chính mã khởi động của chương trình đảm nhiệm nhiều bước hơn. Không phải nền tảng nào cũng có một thành phần riêng cho từng ô.

Nếu bỏ qua bước chuẩn bị phù hợp, chương trình có thể đọc dữ liệu chưa được khởi tạo, ghi nhầm địa chỉ, dùng ngăn xếp chưa hợp lệ hoặc thực thi mã từ vùng nhớ không đúng. Những lỗi này thường xảy ra rất sớm, trước khi người dùng nhìn thấy chức năng chính của phần mềm.

## 2. Không gian địa chỉ và bản đồ bộ nhớ

### 2.1. Địa chỉ là cách xác định vị trí

**Địa chỉ bộ nhớ** là giá trị dùng để xác định một vị trí hoặc vùng trong không gian mà bộ xử lý hay chương trình có thể tham chiếu. Một lệnh đọc dữ liệu từ địa chỉ cần được diễn giải theo quy tắc của nền tảng: địa chỉ đó thuộc không gian nào, có được ánh xạ hay không, và chương trình có quyền truy cập không.

**Không gian địa chỉ** (*address space*) là tập hợp các địa chỉ mà một chủ thể thực thi có thể sử dụng theo một mô hình nhất định. Cần phân biệt:

- **Không gian địa chỉ ảo** (*virtual address space*): góc nhìn địa chỉ mà một tiến trình hoặc môi trường thực thi thấy được. Hệ thống có thể ánh xạ các địa chỉ này đến những trang bộ nhớ vật lý khác nhau.
- **Địa chỉ vật lý** (*physical address*): địa chỉ dùng để truy cập vị trí trong bộ nhớ hoặc thiết bị ở mức phần cứng.
- **Không gian địa chỉ của thiết bị**: một số thiết bị có vùng địa chỉ riêng hoặc vùng thanh ghi được ánh xạ vào không gian địa chỉ mà CPU truy cập.

Trong hệ điều hành có MMU, chương trình thông thường làm việc với địa chỉ ảo; phần cứng quản lý bộ nhớ và nhân hệ điều hành phối hợp ánh xạ chúng đến bộ nhớ vật lý. Trong hệ thống bare-metal đơn giản, mã có thể truy cập địa chỉ vật lý trực tiếp hoặc sử dụng bản đồ đã cấu hình. Không nên giả định mọi chương trình đều có một không gian địa chỉ ảo riêng.

~~~text
Tiến trình A nhìn thấy                 Phần cứng / bộ nhớ

Địa chỉ ảo A: 0x1000 ─┐
                     ├── MMU + bảng trang ──► Khung vật lý P
Địa chỉ ảo B: 0x2000 ─┘

Địa chỉ ảo C: 0x3000 ───── MMU + bảng trang ─► Khung vật lý Q

Tiến trình B có thể dùng địa chỉ ảo 0x1000
nhưng được ánh xạ đến khung vật lý khác.
~~~

Hình minh họa cho thấy cùng một giá trị địa chỉ ảo có thể có ý nghĩa khác nhau trong các không gian địa chỉ khác nhau. Việc ánh xạ cụ thể phụ thuộc bảng trang và chính sách hệ thống.

### 2.2. Không gian địa chỉ của tiến trình

Trong hệ điều hành đa nhiệm, mỗi tiến trình thường có một **không gian địa chỉ ảo riêng**. Nhờ vậy, hai tiến trình có thể cùng dùng địa chỉ ảo giống nhau mà không trực tiếp ghi đè bộ nhớ của nhau. Hệ điều hành và MMU kiểm soát ánh xạ, quyền đọc/ghi/thực thi và sự chia sẻ có chủ đích.

Một bản đồ khái niệm của tiến trình có thể gồm:

~~~text
Địa chỉ ảo cao
┌────────────────────────────────────────────┐
│ Vùng ánh xạ: thư viện, tệp, vùng chia sẻ   │
├────────────────────────────────────────────┤
│ Stack của luồng                             │
│ Khung gọi hàm, dữ liệu cục bộ, giá trị tạm │
│ (có thể phát triển về phía địa chỉ thấp)   │
├────────────────────────────────────────────┤
│ Vùng trống / vùng chưa ánh xạ               │
├────────────────────────────────────────────┤
│ Heap                                        │
│ Cấp phát động (hướng phát triển tùy hệ thống)│
├────────────────────────────────────────────┤
│ BSS: dữ liệu toàn cục/tĩnh cần zero         │
├────────────────────────────────────────────┤
│ DATA: dữ liệu toàn cục/tĩnh có giá trị đầu  │
├────────────────────────────────────────────┤
│ RODATA: hằng số và dữ liệu chỉ đọc          │
├────────────────────────────────────────────┤
│ TEXT/CODE: chỉ thị thực thi                 │
└────────────────────────────────────────────┘
Địa chỉ ảo thấp
~~~

Đây là **sơ đồ minh họa phổ biến**, không phải bố cục cố định. Vị trí, thứ tự, hướng phát triển và cách tách vùng thay đổi theo hệ điều hành, kiến trúc, trình liên kết, cách nạp và chính sách bảo mật. ASLR có thể làm địa chỉ cơ sở thay đổi giữa các lần chạy. Một số vùng có thể được ánh xạ ở vị trí khác hoặc không tồn tại trong một chương trình cụ thể.

Không gian địa chỉ cũng không đồng nghĩa với lượng RAM đang được sử dụng. Một vùng địa chỉ ảo có thể chưa được ánh xạ vào RAM, được ánh xạ theo nhu cầu, trỏ đến tệp, dùng chung giữa tiến trình hoặc được hỗ trợ bởi bộ nhớ hoán đổi tùy hệ thống.

### 2.3. Bản đồ bộ nhớ trong hệ thống bare-metal

Trên hệ thống bare-metal, phần mềm thường làm việc với **bản đồ bộ nhớ của toàn thiết bị** (*memory map*). Bản đồ này có thể bao gồm:

- ROM hoặc Flash chứa mã chương trình và dữ liệu cố định.
- RAM chứa dữ liệu có thể thay đổi, stack và heap nếu hệ thống sử dụng.
- Vùng thanh ghi của thiết bị ngoại vi, chẳng hạn bộ hẹn giờ hoặc bộ điều khiển giao tiếp.
- Vùng nhớ dành riêng cho firmware, bootloader, DMA hoặc phần cứng đặc biệt.

~~~text
Bản đồ địa chỉ thiết bị (minh họa)

Địa chỉ cao
┌──────────────────────────────┐
│ Thanh ghi ngoại vi           │  Đọc/ghi thiết bị
├──────────────────────────────┤
│ RAM                          │  Stack, heap, dữ liệu
│                              │
├──────────────────────────────┤
│ RAM dành riêng / vùng DMA    │  Tùy thiết kế
├──────────────────────────────┤
│ Flash / ROM                  │  Mã và dữ liệu khởi tạo
└──────────────────────────────┘
Địa chỉ thấp
~~~

Các vùng thực tế không nhất thiết liền nhau và thứ tự có thể khác. Việc dùng sai địa chỉ ngoại vi có thể làm thiết bị hoạt động sai; ghi nhầm vùng ROM hoặc vùng dành riêng cũng có thể gây lỗi. Bản đồ thường được quy định bởi tài liệu phần cứng và cấu hình liên kết.

### 2.4. Quyền của từng vùng địa chỉ

Một vùng nhớ không chỉ có vị trí mà còn có **thuộc tính truy cập**:

| Thuộc tính | Ý nghĩa |
|---|---|
| Read (đọc) | Cho phép lấy dữ liệu từ vùng nhớ. |
| Write (ghi) | Cho phép thay đổi nội dung vùng nhớ. |
| Execute (thực thi) | Cho phép CPU lấy chỉ thị từ vùng nhớ để thực hiện. |
| User / privileged | Xác định mức đặc quyền được phép truy cập, nếu nền tảng hỗ trợ. |

Mã chương trình thường được đặt trong vùng có quyền đọc và thực thi; dữ liệu có thể ghi thường nằm trong vùng đọc/ghi và không cần quyền thực thi. Dữ liệu hằng số có thể được bảo vệ chỉ đọc. Đây là một phần của nguyên tắc **W^X**: hạn chế việc một vùng vừa ghi được vừa thực thi được khi không cần thiết.

Các quyền trên có thể được thực hiện bằng MMU, MPU hoặc cơ chế phần cứng khác. Một số hệ thống đơn giản không có bảo vệ vùng nhớ ở mức tương đương. Không nên suy ra rằng một sơ đồ có vùng TEXT và DATA thì nền tảng chắc chắn có cơ chế cách ly mạnh.

## 3. Những vùng dữ liệu thường gặp

Tên vùng có thể khác nhau giữa công cụ và định dạng, nhưng các vai trò sau thường xuất hiện.

### 3.1. Vùng mã thực thi (text/code)

**Text segment** hoặc **code region** chứa chỉ thị mà bộ xử lý hoặc bộ thực thi cần thực hiện. Với tạo tác native, nội dung này thường được nạp hoặc ánh xạ từ tệp thực thi vào vùng địa chỉ có quyền phù hợp. Với hệ thống bare-metal, mã có thể được thực hiện trực tiếp từ Flash/ROM hoặc được sao chép sang RAM nếu nền tảng yêu cầu.

Mã lệnh thường không cần bị thay đổi trong lúc chương trình hoạt động, nên môi trường có thể đặt quyền đọc/thực thi và hạn chế ghi. Tuy nhiên, một số hệ thống sinh mã động, nạp module hoặc cập nhật mã có cơ chế riêng để cấp quyền phù hợp.

### 3.2. Vùng dữ liệu chỉ đọc (read-only data)

**RODATA** thường chứa hằng số, chuỗi cố định, bảng tra cứu hoặc dữ liệu không cần thay đổi. Vùng này có thể nằm cùng tệp với mã hoặc trong phân đoạn riêng, rồi được nạp/ánh xạ với quyền chỉ đọc.

Tên RODATA là quy ước phổ biến, không phải yêu cầu mọi định dạng đều phải có phân đoạn mang đúng tên đó. Quan trọng là vai trò dữ liệu và quyền truy cập được thiết lập phù hợp.

### 3.3. Vùng dữ liệu đã khởi tạo (initialized data)

**DATA** thường chứa các biến toàn cục hoặc dữ liệu tồn tại trong suốt vòng đời chương trình và có giá trị ban đầu khác zero. Ví dụ:

~~~text
giá_trị_mặc_định = 25
trạng_thái_ban_đầu = 1
~~~

Ở tạo tác native, giá trị ban đầu có thể được lưu trong ảnh chương trình. Khi chạy, bộ nạp hoặc mã khởi động bảo đảm vùng dữ liệu trong RAM có các giá trị tương ứng. Trên bare-metal, một cách triển khai thường gặp là **sao chép dữ liệu khởi tạo từ Flash/ROM sang RAM** trước khi vào logic chính.

Không phải mọi nền tảng đều phải sao chép. Một số dữ liệu có thể được ánh xạ trực tiếp từ ảnh tệp, nằm trong vùng nhớ không đổi hoặc được khởi tạo bởi cơ chế khác.

### 3.4. Vùng dữ liệu zero (BSS)

**BSS** thường biểu diễn vùng dành cho dữ liệu toàn cục hoặc dữ liệu có thời gian sống tĩnh mà giá trị ban đầu là zero hoặc không cần lưu giá trị khởi tạo tường minh trong tệp. Khi chương trình bắt đầu theo quy ước thông dụng, vùng này được bảo đảm có giá trị zero.

~~~text
DATA image:  [các byte khởi tạo thực sự được lưu trong tạo tác]
BSS image:   [chỉ lưu thông tin về kích thước/vùng cần cấp]

Sau khởi tạo:
DATA trong RAM: giữ các giá trị ban đầu
BSS trong RAM:  mọi byte được đặt về 0
~~~

Trong nhiều định dạng, BSS có thể chiếm chỗ trong **bộ nhớ khi chạy** mà không chiếm số byte tương ứng trong phần nội dung tệp. Vì vậy, kích thước tệp thực thi không nhất thiết bằng lượng bộ nhớ mà tiến trình cần sau khi khởi động.

Tên BSS có nguồn gốc lịch sử và có thể không xuất hiện như một vùng riêng trong mọi nền tảng. Điều quan trọng là hợp đồng khởi tạo dữ liệu zero phải được thực hiện trước khi chương trình dựa vào các giá trị đó.

### 3.5. Heap: vùng cấp phát động

**Heap** là vùng hoặc cơ chế bộ nhớ phục vụ các yêu cầu cấp phát trong lúc chương trình hoạt động. Đối tượng được tạo khi chạy có thể tồn tại lâu hơn một lần gọi hàm hoặc được chia sẻ giữa các thành phần.

Một heap manager hoặc bộ cấp phát (*allocator*) có thể:

- Tìm vùng trống phù hợp với yêu cầu.
- Cấp phát một khối nhớ và theo dõi kích thước/trạng thái.
- Thu hồi khối khi không còn cần.
- Tái sử dụng hoặc gộp các vùng trống để giảm phân mảnh.

Heap không nhất thiết là một vùng duy nhất, cũng không bắt buộc phải tăng theo một hướng địa chỉ cố định. Bộ cấp phát có thể yêu cầu thêm trang từ hệ điều hành, dùng pool tĩnh, vùng nhớ riêng hoặc nhiều arena.

### 3.6. Stack: vùng cho lời gọi và dữ liệu tạm

**Stack** thường hỗ trợ việc gọi hàm, lưu địa chỉ quay về, dữ liệu cục bộ, tham số, thanh ghi cần bảo toàn và thông tin điều khiển. Mỗi lần gọi có thể tạo một **khung stack** (*stack frame*); khi lời gọi kết thúc, khung tương ứng được thu hồi theo quy ước gọi.

~~~text
Luồng gọi hàm minh họa

main()
  └─ xử_lý()
       └─ đọc_dữ_liệu()

Stack đang hoạt động (đỉnh ở trên, minh họa):
┌─────────────────────────────┐
│ Frame của đọc_dữ_liệu()     │
├─────────────────────────────┤
│ Frame của xử_lý()           │
├─────────────────────────────┤
│ Frame của main()            │
└─────────────────────────────┘

Khi đọc_dữ_liệu() trả về, frame của nó
không còn là frame đang hoạt động.
~~~

Stack thường có giới hạn kích thước. Gọi đệ quy quá sâu, tạo vùng cục bộ quá lớn hoặc dùng nhiều luồng với stack lớn có thể gây **stack overflow**. Trong hệ điều hành, mỗi luồng thường có stack riêng; trong bare-metal, chương trình hoặc RTOS cần bố trí stack cho các luồng/tác vụ tương ứng.

### 3.7. Thread-local storage và các vùng ánh xạ khác

Ngoài các vùng quen thuộc, hệ thống có thể có:

- **Thread-local storage (TLS):** dữ liệu riêng cho từng luồng, dù cùng một biến logic được nhiều luồng sử dụng.
- **Memory-mapped files:** nội dung tệp được ánh xạ vào không gian địa chỉ.
- **Shared memory:** vùng được nhiều tiến trình cùng ánh xạ để trao đổi dữ liệu.
- **Vùng dành cho thư viện/module:** mã và dữ liệu của thành phần được nạp động.
- **Guard pages:** trang bảo vệ đặt cạnh stack hoặc vùng khác để phát hiện truy cập vượt giới hạn.

Không phải ứng dụng nào cũng có tất cả những vùng này. Chúng minh họa rằng không gian địa chỉ có thể phức tạp hơn một sơ đồ đơn giản gồm text, data, heap và stack.

## 4. Ngăn xếp ban đầu được thiết lập như thế nào?

### 4.1. Stack pointer phải hợp lệ trước khi dùng stack

**Stack pointer (SP)** là thanh ghi hoặc trạng thái kiến trúc chỉ vị trí hiện tại của ngăn xếp. Quy ước cụ thể về việc SP trỏ vào phần tử cuối hay vị trí kế tiếp, stack tăng về địa chỉ thấp hay cao phụ thuộc kiến trúc.

Trước khi mã khởi động gọi hàm hoặc dùng thao tác cần stack, SP phải được đặt vào vùng nhớ hợp lệ, đủ kích thước và đúng yêu cầu căn chỉnh (*alignment*) của nền tảng.

~~~text
Vùng stack đã được dành trước

Địa chỉ cao
┌────────────────────────────┐
│                            │
│      Dung lượng trống      │
│                            │
├────────────────────────────┤ ← SP ban đầu (minh họa)
│                            │
│      Vùng sẽ sử dụng       │
│                            │
└────────────────────────────┘
Địa chỉ thấp

Hướng phát triển của stack phụ thuộc kiến trúc.
~~~

Trong hệ điều hành, bộ nạp và cơ chế tạo luồng chuẩn bị stack ban đầu theo ABI. Trong bare-metal, mã khởi động có thể lấy địa chỉ đỉnh stack từ bảng vector, cấu hình bộ nhớ hoặc ký hiệu do trình liên kết tạo ra.

### 4.2. Nội dung stack ban đầu trong chương trình có hệ điều hành

Khi một tiến trình được tạo, hệ điều hành thường chuẩn bị một stack ban đầu để mã khởi động có thể nhận thông tin về lần chạy. Trên một số ABI, vùng đầu stack có thể chứa:

- Số lượng và danh sách đối số dòng lệnh (*arguments*).
- Các biến môi trường (*environment variables*).
- Cấu trúc phụ trợ do hệ điều hành cung cấp, ví dụ thông tin về trang hệ thống, điểm nạp hoặc dữ liệu cần thiết cho bộ liên kết động.
- Các giá trị căn chỉnh và dữ liệu khởi tạo mà quy ước nền tảng yêu cầu.

~~~text
Stack ban đầu của tiến trình (mô hình khái niệm)

┌────────────────────────────────┐
│ Dữ liệu chuỗi đối số            │
├────────────────────────────────┤
│ Dữ liệu chuỗi biến môi trường   │
├────────────────────────────────┤
│ Mảng con trỏ đến đối số         │
├────────────────────────────────┤
│ Mảng con trỏ môi trường         │
├────────────────────────────────┤
│ Thông tin phụ trợ (nếu có)      │
├────────────────────────────────┤
│ Phần căn chỉnh theo ABI         │
└────────────────────────────────┘
             ▲
       Stack pointer
~~~

Thứ tự, hình thức và nội dung chính xác là **đặc tả nền tảng**, không phải bố cục phổ quát. Có hệ thống truyền thông tin qua thanh ghi, cấu trúc khác hoặc giao diện khởi tạo riêng. Chương trình không nên tự suy đoán layout của stack ban đầu ngoài những gì ABI hoặc tài liệu runtime quy định.

### 4.3. Stack của luồng chính và stack của các luồng khác

Sau khi tiến trình bắt đầu, chương trình có thể tạo thêm luồng. Trong nhiều hệ điều hành, **mỗi luồng có stack riêng** để giữ trạng thái gọi hàm của luồng đó. Các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và heap, nhưng không dùng chung stack đang hoạt động.

Điều này giúp các luồng có thể gọi hàm độc lập. Tuy nhiên, dữ liệu được chia sẻ giữa các luồng vẫn cần đồng bộ. Việc mỗi luồng có stack riêng **không tự bảo vệ dữ liệu toàn cục khỏi tranh chấp**.

### 4.4. Stack, ABI và căn chỉnh

Quy ước gọi (*calling convention*) và ABI có thể yêu cầu:

- Stack pointer được căn chỉnh tại điểm gọi hàm.
- Một số tham số được truyền qua thanh ghi, số khác qua stack.
- Một số thanh ghi phải được bên gọi hoặc bên được gọi bảo toàn.
- Vùng dành cho dữ liệu tạm hoặc tham số có vị trí và kích thước theo quy tắc.

Nếu mã khởi động hoặc bộ thực thi đặt SP sai, chương trình có thể lỗi ngay ở lời gọi đầu tiên, dù địa chỉ mã và dữ liệu khác đều đúng. Vì vậy, **stack ban đầu không chỉ cần nằm trong RAM; nó còn phải tuân thủ quy ước sử dụng của nền tảng**.

## 5. Khởi tạo vùng dữ liệu trước khi vào logic chính

### 5.1. Từ ảnh chương trình đến trạng thái trong bộ nhớ

Tạo tác có thể lưu các byte dữ liệu khởi tạo, mô tả vùng cần zero hoặc thông tin về phân đoạn. Khi chạy, bộ nạp hoặc mã khởi động chuyển các mô tả đó thành trạng thái bộ nhớ mà chương trình mong đợi.

Với mô hình native phổ biến, có thể hình dung:

~~~text
Ảnh chương trình trong tệp / ROM
┌──────────────────────────────┐
│ Mã thực thi                  │
├──────────────────────────────┤
│ Dữ liệu chỉ đọc              │
├──────────────────────────────┤
│ Byte dữ liệu đã khởi tạo      │ ──────┐
├──────────────────────────────┤       │ sao chép / ánh xạ
│ Mô tả vùng zero              │ ──┐   │
└──────────────────────────────┘   │   │
                                   ▼   ▼
RAM khi bắt đầu
┌──────────────────────────────┐
│ DATA: các giá trị ban đầu    │
├──────────────────────────────┤
│ BSS: được đặt về zero        │
├──────────────────────────────┤
│ Stack và vùng runtime khác   │
└──────────────────────────────┘
~~~

Trong một tiến trình có OS, bộ nạp có thể ánh xạ các phân đoạn của tệp vào không gian địa chỉ thay vì sao chép toàn bộ byte. Trong bare-metal, mã khởi động thường phải tự sao chép vùng DATA từ nơi lưu trữ không mất dữ liệu sang RAM và xóa BSS. Hai cách triển khai khác nhau nhưng cùng mục tiêu: **đưa bộ nhớ về trạng thái mà chương trình kỳ vọng khi bắt đầu**.

### 5.2. Ví dụ khởi tạo dữ liệu trên bare-metal

Một luồng khởi động khái quát có thể như sau:

~~~text
đặt_stack_pointer(địa_chỉ_đỉnh_stack)

khởi_tạo_bộ_nhớ_và_phần_cứng_cần_thiết()

sao_chép(
    vùng_DATA_trong_Flash,
    vùng_DATA_trong_RAM,
    kích_thước_DATA
)

xóa_về_zero(vùng_BSS, kích_thước_BSS)

khởi_tạo_các_thành_phần_runtime()
gọi_điểm_vào_chương_trình()
~~~

Đây là **mã giả**, không phải trình tự bắt buộc. Trên một số chip, stack pointer được nạp ngay từ vector reset; một số vùng nhớ hoặc bộ điều khiển RAM cần được cấu hình trước khi truy cập. Có hệ thống phải khởi tạo cache, đồng hồ, vùng RAM ngoài hoặc bảng ngắt trước các bước khác.

Nếu bỏ qua sao chép DATA, biến cần giá trị ban đầu có thể chứa nội dung không mong đợi. Nếu không xóa BSS, biến vốn được kỳ vọng bắt đầu bằng zero có thể mang dữ liệu cũ trong RAM. Những lỗi này có thể khó tái hiện vì trạng thái RAM thay đổi theo reset, bootloader hoặc chu kỳ cấp nguồn.

### 5.3. Khởi tạo dữ liệu khi có hệ điều hành

Với ứng dụng chạy dưới OS, bộ nạp thường:

1. Đọc định dạng và xác định các phân đoạn cần ánh xạ.
2. Ánh xạ mã, dữ liệu chỉ đọc và vùng dữ liệu ghi được vào không gian địa chỉ.
3. Cung cấp vùng zero-fill cho dữ liệu chưa có byte khởi tạo trong tệp.
4. Chuẩn bị stack và thông tin khởi chạy theo ABI.
5. Nạp hoặc gọi bộ liên kết động khi tạo tác cần thư viện dùng chung.
6. Chuyển quyền cho điểm vào thích hợp.

Trong thực tế, một số bước do bộ nạp nhân thực hiện, một số do dynamic linker hoặc mã startup của ứng dụng thực hiện. Việc phân chia khác nhau giữa các hệ điều hành và định dạng thực thi.

### 5.4. Thứ tự khởi tạo có ý nghĩa

Một vùng nhớ phải được chuẩn bị **trước lần đầu chương trình phụ thuộc vào nội dung của nó**. Chẳng hạn:

- Stack phải sẵn sàng trước khi gọi hàm cần lưu trạng thái lên stack.
- BSS phải được zero trước khi mã đọc các biến thuộc vùng đó.
- DATA phải có giá trị đúng trước khi dùng các biến đã khởi tạo.
- Bộ điều khiển RAM phải hoạt động trước khi mã truy cập RAM ngoài.
- TLS cần được thiết lập trước khi luồng truy cập dữ liệu thread-local.

Không có một thứ tự toàn cục giống nhau cho mọi nền tảng. Nguyên tắc chung là **thiết lập trước, sử dụng sau**, và các phụ thuộc giữa bước khởi tạo phải được xác định rõ.

## 6. Từ điểm reset đến điểm vào của chương trình

### 6.1. Khởi động trên bare-metal

Một trình tự thường gặp trong thiết bị nhúng:

~~~text
Reset phần cứng
     │
     ▼
Địa chỉ reset / vector reset
     │
     ▼
Mã khởi động mức thấp
  - thiết lập stack
  - chuẩn bị vùng nhớ
  - cấu hình phần cứng cần thiết
     │
     ▼
Khởi tạo dữ liệu
  - sao chép DATA
  - zero BSS
  - thiết lập trạng thái runtime
     │
     ▼
Khởi tạo thành phần nền / constructor nếu có
     │
     ▼
Điểm vào chương trình ứng dụng
~~~

**Reset vector** là vị trí hoặc cơ chế phần cứng dùng để xác định mã bắt đầu sau reset. Mã khởi động có thể do nhà cung cấp chip, bộ công cụ hoặc dự án cung cấp. Trên một số nền tảng, bootloader thực hiện kiểm tra và nạp firmware trước khi chuyển quyền cho ứng dụng.

### 6.2. Khởi động ứng dụng trong hệ điều hành

Với một chương trình native thông thường, luồng có thể gồm:

~~~text
Người dùng / dịch vụ yêu cầu chạy
               │
               ▼
Nhân OS tạo tiến trình và ánh xạ tạo tác
               │
               ▼
Chuẩn bị stack, đối số, môi trường
               │
               ▼
Dynamic linker nạp thư viện / xử lý liên kết nếu cần
               │
               ▼
Mã startup của ứng dụng và runtime
               │
               ▼
Hàm khởi tạo thành phần (nếu có)
               │
               ▼
Điểm vào chương trình
~~~

Trình tự chi tiết phụ thuộc OS, ABI, định dạng và cách liên kết. Một số ứng dụng có điểm vào riêng do bộ thực thi quản lý; ứng dụng bytecode có thể bắt đầu từ bộ thông dịch hoặc máy ảo, rồi bộ thực thi gọi điểm bắt đầu logic ứng dụng.

### 6.3. Entry point không nhất thiết là hàm nghiệp vụ đầu tiên

**Entry point** là nơi môi trường chuyển quyền điều khiển vào một giai đoạn của chương trình. Với tệp native, entry point ở mức định dạng thực thi thường trỏ đến mã khởi động hoặc mã thiết lập runtime, không nhất thiết là hàm xử lý nghiệp vụ mà người phát triển nghĩ đến.

Mã startup có thể:

- Tiếp nhận đối số và thông tin môi trường.
- Thiết lập trạng thái thư viện và runtime.
- Chạy các hàm khởi tạo cần thiết.
- Chuẩn bị trạng thái luồng chính.
- Gọi hàm bắt đầu logic ứng dụng.

Khi logic ứng dụng hoàn tất, đường kết thúc cũng có thể đi qua runtime để xử lý hàm dọn dẹp, đóng tài nguyên và trả mã trạng thái cho môi trường gọi. **Điểm vào và điểm kết thúc của ứng dụng** do đó có thể bao quanh bởi mã hỗ trợ runtime.

## 7. Khác biệt trách nhiệm giữa OS-hosted và bare-metal

| Công việc | Ứng dụng chạy dưới hệ điều hành | Chương trình chạy trực tiếp trên phần cứng |
|---|---|---|
| Bố trí không gian địa chỉ | OS và loader thường tạo không gian ảo, ánh xạ phân đoạn, đặt quyền | Firmware, mã startup và cấu hình phần cứng xác định memory map |
| Chuẩn bị mã | Loader ánh xạ/nạp phân đoạn và kiểm tra định dạng | Bootloader hoặc mã khởi động xác định nơi chứa và cách nạp mã |
| DATA và BSS | Loader hoặc startup runtime thiết lập theo định dạng/ABI | Mã startup thường sao chép DATA và zero BSS nếu bố cục yêu cầu |
| Stack ban đầu | OS/loader chuẩn bị stack tiến trình hoặc luồng theo ABI | Mã khởi động đặt SP vào vùng stack đã dành |
| Heap | Runtime/allocator thường xin thêm bộ nhớ từ OS hoặc dùng pool | Ứng dụng, allocator hoặc RTOS quản lý vùng nhớ được dành |
| Quyền bộ nhớ | OS/MMU thường kiểm soát quyền trang và cách ly tiến trình | MPU/MMU nếu có, hoặc quy tắc do firmware và phần cứng áp dụng |
| Thư viện và thành phần | Loader/linker/runtime có thể nạp thư viện dùng chung | Firmware thường liên kết hoặc nạp các thành phần theo thiết kế thiết bị |
| Nhiều luồng/tác vụ | OS cung cấp cơ chế tạo luồng và stack tương ứng | Firmware tự tổ chức hoặc dùng RTOS để tạo tác vụ và stack |

Đây là phân công thường gặp. Một OS có thể có mã startup trong tiến trình; firmware có thể cung cấp bộ quản lý bộ nhớ và RTOS; một ứng dụng OS-hosted cũng có thể tự khởi tạo các vùng riêng. Điều quan trọng là xác định **lớp nào chịu trách nhiệm cho từng điều kiện**, không mặc định một thành phần duy nhất làm tất cả.

## 8. Những lỗi thường gặp trong giai đoạn startup

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Chương trình lỗi ngay khi bắt đầu gọi hàm | SP chưa hợp lệ, stack quá nhỏ hoặc sai alignment | Kiểm tra địa chỉ stack, giới hạn vùng, ABI và quy ước gọi |
| Biến toàn cục có giá trị bất thường sau reset | DATA chưa được sao chép hoặc BSS chưa được zero | Kiểm tra bảng copy/zero, linker layout và mã startup |
| Lỗi truy cập bộ nhớ ngay khi khởi động | Địa chỉ không ánh xạ, quyền trang sai, vùng RAM chưa sẵn sàng | Kiểm tra memory map, bảng trang/MMU/MPU và trình tự khởi tạo phần cứng |
| Tạo tác không nạp được | Định dạng, điểm vào, ISA, ABI hoặc phân đoạn không phù hợp | Kiểm tra metadata tạo tác và khả năng của loader |
| Lỗi khi dùng thư viện trước logic ứng dụng | Dynamic linker hoặc thứ tự khởi tạo phụ thuộc chưa hoàn tất | Kiểm tra thư viện, relocation, symbol và thứ tự initializer |
| Chỉ lỗi trên một luồng | Stack của luồng nhỏ, TLS chưa thiết lập hoặc trạng thái dùng chung sai | Kiểm tra cấu hình stack từng luồng, TLS và đồng bộ |
| Lỗi chỉ xuất hiện sau khi chạy một thời gian | Tràn stack, heap hỏng, rò rỉ hoặc ghi vượt vùng | Theo dõi giới hạn vùng nhớ, guard page, allocator và dấu vết truy cập |
| Thiết bị không vào được ứng dụng sau reset | Reset vector, bootloader, cấu hình clock/RAM hoặc firmware không đúng | Theo dõi chuỗi boot và trạng thái phần cứng từng bước |

Một lỗi startup có thể tạo ra biểu hiện muộn hơn. Ví dụ, BSS không được zero có thể không gây lỗi ngay nếu biến chưa được đọc; khi một nhánh xử lý sử dụng biến đó, lỗi mới xuất hiện. Vì vậy, cần xác minh các điều kiện khởi tạo thay vì chỉ nhìn vào thời điểm chương trình dừng.

### 8.1. Một checklist kiểm tra có hệ thống

1. **Xác nhận điểm bắt đầu:** CPU/loader đang chuyển quyền đến địa chỉ nào? Địa chỉ đó thuộc mã hợp lệ không?
2. **Xác nhận memory map:** vùng mã, dữ liệu, stack, heap và vùng ngoại vi có đúng địa chỉ, kích thước, quyền và căn chỉnh không?
3. **Xác nhận dữ liệu ban đầu:** DATA đã được ánh xạ hoặc sao chép đúng? BSS đã zero? Các vùng đặc biệt đã khởi tạo?
4. **Xác nhận stack:** SP có nằm trong vùng dành riêng? Có đủ dung lượng và đúng ABI? Stack của các luồng khác đã sẵn sàng chưa?
5. **Xác nhận phụ thuộc:** thư viện, dynamic linker, TLS, cấu hình và dịch vụ nền đã sẵn sàng trước khi sử dụng chưa?
6. **Theo dõi chuyển quyền:** mã startup đã đi qua bước nào và lỗi xảy ra trước hay sau khi vào logic ứng dụng?

Với thiết bị nhúng, có thể dùng debugger, breakpoint ở reset handler và quan sát thanh ghi SP, PC, vùng RAM. Với ứng dụng OS-hosted, có thể xem log loader, thông tin ánh xạ bộ nhớ, trạng thái tiến trình và dấu vết lỗi. Cách quan sát khác nhau nhưng mục tiêu giống nhau: xác định **trạng thái thực tế có khớp với trạng thái mà chương trình kỳ vọng hay không**.

## 9. Ví dụ tổng hợp: khởi động một chương trình xử lý dữ liệu

Giả sử chương trình cần đọc cấu hình, nhận dữ liệu đầu vào, tính toán và ghi kết quả. Khi bắt đầu, nó cần:

- Mã chương trình được nạp hoặc ánh xạ đúng.
- Dữ liệu mặc định và các biến trạng thái có giá trị ban đầu.
- Stack để gọi hàm và giữ trạng thái xử lý.
- Heap nếu chương trình cần tạo vùng dữ liệu có kích thước thay đổi.
- Thông tin môi trường và quyền truy cập tệp.

### 9.1. Trên hệ điều hành

~~~text
OS tạo tiến trình
   │
   ├─ ánh xạ code/rodata
   ├─ ánh xạ data và vùng zero-fill
   ├─ chuẩn bị stack + đối số + môi trường
   ├─ nạp thư viện cần thiết
   └─ chuyển quyền đến startup runtime
              │
              ▼
       runtime khởi tạo trạng thái
              │
              ▼
       logic ứng dụng bắt đầu
              │
              ├─ đọc cấu hình
              ├─ cấp phát bộ nhớ khi cần
              ├─ xử lý dữ liệu
              └─ ghi kết quả
~~~

Ở đây, OS quản lý phần lớn việc tạo không gian địa chỉ và cấp phát nền tảng. Runtime và ứng dụng tiếp tục quản lý các cấu trúc, đối tượng và tài nguyên ở cấp cao hơn.

### 9.2. Trên thiết bị bare-metal

~~~text
Reset / bootloader chuyển quyền
   │
   ├─ thiết lập SP
   ├─ khởi tạo RAM và phần cứng cần thiết
   ├─ copy DATA từ Flash sang RAM
   ├─ zero BSS
   ├─ khởi tạo allocator/pool nếu dùng
   └─ thiết lập driver và trạng thái nền
              │
              ▼
       điểm vào ứng dụng
              │
              ├─ đọc cấu hình trong vùng lưu trữ
              ├─ dùng buffer hoặc heap/pool
              ├─ xử lý dữ liệu
              └─ gửi kết quả đến thiết bị đầu ra
~~~

Trong mô hình này, firmware và mã startup phải bảo đảm RAM đã sẵn sàng trước khi dùng. Nếu thiết bị không có heap, chương trình có thể dùng buffer tĩnh hoặc pool được dành trước; runtime vẫn cần một chiến lược quản lý vùng nhớ phù hợp.

Hai đường đi cùng chuẩn bị **điều kiện ban đầu** nhưng phân chia trách nhiệm khác nhau. Điều đó giải thích vì sao startup là một phần quan trọng của runtime, dù ứng dụng có chạy dưới OS hay trực tiếp trên phần cứng.

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Không gian địa chỉ ảo có phải chính là RAM vật lý không?

**Trả lời:** Không. Địa chỉ ảo là góc nhìn địa chỉ của tiến trình hoặc môi trường; hệ thống có thể ánh xạ nó đến khung vật lý, tệp hoặc vùng chia sẻ. Một số hệ thống bare-metal có thể dùng địa chỉ trực tiếp, nhưng đó là mô hình khác.

**Câu 2.** Vì sao cần đặt stack pointer trước khi gọi hàm đầu tiên?

**Trả lời:** Lời gọi hàm và các thao tác liên quan có thể cần lưu địa chỉ quay về, dữ liệu tạm hoặc trạng thái lên stack. SP phải trỏ đến vùng hợp lệ, đủ lớn và đáp ứng căn chỉnh theo kiến trúc/ABI.

**Câu 3.** DATA và BSS khác nhau ở điểm nào?

**Trả lời:** DATA thường chứa dữ liệu có giá trị ban đầu được lưu trong ảnh chương trình và phải xuất hiện đúng trong bộ nhớ khi chạy. BSS thường dành cho dữ liệu ban đầu bằng zero, nên tạo tác có thể chỉ cần mô tả vùng cần zero thay vì lưu tất cả byte zero.

**Câu 4.** Tại sao kích thước tệp thực thi có thể nhỏ hơn lượng bộ nhớ cần khi chạy?

**Trả lời:** Một số vùng như BSS, stack, heap, vùng cấp phát động và các ánh xạ thư viện được tạo hoặc chiếm chỗ khi chạy, không nhất thiết lưu toàn bộ nội dung trong tệp.

**Câu 5.** Mỗi luồng trong một tiến trình có cần stack riêng không?

**Trả lời:** Trong các hệ điều hành đa luồng thông dụng, mỗi luồng có stack riêng để lưu trạng thái gọi hàm. Các luồng thường chia sẻ heap và không gian địa chỉ của tiến trình, nên dữ liệu dùng chung vẫn cần đồng bộ.

**Câu 6.** Trên bare-metal, thành phần nào thường sao chép DATA và zero BSS?

**Trả lời:** Mã startup hoặc firmware khởi tạo thực hiện việc đó theo bố cục do trình liên kết và nền tảng quy định. Không có OS không có nghĩa dữ liệu tự được chuẩn bị.

**Câu 7.** Entry point của tệp thực thi có nhất thiết là logic nghiệp vụ đầu tiên không?

**Trả lời:** Không. Nó có thể trỏ đến mã startup để chuẩn bị runtime, khởi tạo thư viện và trạng thái ứng dụng trước khi gọi logic chính.

## 11. Tóm lược tư duy

Startup chuẩn bị **không gian địa chỉ và bản đồ bộ nhớ**, **các vùng chứa mã và dữ liệu**, **ngăn xếp ban đầu** và những trạng thái nền tảng cần thiết. Với hệ điều hành, loader và các thành phần runtime phối hợp tạo không gian địa chỉ, ánh xạ phân đoạn, chuẩn bị stack và phụ thuộc. Với bare-metal, bootloader, firmware và mã startup thường chịu trách nhiệm trực tiếp hơn về memory map, SP, DATA và BSS.

Các vùng TEXT, RODATA, DATA, BSS, heap và stack mô tả những vai trò khác nhau của bộ nhớ; tên gọi và bố cục thực tế phụ thuộc nền tảng. Điều quan trọng không phải ghi nhớ một sơ đồ địa chỉ cố định, mà là hiểu **mỗi vùng dùng để làm gì, ai thiết lập nó, cần quyền nào và phải sẵn sàng trước bước nào**.

Khi chương trình lỗi ngay lúc bắt đầu, hãy lần theo đường từ điểm reset hoặc loader đến entry point, kiểm tra từng giả định về địa chỉ, quyền, dữ liệu khởi tạo và stack. Đó là cách nối kiến thức bộ nhớ với runtime của phần mềm nói chung.
