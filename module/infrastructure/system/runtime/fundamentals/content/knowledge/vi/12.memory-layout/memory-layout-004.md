# Trang nhớ, bảng trang và quá trình dịch địa chỉ

Một chương trình thường sử dụng địa chỉ để đọc mã lệnh, truy cập dữ liệu và gọi các vùng nhớ mà nó cần. Tuy nhiên, địa chỉ mà chương trình nhìn thấy không nhất thiết là vị trí trực tiếp trong RAM vật lý. Trên hệ thống có quản lý bộ nhớ ảo, CPU phát sinh **địa chỉ ảo** (*virtual address*); phần cứng quản lý bộ nhớ và hệ điều hành phối hợp dịch địa chỉ đó sang **địa chỉ vật lý** (*physical address*).

Đơn vị phổ biến để tổ chức quá trình này là **trang nhớ** (*page*) ở không gian địa chỉ ảo và **khung trang** (*page frame*) trong bộ nhớ vật lý. **Bảng trang** (*page table*) lưu ánh xạ giữa chúng. **TLB** là bộ nhớ đệm chuyên dụng giúp tra cứu các ánh xạ gần đây nhanh hơn. Khi một địa chỉ chưa được ánh xạ, hoặc truy cập vi phạm quyền, CPU có thể phát sinh **page fault** để hệ điều hành xử lý.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này giải thích runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Cơ chế trang nhớ không phụ thuộc chương trình được viết bằng ngôn ngữ nào; nó là một phần của kiến trúc bộ xử lý, hệ điều hành và môi trường thực thi.

## 1. Vì sao cần trang nhớ và dịch địa chỉ?

### 1.1. Địa chỉ chương trình sử dụng không phải lúc nào cũng là địa chỉ RAM

Nếu mọi chương trình phải tự chọn một vùng RAM vật lý cố định, hệ điều hành sẽ khó:

- Chạy nhiều tiến trình đồng thời mà không để chúng ghi đè dữ liệu của nhau.
- Di chuyển chương trình đến vị trí RAM khác khi bố trí bộ nhớ thay đổi.
- Chỉ nạp phần dữ liệu thực sự được truy cập.
- Chia sẻ mã và dữ liệu giữa các tiến trình theo cách có kiểm soát.
- Bảo vệ vùng mã, dữ liệu và thiết bị bằng quyền truy cập riêng.
- Thu hồi, hoán đổi hoặc phân phối RAM theo nhu cầu.

**Bộ nhớ ảo** (*virtual memory*) tạo cho mỗi tiến trình một không gian địa chỉ mà chương trình có thể sử dụng theo quy tắc của nền tảng. Hệ thống ánh xạ các vùng địa chỉ này đến RAM vật lý, tệp hoặc nguồn lưu trữ khác. Nhờ vậy, vị trí chương trình nhìn thấy có thể độc lập với vị trí dữ liệu thực sự đang nằm trong RAM.

### 1.2. Trang ảo và khung trang vật lý

Không gian địa chỉ ảo thường được chia thành các vùng có kích thước cố định gọi là **trang ảo**. RAM vật lý, trong mô hình phân trang, được chia thành các vùng cùng kích thước gọi là **khung trang**.

- **Page:** đơn vị chia không gian địa chỉ ảo.
- **Page frame:** đơn vị chia RAM vật lý có thể chứa nội dung của một page.
- **Page table:** cấu trúc ánh xạ page ảo sang page frame hoặc mô tả trạng thái của page.

~~~text
Không gian địa chỉ ảo                  RAM vật lý

Page 0 ──────────────────────────────► Frame 5
Page 1 ───────────────┐
Page 2 ───────────┐   │
Page 3 ───────┐   │   │
              │   │   │
              ▼   ▼   ▼
          Bảng trang / cơ chế ánh xạ

Page 0, 1, 2, 3 không cần nằm cạnh nhau
trong RAM vật lý.
~~~

Một page có thể được ánh xạ đến bất kỳ frame phù hợp nào, miễn là ánh xạ và quyền truy cập được thiết lập hợp lệ. Các page của cùng một tiến trình vì thế không cần chiếm các frame liền kề trong RAM.

### 1.3. Phân trang khác với chia vùng theo kích thước tùy ý

Phân trang chia không gian thành các đơn vị có kích thước cố định. Điều này khác với cách cấp phát một vùng liên tục có kích thước tùy ý, nơi hệ thống phải tìm một khoảng vật lý đủ lớn.

Phân trang giúp tránh yêu cầu một tiến trình phải có toàn bộ vùng nhớ vật lý liền kề. Tuy vậy, nó có thể gây lãng phí ở phần cuối của một vùng được cấp phát theo page và cần bộ nhớ bổ sung cho bảng trang.

## 2. Cấu trúc địa chỉ ảo

### 2.1. Tách số trang và độ lệch trong trang

Với kích thước page cố định là lũy thừa của hai, địa chỉ ảo thường được chia thành hai phần:

1. **Virtual page number (VPN):** số hiệu trang ảo.
2. **Page offset:** độ lệch byte bên trong trang.

Nếu kích thước page là \(2^k\) byte thì offset cần \(k\) bit. Các bit còn lại của địa chỉ ảo xác định VPN.

~~~text
Địa chỉ ảo
┌─────────────────────────────┬────────────────────┐
│ Virtual Page Number (VPN)   │ Page Offset        │
│ Các bit cao                 │ k bit thấp         │
└─────────────────────────────┴────────────────────┘
              │                         │
              ▼                         │
       Tra bảng trang                   │
              │                         │
              ▼                         ▼
        Physical Frame Number + Page Offset
~~~

Độ lệch trong page được giữ nguyên khi dịch địa chỉ. Hệ thống thay phần VPN bằng số hiệu frame vật lý tương ứng.

### 2.2. Ví dụ với page 4 KiB

Giả sử một hệ thống dùng page có kích thước 4 KiB:

- 4 KiB = 4096 byte = \(2^{12}\) byte.
- Page offset cần 12 bit.
- Nếu địa chỉ ảo có 32 bit, VPN chiếm 20 bit còn lại.

~~~text
Địa chỉ ảo 32 bit
┌────────────────────────────┬──────────────┐
│ VPN: 20 bit                │ Offset: 12   │
└────────────────────────────┴──────────────┘
~~~

Ví dụ địa chỉ ảo là 0x12345ABC:

| Thành phần | Giá trị |
|---|---|
| VPN | 0x12345 |
| Offset | 0xABC |
| Kích thước page | 0x1000 byte (4 KiB) |

Nếu page ảo 0x12345 được ánh xạ đến frame vật lý có base address 0x00ABC000, địa chỉ vật lý tương ứng là:

~~~text
Physical frame base = 0x00ABC000
Page offset         = 0x00000ABC
                    ------------
Physical address    = 0x00ABCABC
~~~

Đây là ví dụ số học minh họa. Độ rộng địa chỉ, kích thước page và cách chia bit thực tế tùy kiến trúc CPU và chế độ hoạt động.

### 2.3. Công thức dịch địa chỉ

Gọi:

- \(P\) là kích thước page tính theo byte.
- \(VA\) là địa chỉ ảo.
- \(VPN\) là số trang ảo.
- \(offset\) là độ lệch trong trang.
- \(PFN\) là số khung trang vật lý.

Ta có:

\[
VPN = \left\lfloor \frac{VA}{P} \right\rfloor
\]

\[
offset = VA \bmod P
\]

Nếu bảng trang cho biết page VPN ánh xạ đến frame PFN thì:

\[
PA = PFN \times P + offset
\]

Trong đó \(PA\) là địa chỉ vật lý. Công thức thể hiện ý tưởng cơ bản; các kiến trúc có thể dùng nhiều cấp bảng trang, nhiều kích thước page và các dạng địa chỉ đặc biệt.

## 3. Bảng trang và mục bảng trang

### 3.1. Bảng trang làm nhiệm vụ gì?

**Page table** là cấu trúc dữ liệu mà MMU hoặc phần cứng quản lý bộ nhớ sử dụng để dịch địa chỉ ảo. Hệ điều hành tạo và cập nhật cấu trúc này khi ánh xạ, bỏ ánh xạ, cấp phát, thu hồi hoặc thay đổi quyền của vùng nhớ.

Một mục bảng trang (*page table entry*, PTE) có thể mô tả:

- Page ảo đang được ánh xạ đến frame vật lý nào.
- Trang có hiện diện trong RAM hay không.
- Quyền đọc, ghi và thực thi.
- Quyền truy cập ở user mode hay privileged mode.
- Trang đã được truy cập hoặc ghi chưa.
- Trang có thuộc vùng dùng chung, copy-on-write hoặc thuộc loại bộ nhớ đặc biệt không.

Không phải mọi PTE đều có chính xác các bit trên. Cấu trúc và tên bit phụ thuộc kiến trúc; một số thông tin do hệ điều hành lưu trong cấu trúc phụ trợ thay vì bit phần cứng.

### 3.2. Ví dụ về PTE

Một PTE giả định có thể được mô tả như sau:

| Trường | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Present | 1 | Trang hiện diện theo trạng thái ánh xạ đang dùng |
| PFN | 0x00ABC | Frame vật lý chứa nội dung page |
| Read | 1 | Cho phép đọc |
| Write | 0 | Không cho phép ghi trực tiếp |
| Execute | 1 | Cho phép thực thi |
| User | 1 | Cho phép truy cập từ user mode |
| Accessed | 1 | Trang đã được truy cập theo cơ chế ghi nhận của CPU |
| Dirty | 0 | Chưa ghi thay đổi theo bit dirty |

Các trường này chỉ minh họa. Một trang mã có thể có quyền đọc và thực thi nhưng không ghi; một trang dữ liệu thường có quyền đọc và ghi nhưng không thực thi. Chính sách cụ thể do hệ điều hành và kiến trúc quyết định.

### 3.3. PTE không hợp lệ có nhiều nguyên nhân

Nếu phần cứng không thể hoàn tất dịch địa chỉ, không phải lúc nào nguyên nhân cũng giống nhau:

- Trang chưa được ánh xạ.
- Trang hợp lệ nhưng nội dung chưa được nạp vào RAM.
- Trang bị đánh dấu không hiện diện vì đã được chuyển ra nguồn lưu trữ khác.
- Truy cập vi phạm quyền, chẳng hạn ghi vào trang chỉ đọc.
- Truy cập từ user mode đến vùng chỉ dành cho kernel.
- Địa chỉ nằm ngoài vùng không gian địa chỉ hợp lệ của tiến trình.

CPU phát sinh ngoại lệ bộ nhớ để hệ điều hành xác định nguyên nhân. Tùy trường hợp, hệ điều hành có thể sửa ánh xạ rồi cho lệnh tiếp tục, hoặc báo lỗi cho tiến trình.

## 4. Bảng trang nhiều cấp

### 4.1. Vì sao cần nhiều cấp?

Với không gian địa chỉ lớn, một bảng phẳng có một PTE cho mọi page có thể chiếm rất nhiều bộ nhớ, kể cả khi tiến trình chỉ sử dụng một vài vùng nhỏ. Bảng trang nhiều cấp (*multi-level page table*) chia việc tra cứu thành nhiều tầng.

Thay vì cấp phát toàn bộ các mục ở một bảng lớn, hệ thống chỉ cần tạo những bảng con cho các vùng địa chỉ thực sự được dùng. Các mục ở cấp trên trỏ đến bảng cấp dưới; cấp cuối chứa ánh xạ đến frame vật lý.

~~~text
Địa chỉ ảo
    │
    ▼
Chỉ số cấp 1
    │
    ▼
Bảng trang cấp 1
    │
    ▼
Chỉ số cấp 2
    │
    ▼
Bảng trang cấp 2
    │
    ▼
Chỉ số cấp cuối
    │
    ▼
PTE ─────────► Frame vật lý

Page offset được giữ nguyên trong suốt quá trình.
~~~

Một kiến trúc có thể dùng hai, ba, bốn hoặc nhiều cấp tùy độ rộng địa chỉ và thiết kế. Không nên giả định mọi CPU đều có cùng số cấp hay cách chia bit.

### 4.2. Chia các bit VPN thành chỉ số

Với bảng trang nhiều cấp, phần VPN được chia thành các nhóm bit. Mỗi nhóm chọn một mục trong một bảng tương ứng.

~~~text
Địa chỉ ảo
┌─────────────┬─────────────┬──────────────┐
│ Index L1    │ Index L2    │ Page Offset  │
└─────────────┴─────────────┴──────────────┘
      │             │              │
      ▼             ▼              │
   Bảng L1 ─────► Bảng L2 ─────► PTE
                                   │
                                   ▼
                             Frame + offset
~~~

Sơ đồ hai cấp chỉ là ví dụ. Một hệ thống có thể có thêm các chỉ số, hoặc dùng bảng trang dạng cây với nhiều cấp và các kích thước page khác nhau.

### 4.3. Đánh đổi của bảng trang nhiều cấp

Ưu điểm:

- Chỉ cần cấp phát bảng con cho vùng địa chỉ đang được sử dụng.
- Phù hợp với không gian địa chỉ thưa (*sparse address space*).
- Có thể mở rộng để quản lý không gian địa chỉ lớn.

Chi phí:

- Tra cứu có thể phải đọc nhiều cấp bảng trang nếu không có TLB hit.
- Bản thân các bảng trang cũng chiếm RAM.
- Việc tạo, xóa và cập nhật ánh xạ cần đồng bộ với CPU và các lõi khác.

Các bộ xử lý hiện đại dùng TLB và các cơ chế cache liên quan để giảm chi phí tra cứu lặp lại.

## 5. TLB: bộ nhớ đệm dịch địa chỉ

### 5.1. Tại sao cần TLB?

Nếu mỗi lần CPU truy cập bộ nhớ đều phải đi qua nhiều cấp bảng trang, quá trình dịch địa chỉ sẽ làm tăng độ trễ. **Translation Lookaside Buffer (TLB)** là bộ nhớ đệm nhỏ, tốc độ cao, lưu các ánh xạ địa chỉ ảo sang địa chỉ vật lý đã được dùng gần đây.

Khi CPU cần dịch một địa chỉ:

1. Tra cứu TLB bằng VPN và thông tin định danh không gian địa chỉ.
2. Nếu **TLB hit**, lấy PFN và quyền từ mục đã cache.
3. Nếu **TLB miss**, phần cứng thực hiện page-table walk hoặc cơ chế tương ứng để tìm PTE.
4. Nếu PTE hợp lệ, bản dịch có thể được đưa vào TLB rồi truy cập tiếp.
5. Nếu PTE không hợp lệ hoặc quyền không cho phép, CPU phát sinh page fault hoặc ngoại lệ truy cập tương ứng.

~~~text
CPU phát sinh địa chỉ ảo
          │
          ▼
        Tra TLB
       /       \
    Hit         Miss
     │            │
     ▼            ▼
 Lấy PFN       Page-table walk
 và quyền          │
     │          ┌───┴────┐
     │       PTE hợp lệ  Không hợp lệ/
     │          │        vi phạm quyền
     │          ▼             │
     │       Cập nhật          ▼
     │         TLB         Page fault
     └──────────┬──────────────┘
                ▼
        Truy cập bộ nhớ nếu hợp lệ
~~~

**TLB miss không đồng nghĩa page fault.** TLB miss chỉ có nghĩa bản dịch chưa có trong cache. Nếu bảng trang có ánh xạ hợp lệ, page-table walk có thể tìm thấy nó và CPU tiếp tục mà không cần xử lý page fault ở hệ điều hành.

### 5.2. TLB lưu những gì?

Một mục TLB thường lưu một phần hoặc toàn bộ thông tin cần cho dịch địa chỉ:

- VPN hoặc tag địa chỉ ảo.
- PFN tương ứng.
- Quyền truy cập.
- Thuộc tính trang hoặc kích thước page.
- Định danh không gian địa chỉ, nếu kiến trúc hỗ trợ ASID/PCID hoặc cơ chế tương đương.

TLB có dung lượng hữu hạn. Khi cần thêm mục mới, một mục cũ có thể bị thay thế theo chính sách của phần cứng. Nếu chương trình truy cập liên tục vào tập page lớn hơn khả năng chứa của TLB, tỷ lệ miss có thể tăng.

### 5.3. TLB hit và TLB miss

| Trường hợp | Điều xảy ra | Ý nghĩa |
|---|---|---|
| TLB hit | Bản dịch và quyền tìm thấy ngay trong TLB | Thường là đường nhanh nhất |
| TLB miss, PTE hợp lệ | Phải tra bảng trang rồi có thể cập nhật TLB | Có thêm chi phí dịch địa chỉ, nhưng không nhất thiết là lỗi |
| TLB miss, page chưa hiện diện | Tra bảng trang cho thấy cần xử lý page fault | OS có thể nạp hoặc tạo trang |
| TLB hit nhưng quyền không phù hợp | TLB có thông tin quyền và phát hiện vi phạm | Có thể phát sinh lỗi bảo vệ |

### 5.4. TLB và thay đổi bảng trang

Khi hệ điều hành thay đổi một ánh xạ, mục TLB cũ có thể không còn đúng. Nếu CPU tiếp tục dùng mục cũ, tiến trình có thể truy cập sai frame hoặc dùng quyền cũ. Vì vậy hệ thống cần **invalidate/flush TLB** hoặc dùng cơ chế đồng bộ tương đương.

Trên máy nhiều lõi, một page có thể đã được cache trong TLB của nhiều CPU. Khi thay đổi ánh xạ dùng chung, hệ điều hành có thể cần gửi yêu cầu **TLB shootdown** để các lõi liên quan loại bỏ bản dịch cũ.

Các kiến trúc có thể hỗ trợ ASID hoặc PCID để gắn mục TLB với không gian địa chỉ cụ thể, giảm nhu cầu xóa toàn bộ TLB mỗi khi chuyển tiến trình. Cơ chế và phạm vi hiệu lực phụ thuộc CPU.

## 6. Quá trình dịch địa chỉ đầy đủ

### 6.1. Từ lệnh đến RAM

Khi một lệnh đọc hoặc ghi dữ liệu, CPU phát sinh địa chỉ ảo. MMU và TLB phối hợp tìm ánh xạ; nếu hợp lệ, địa chỉ vật lý được tạo ra để truy cập cache hoặc hệ thống bộ nhớ.

~~~text
Lệnh load/store hoặc fetch chỉ thị
               │
               ▼
        CPU tạo địa chỉ ảo
               │
               ▼
        TLB tra VPN + ASID
               │
        ┌──────┴──────┐
        │             │
       Hit           Miss
        │             │
        │        Page-table walk
        │             │
        │        PTE và quyền
        └──────┬──────┘
               ▼
       Kiểm tra quyền truy cập
               │
          Hợp lệ?
          /     \
        Có       Không
        │          │
        ▼          ▼
 Tạo địa chỉ    Page fault /
 vật lý         protection fault
        │
        ▼
 Cache / bộ nhớ vật lý
~~~

Sơ đồ khái quát hóa đường truy cập. Một số kiến trúc tích hợp kiểm tra quyền trong các bước dịch; cache có thể nhận địa chỉ vật lý hoặc dùng tổ chức cache riêng. Chi tiết vi kiến trúc không làm thay đổi nguyên tắc rằng địa chỉ cần được dịch và kiểm tra trước khi truy cập hợp lệ.

### 6.2. Page offset được giữ nguyên

Vì page ảo và frame vật lý có cùng kích thước trong một ánh xạ page thông thường, offset trong page không cần thay đổi. Chỉ phần VPN được thay bằng PFN.

Ví dụ:

~~~text
Virtual address:
  VPN    = 0x12345
  Offset = 0xABC

Page table:
  VPN 0x12345 -> PFN 0x00ABC

Physical address:
  PFN base = 0x00ABC000
  Offset   = 0x00000ABC
  PA       = 0x00ABCABC
~~~

Nếu ánh xạ là huge page hoặc page size khác, cách chia VPN và offset thay đổi tương ứng.

## 7. Page fault: khi trang chưa sẵn sàng hoặc truy cập không hợp lệ

### 7.1. Page fault là gì?

**Page fault** là ngoại lệ do CPU phát sinh khi thao tác truy cập bộ nhớ không thể được hoàn tất theo trạng thái ánh xạ và quyền hiện tại. Hệ điều hành nhận ngoại lệ, kiểm tra địa chỉ và ngữ cảnh truy cập, rồi quyết định có thể khôi phục hay phải báo lỗi.

Page fault không mặc nhiên có nghĩa chương trình bị lỗi. Nó có thể là một phần bình thường của:

- Demand paging: trang hợp lệ chưa được nạp vào RAM.
- First touch: lần đầu truy cập vùng được cấp phát theo nhu cầu.
- Copy-on-write: tiến trình ghi vào trang đang được chia sẻ chỉ đọc.
- Memory-mapped file: trang tệp cần được đọc vào RAM.
- Stack growth: hệ thống hỗ trợ mở rộng stack khi truy cập vùng hợp lệ kế tiếp.

Ngược lại, truy cập địa chỉ không hợp lệ hoặc vi phạm quyền có thể dẫn đến lỗi không thể khôi phục cho tiến trình.

### 7.2. Các tình huống page fault

| Tình huống | Nguyên nhân | Hành động có thể của hệ điều hành |
|---|---|---|
| Trang hợp lệ nhưng chưa có trong RAM | Demand paging hoặc page bị thu hồi khỏi RAM | Đọc trang từ tệp/swap hoặc tạo trang zero, cập nhật PTE |
| Ghi vào trang copy-on-write | Trang hiện đang chia sẻ và được đánh dấu chỉ đọc | Tạo frame riêng, sao chép nội dung, cập nhật ánh xạ và cho tiếp tục |
| Truy cập vùng hợp lệ cần mở rộng | Stack hoặc vùng động được phép phát triển theo chính sách | Cấp trang mới nếu điều kiện hợp lệ |
| Ghi vào trang chỉ đọc | Vi phạm quyền ghi | Báo lỗi bảo vệ hoặc xử lý theo cơ chế đặc biệt |
| Truy cập địa chỉ chưa ánh xạ | Không có vùng hợp lệ chứa địa chỉ | Báo lỗi truy cập cho tiến trình |
| Truy cập vùng kernel từ user mode | Vi phạm mức đặc quyền | Từ chối truy cập và xử lý lỗi |

Tên ngoại lệ, mã lỗi và cách phân biệt các trường hợp phụ thuộc kiến trúc và hệ điều hành.

### 7.3. Quy trình xử lý page fault

Một luồng xử lý khái quát:

1. CPU phát hiện truy cập không thể hoàn tất và chuyển điều khiển đến handler của hệ điều hành.
2. Handler lấy địa chỉ gây lỗi và thông tin về thao tác đọc, ghi hoặc thực thi.
3. Hệ điều hành kiểm tra địa chỉ có thuộc vùng hợp lệ của tiến trình hay không.
4. Nếu trang chỉ chưa hiện diện, hệ thống tìm nguồn dữ liệu hoặc tạo trang mới.
5. Nếu cần, hệ thống cấp frame, nạp dữ liệu và cập nhật PTE.
6. Các mục TLB liên quan được cập nhật hoặc vô hiệu hóa.
7. Nếu lỗi có thể khôi phục, CPU tiếp tục thực hiện lệnh gây fault; nếu không, tiến trình nhận lỗi hoặc bị kết thúc.

~~~text
Page fault
    │
    ▼
OS xác định địa chỉ và loại truy cập
    │
    ▼
Địa chỉ có thuộc vùng hợp lệ?
    │                  │
   Có                 Không
    │                  │
    ▼                  ▼
Xác định nguyên nhân   Báo lỗi truy cập
    │
    ├─ Trang từ tệp/swap: đọc vào frame
    ├─ Trang zero: cấp frame đã xóa
    ├─ Copy-on-write: tạo bản sao riêng
    └─ Stack growth: cấp trang theo chính sách
    │
    ▼
Cập nhật page table và TLB
    │
    ▼
Tiếp tục lệnh nếu khôi phục thành công
~~~

Không phải mọi page fault đều dẫn đến đọc đĩa. Một số chỉ cần tạo trang zero hoặc sao chép một frame đang có trong RAM. Chi phí vì thế khác nhau rất lớn giữa các loại fault.

### 7.4. Minor fault và major fault

Một số hệ điều hành phân loại page fault theo việc có cần I/O lưu trữ hay không:

- **Minor page fault:** có thể xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, ví dụ thiết lập ánh xạ hoặc copy-on-write từ trang đang ở RAM.
- **Major page fault:** cần I/O để lấy dữ liệu từ tệp hoặc vùng lưu trữ hoán đổi.

Định nghĩa và cách thống kê cụ thể tùy hệ điều hành. Điểm cần nhớ là số lượng page fault đơn thuần chưa đủ để đánh giá mức độ chậm; cần biết loại fault và thời gian phục vụ.

## 8. Demand paging và memory-mapped file

### 8.1. Demand paging

**Demand paging** là cơ chế nạp một page vào RAM khi chương trình thực sự truy cập đến nó, thay vì nạp toàn bộ vùng ngay từ đầu. Khi vùng địa chỉ được thiết lập nhưng trang chưa hiện diện, lần truy cập đầu có thể gây page fault để hệ điều hành nạp trang.

Lợi ích:

- Giảm thời gian khởi động nếu chương trình chỉ dùng một phần mã hoặc dữ liệu.
- Tránh nạp những trang không bao giờ được truy cập.
- Cho phép nhiều tiến trình chia sẻ RAM hiệu quả hơn.
- Hỗ trợ không gian địa chỉ lớn hơn lượng RAM đang dành riêng tại một thời điểm.

Chi phí:

- Lần truy cập đầu có thể chậm hơn do xử lý fault.
- Truy cập trang theo mẫu không tốt có thể gây nhiều fault.
- Nếu hệ thống thiếu RAM, việc thu hồi và nạp lại trang có thể làm tăng I/O.

### 8.2. Memory-mapped file

Với **memory-mapped file**, một vùng địa chỉ ảo được liên kết với nội dung của tệp. Chương trình có thể truy cập dữ liệu qua địa chỉ như vùng nhớ; hệ điều hành chịu trách nhiệm ánh xạ trang tệp vào RAM khi cần.

~~~text
Vùng địa chỉ ảo của tiến trình
┌──────────────────────────────┐
│ Mapping của file dữ liệu     │
│ Page 0  Page 1  Page 2 ...   │
└──────────────┬───────────────┘
               │
               ▼
       Page fault khi truy cập
               │
               ▼
        Đọc trang tương ứng
        từ file vào RAM
~~~

Ánh xạ tệp có thể hỗ trợ chia sẻ dữ liệu giữa các tiến trình hoặc cập nhật nội dung tệp theo chế độ ánh xạ. Quy tắc ghi lại dữ liệu, đồng bộ xuống lưu trữ và tính nhất quán phụ thuộc API cùng hệ điều hành.

Không nên giả định mọi lần ghi vào vùng mapped file đều được lưu bền vững ngay lập tức. Hệ thống có thể dùng page cache và ghi dữ liệu xuống thiết bị sau đó; ứng dụng cần dùng cơ chế đồng bộ phù hợp khi yêu cầu độ bền.

## 9. Copy-on-write và chia sẻ trang

### 9.1. Ý tưởng copy-on-write

**Copy-on-write (COW)** cho phép nhiều tiến trình hoặc vùng địa chỉ cùng tham chiếu một trang trong khi chưa có ai ghi thay đổi. Trang thường được ánh xạ chỉ đọc để phát hiện thao tác ghi. Khi một bên ghi, hệ điều hành tạo bản sao riêng, cập nhật ánh xạ của bên đó rồi cho phép ghi trên bản sao.

~~~text
Ban đầu:
Process A ──┐
            ├──► Frame X (cùng nội dung, chỉ đọc)
Process B ──┘

Process B ghi:
Process A ─────► Frame X
Process B ─────► Frame Y (bản sao riêng, có thể ghi)
~~~

Nhờ COW, hệ thống không cần sao chép ngay tất cả các trang khi tạo một không gian địa chỉ mới hoặc chia sẻ vùng dữ liệu. Chỉ những trang thực sự bị ghi mới cần bản sao riêng.

### 9.2. COW không phải cơ chế đồng bộ dữ liệu

COW tạo bản sao khi có ghi; nó không làm cho các tiến trình tự động thấy thay đổi của nhau. Sau khi một tiến trình có frame riêng, nội dung thay đổi của nó tách khỏi bản gốc.

Nếu nhiều tiến trình cần cập nhật và quan sát cùng một trạng thái, cần dùng cơ chế shared memory có thể ghi cùng đồng bộ thích hợp, IPC hoặc dịch vụ quản lý dữ liệu. COW phù hợp khi muốn chia sẻ ban đầu nhưng tách bản sao khi có thay đổi.

### 9.3. Trang dùng chung của thư viện

Các trang mã chỉ đọc của thư viện dùng chung có thể được nhiều tiến trình ánh xạ cùng frame vật lý. Dữ liệu có thể ghi của thư viện thường cần trạng thái riêng hoặc cơ chế COW tùy thiết kế. Vì vậy, chia sẻ thư viện có thể tiết kiệm RAM nhưng không đồng nghĩa mọi vùng của thư viện đều dùng chung.

## 10. Quyền truy cập và bảo vệ trang

### 10.1. Quyền được kiểm tra trong quá trình dịch

Page table entry có thể chứa hoặc tham chiếu các quyền:

- **Read:** đọc dữ liệu.
- **Write:** ghi dữ liệu.
- **Execute:** lấy chỉ thị từ trang để thực thi.
- **User / Supervisor:** xác định mức đặc quyền được truy cập.

Ví dụ, một vùng mã có thể được ánh xạ đọc và thực thi nhưng không ghi; vùng dữ liệu có thể đọc và ghi nhưng không thực thi. Cơ chế này hỗ trợ nguyên tắc W^X và giảm khả năng dữ liệu tùy ý bị thực thi như mã.

### 10.2. Vi phạm quyền không giống TLB miss

Nếu TLB không chứa bản dịch, CPU có thể tra bảng trang. Nếu PTE cho biết trang hiện diện nhưng quyền không cho phép thao tác, CPU phát sinh ngoại lệ bảo vệ. Việc tìm thấy ánh xạ không có nghĩa truy cập được phép.

Ví dụ:

| Thao tác | Quyền trang | Kết quả |
|---|---|---|
| Đọc vùng RODATA | Read | Được phép |
| Ghi vùng RODATA | Read-only | Vi phạm quyền |
| Thực thi vùng DATA có NX | Không Execute | Vi phạm quyền |
| User mode đọc trang chỉ kernel | Supervisor-only | Vi phạm đặc quyền |
| Đọc trang hợp lệ nhưng chưa hiện diện | Not present | Có thể page fault và được nạp |

### 10.3. Quyền phần cứng và chính sách hệ điều hành

CPU/MMU cưỡng chế quyền ở mức phần cứng; hệ điều hành quyết định cách thiết lập quyền đó dựa trên vùng nhớ, tệp, quyền tiến trình và chính sách bảo mật. Một số quyền chi tiết có thể được mô phỏng hoặc quản lý bằng phần mềm trên hệ thống không có MMU đầy đủ.

Một chương trình chạy trực tiếp trên vi điều khiển có thể dùng MPU để chia vùng và đặt quyền, hoặc không có bảo vệ phân trang như máy tính đa nhiệm. Do đó, không nên áp dụng mô hình page table của hệ điều hành desktop cho mọi hệ thống bare-metal.

## 11. Kích thước trang và các đánh đổi

### 11.1. Trang nhỏ và trang lớn

Kích thước page ảnh hưởng đến số lượng mục bảng trang, độ hạt ánh xạ, lượng RAM bị lãng phí ở cuối vùng và phạm vi dữ liệu mỗi mục TLB có thể bao phủ.

| Tiêu chí | Page nhỏ | Page lớn |
|---|---|---|
| Độ hạt ánh xạ | Mịn hơn, dễ quản lý vùng nhỏ | Thô hơn, ánh xạ vùng lớn theo đơn vị lớn |
| Số lượng PTE | Thường nhiều hơn cho cùng dung lượng | Thường ít hơn |
| Dung lượng bảng trang | Có thể lớn hơn | Có thể nhỏ hơn |
| Lãng phí ở cuối vùng | Thường ít hơn | Có thể nhiều hơn |
| TLB reach | Mỗi mục bao phủ ít byte hơn | Mỗi mục bao phủ nhiều byte hơn |
| I/O theo trang | Có thể đọc ít dữ liệu hơn cho một lần fault | Có thể đọc nhiều dữ liệu hơn mỗi lần fault |
| Phân mảnh nội bộ | Thường thấp hơn | Có thể cao hơn |

Không có kích thước tối ưu cho mọi workload. Hệ điều hành có thể hỗ trợ nhiều page size và dùng huge page cho một số vùng.

### 11.2. Huge pages

**Huge page** là trang có kích thước lớn hơn page cơ sở. Nó có thể giảm số lượng PTE và tăng lượng địa chỉ được TLB bao phủ trên mỗi mục, có lợi cho một số workload dùng vùng nhớ lớn và truy cập tuần tự.

Đổi lại, huge page có thể làm tăng lãng phí nếu chương trình chỉ sử dụng một phần nhỏ vùng được ánh xạ, làm giảm độ linh hoạt cấp phát và yêu cầu căn chỉnh hoặc phân bổ vùng vật lý phù hợp hơn.

Việc dùng huge page thường cần hỗ trợ từ CPU, hệ điều hành và cấu hình ứng dụng. Không nên mặc định mọi vùng nhớ đều được ánh xạ bằng page lớn.

### 11.3. Phân mảnh nội bộ

Vì page có kích thước cố định, vùng được cấp phát thường chiếm nguyên một hoặc nhiều page. Nếu một vùng chỉ cần 5 KiB nhưng page size là 4 KiB, hệ thống có thể phải cấp 2 page (8 KiB), còn 3 KiB cuối không được dùng cho vùng đó. Phần lãng phí trong đơn vị cấp phát này là **phân mảnh nội bộ** (*internal fragmentation*).

Phân trang giảm nhu cầu cấp phát các vùng vật lý liên tục tùy kích thước, nhưng không loại bỏ mọi loại lãng phí bộ nhớ.

## 12. Chuyển tiến trình, ASID và đồng bộ ánh xạ

### 12.1. Mỗi tiến trình có thể có bảng trang riêng

Trong hệ điều hành đa nhiệm, mỗi tiến trình thường có cấu trúc bảng trang mô tả không gian địa chỉ của nó. Khi chuyển CPU từ tiến trình này sang tiến trình khác, hệ thống phải bảo đảm các truy cập tiếp theo được dịch theo đúng không gian địa chỉ.

Một cách triển khai là chuyển con trỏ gốc bảng trang khi context switch. Nếu TLB không phân biệt không gian địa chỉ, hệ thống có thể phải vô hiệu hóa nhiều mục cũ. Các kiến trúc hỗ trợ **Address Space Identifier (ASID)** hoặc **Process-Context Identifier (PCID)** có thể gắn mục TLB với một định danh không gian địa chỉ để giữ lại nhiều bản dịch mà vẫn phân biệt được chúng.

### 12.2. Vì sao cập nhật ánh xạ cần đồng bộ?

Khi một page bị bỏ ánh xạ, chuyển sang frame khác hoặc đổi quyền, bản dịch cũ trong TLB phải không còn được sử dụng. Trên hệ thống nhiều lõi, một lõi có thể đang dùng ánh xạ cũ trong khi lõi khác đã cập nhật bảng trang.

Hệ điều hành và kiến trúc cần quy trình đồng bộ, có thể gồm:

- Cập nhật PTE theo quy tắc bộ nhớ.
- Vô hiệu hóa mục TLB liên quan trên lõi hiện tại.
- Gửi yêu cầu vô hiệu hóa đến các lõi khác khi cần.
- Chờ các lõi xác nhận trước khi tái sử dụng frame hoặc thay đổi quyền nhạy cảm.

Nếu không đồng bộ đúng, hệ thống có thể dùng bản dịch cũ, truy cập frame đã được cấp cho mục đích khác hoặc tiếp tục dùng quyền đã bị thu hồi.

## 13. Phân biệt các khái niệm gần nhau

| Khái niệm | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| Virtual page | Đơn vị chia không gian địa chỉ ảo | Page frame trong RAM |
| Page frame | Đơn vị chứa page trong RAM vật lý | Vùng địa chỉ ảo |
| Page table | Cấu trúc mô tả ánh xạ và quyền | TLB |
| PTE | Một mục mô tả trạng thái/ánh xạ của page | Toàn bộ bảng trang |
| TLB | Cache các bản dịch địa chỉ gần đây | Nguồn ánh xạ đầy đủ của tiến trình |
| TLB miss | Bản dịch không có trong TLB | Page fault |
| Page fault | Ngoại lệ khi truy cập không thể hoàn tất theo ánh xạ/quyền hiện tại | Luôn luôn là lỗi chương trình |
| Demand paging | Nạp trang khi được truy cập | Nạp toàn bộ tệp thực thi |
| Copy-on-write | Chia sẻ ban đầu, sao chép khi ghi | Đồng bộ để các tiến trình cùng cập nhật một dữ liệu |
| Memory-mapped file | Ánh xạ nội dung tệp vào không gian địa chỉ | Sao chép tệp toàn bộ vào heap |
| Huge page | Page có kích thước lớn hơn page cơ sở | Nhiều page nhỏ liền kề về mặt logic |

## 14. Ví dụ tổng hợp: đọc một địa chỉ ảo

Giả sử tiến trình truy cập địa chỉ ảo 0x12345ABC, page size là 4 KiB và bảng trang cho biết VPN 0x12345 ánh xạ đến PFN 0x00ABC.

### 14.1. Trường hợp TLB hit

1. CPU tách VPN 0x12345 và offset 0xABC.
2. TLB tìm thấy mục tương ứng với không gian địa chỉ hiện tại.
3. TLB trả PFN 0x00ABC và quyền truy cập.
4. CPU ghép frame base 0x00ABC000 với offset 0xABC.
5. Địa chỉ vật lý 0x00ABCABC được dùng để truy cập cache/bộ nhớ.

### 14.2. Trường hợp TLB miss nhưng PTE hợp lệ

1. CPU không tìm thấy bản dịch trong TLB.
2. MMU thực hiện page-table walk qua các cấp bảng trang.
3. PTE cuối cho biết page hiện diện, ánh xạ đến PFN 0x00ABC và quyền phù hợp.
4. Bản dịch được đưa vào TLB theo chính sách phần cứng.
5. Truy cập tiếp tục với địa chỉ vật lý tương ứng.

Không cần đọc trang từ thiết bị lưu trữ trong trường hợp này; chỉ có chi phí tra bảng trang.

### 14.3. Trường hợp page chưa hiện diện

1. TLB miss dẫn đến page-table walk.
2. PTE cho biết page chưa hiện diện nhưng metadata của hệ điều hành xác định địa chỉ thuộc một vùng hợp lệ được backing bởi tệp.
3. CPU phát sinh page fault.
4. Hệ điều hành tìm vị trí nội dung page trong tệp, cấp frame và đọc dữ liệu vào RAM.
5. PTE được cập nhật; mục TLB được làm mới hoặc được tra lại.
6. Lệnh truy cập được thực hiện lại và tiếp tục.

### 14.4. Trường hợp vi phạm quyền

Nếu PTE cho biết trang chỉ đọc nhưng lệnh hiện tại là ghi, hệ điều hành phải phân biệt đây có thể là trang COW cần sao chép hoặc là một truy cập trái phép. Nếu không có lý do hợp lệ để xử lý, tiến trình nhận lỗi bảo vệ.

Ví dụ này cho thấy **cùng một địa chỉ ảo** có thể dẫn đến đường xử lý khác nhau tùy trạng thái PTE, quyền, TLB và metadata quản lý vùng nhớ.

## 15. Chẩn đoán vấn đề liên quan đến trang nhớ

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Page fault tăng cao | Working set lớn, truy cập dữ liệu phân tán, thiếu RAM hoặc nạp trang theo nhu cầu | Phân biệt minor/major fault, xem mẫu truy cập và áp lực bộ nhớ |
| TLB miss nhiều | Working set vượt TLB reach hoặc truy cập rải rác | Xem locality, page size và đặc điểm truy cập |
| Lỗi truy cập vùng nhớ | Địa chỉ chưa ánh xạ hoặc vi phạm quyền | Xác định địa chỉ fault, thao tác đọc/ghi/thực thi và PTE |
| Ghi vào vùng chỉ đọc | Quyền trang không cho phép hoặc COW cần xử lý | Kiểm tra vùng ánh xạ và cơ chế copy-on-write |
| Dữ liệu thay đổi bất ngờ giữa tiến trình | Ánh xạ chia sẻ, đồng bộ hoặc quyền sở hữu chưa đúng | Kiểm tra shared memory, COW và đồng bộ truy cập |
| Tăng RAM dù nội dung tệp không lớn | BSS, heap, stack, mapped pages hoặc page table chiếm bộ nhớ khi chạy | Xem resident set, vùng ánh xạ và bảng trang |
| Chậm sau context switch | TLB bị thay thế/vô hiệu hóa hoặc working set thay đổi | Quan sát TLB behavior và chi phí page walk |
| Lỗi xuất hiện sau khi bỏ ánh xạ | TLB cũ chưa được đồng bộ hoặc tham chiếu còn dùng | Kiểm tra TLB invalidation/shootdown và vòng đời vùng nhớ |

Không nên kết luận chỉ từ số lượng fault hoặc miss. TLB miss có thể được xử lý hoàn toàn bằng phần cứng; page fault có thể chỉ cần tạo trang zero; một số fault khác phải đọc lưu trữ và có độ trễ lớn. Cần quan sát loại sự kiện, thời gian xử lý và mẫu truy cập.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Page và page frame khác nhau thế nào?

**Trả lời:** Page là đơn vị chia không gian địa chỉ ảo; page frame là đơn vị cùng kích thước trong RAM vật lý có thể chứa nội dung page.

**Câu 2.** Với page size 4 KiB, cần bao nhiêu bit offset?

**Trả lời:** 4 KiB = 4096 byte = 2^12, nên offset cần 12 bit.

**Câu 3.** Khi dịch địa chỉ, phần nào được giữ nguyên?

**Trả lời:** Page offset được giữ nguyên; phần số trang ảo được thay bằng số frame vật lý tương ứng.

**Câu 4.** TLB miss có luôn gây page fault không?

**Trả lời:** Không. Nếu page table có ánh xạ hợp lệ, page-table walk tìm được PTE và CPU có thể tiếp tục sau khi cập nhật TLB.

**Câu 5.** Vì sao page fault đôi khi là hoạt động bình thường?

**Trả lời:** Trang có thể hợp lệ nhưng chưa được nạp vào RAM, cần được tạo zero-fill hoặc cần tạo bản sao COW. Hệ điều hành xử lý rồi cho lệnh tiếp tục.

**Câu 6.** Page table nhiều cấp giúp giảm loại chi phí nào?

**Trả lời:** Nó tránh phải cấp phát một bảng phẳng đầy đủ cho toàn bộ không gian địa chỉ khi chỉ một phần nhỏ được sử dụng. Đổi lại, page-table walk có thể cần đọc nhiều cấp.

**Câu 7.** Copy-on-write có làm hai tiến trình tự nhìn thấy thay đổi của nhau không?

**Trả lời:** Không. Khi một bên ghi, hệ thống tạo bản sao riêng; thay đổi của bên đó tách khỏi bản gốc.

**Câu 8.** Vì sao thay đổi PTE cần xử lý TLB?

**Trả lời:** TLB có thể giữ bản dịch hoặc quyền cũ. Hệ thống phải vô hiệu hóa hoặc cập nhật mục liên quan để CPU không tiếp tục dùng ánh xạ đã lỗi thời.

**Câu 9.** Huge page luôn tốt hơn page nhỏ không?

**Trả lời:** Không. Huge page có thể giảm số PTE và tăng TLB reach, nhưng có thể gây lãng phí nội bộ và giảm độ linh hoạt cấp phát.

## 17. Tóm lược tư duy

Phân trang chia không gian địa chỉ ảo thành **page** và RAM vật lý thành **page frame**. **Page table** mô tả page nào ánh xạ đến frame nào cùng quyền truy cập; MMU sử dụng cấu trúc này để dịch địa chỉ. **TLB** cache các bản dịch gần đây nhằm giảm chi phí tra bảng trang.

Khi một địa chỉ được truy cập, CPU tách VPN và offset, tìm bản dịch trong TLB hoặc page table, kiểm tra quyền rồi tạo địa chỉ vật lý. Nếu trang chưa hiện diện nhưng hợp lệ, **page fault** có thể khiến hệ điều hành nạp hoặc tạo trang rồi tiếp tục lệnh. Nếu địa chỉ hoặc quyền không hợp lệ, truy cập bị từ chối.

Điều cần nhớ là **TLB miss không đồng nghĩa page fault**, **page fault không phải lúc nào cũng là lỗi chương trình**, và **địa chỉ ảo không phải vị trí RAM cố định**. Hiểu những ranh giới này giúp giải thích cách runtime và hệ điều hành tổ chức bộ nhớ, bảo vệ tiến trình và đáp ứng các lần truy cập dữ liệu trong chương trình nói chung.
