# Quản lý thủ công và ghép cặp cấp phát với giải phóng

## 1. Vì sao phải quản lý vòng đời bộ nhớ?

Trong khi chạy, chương trình thường cần tạo vùng nhớ để chứa dữ liệu có kích thước hoặc thời gian tồn tại không cố định. Vùng nhớ đó có thể được cấp từ heap, pool, arena hoặc một bộ quản lý chuyên dụng. Khi dữ liệu không còn cần thiết, vùng nhớ phải được trả lại đúng cách để hệ thống có thể tái sử dụng.

**Quản lý bộ nhớ thủ công (manual memory management)** là cách tổ chức trong đó mã chương trình hoặc thành phần được chỉ định chịu trách nhiệm quyết định khi nào vùng nhớ được cấp phát, ai sở hữu vùng đó và khi nào phải giải phóng. Allocator vẫn thực hiện công việc cấp/thu hồi khối ở mức thấp; phần “thủ công” nằm ở trách nhiệm quản lý vòng đời và ghép đúng thao tác cấp phát với thao tác giải phóng.

Bài thuộc chương **Vòng đời bộ nhớ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Vì vậy, các nguyên tắc dưới đây áp dụng cho thư viện, hệ điều hành, firmware, dịch vụ, ứng dụng native và những môi trường thực thi khác nhau.

Sau bài này, người học có thể:

- Mô tả vòng đời của một vùng nhớ từ lúc cấp phát đến khi giải phóng.
- Ghép đúng thao tác cấp phát và giải phóng theo hợp đồng của allocator.
- Phân biệt vòng đời đối tượng với vòng đời vùng lưu trữ.
- Xác định ownership, borrowing và thời điểm chuyển quyền sở hữu.
- Thiết kế cleanup cho đường đi bình thường, lỗi, hủy và kết thúc sớm.
- Nhận diện memory leak, double free, use-after-free, invalid free và lỗi giải phóng sai allocator.
- Hiểu các vấn đề khi nhiều luồng cùng truy cập hoặc giải phóng vùng nhớ.

## 2. Vòng đời cơ bản của một vùng nhớ

Một vùng nhớ được quản lý thủ công thường trải qua các giai đoạn:

1. **Yêu cầu cấp phát:** chương trình xác định kích thước, alignment và loại vùng nhớ cần dùng.
2. **Nhận vùng nhớ:** allocator trả về địa chỉ hợp lệ hoặc báo không thể cấp phát.
3. **Khởi tạo:** chương trình thiết lập trạng thái ban đầu cho dữ liệu/đối tượng.
4. **Sử dụng:** các thành phần được phép truy cập dữ liệu trong giới hạn và thời gian hợp lệ.
5. **Kết thúc sử dụng:** không còn thao tác nào được phép phụ thuộc vào vùng đó.
6. **Giải phóng:** chủ sở hữu trả vùng nhớ về đúng allocator hoặc memory domain.
7. **Tái sử dụng:** allocator có thể cấp lại khối đó cho một yêu cầu khác.

~~~mermaid
stateDiagram-v2
    [*] --> Unallocated
    Unallocated --> Allocated: yêu cầu cấp phát thành công
    Allocated --> Initialized: khởi tạo dữ liệu/đối tượng
    Initialized --> InUse: bắt đầu sử dụng
    InUse --> InUse: đọc / ghi hợp lệ
    InUse --> ReadyToRelease: kết thúc mọi lần sử dụng
    ReadyToRelease --> Released: giải phóng đúng allocator
    Released --> Reusable: allocator ghi nhận vùng trống
    Reusable --> Allocated: cấp lại cho yêu cầu khác
    Allocated --> Unallocated: cấp phát thất bại / không có vùng
~~~

Sơ đồ thể hiện vòng đời khái niệm. Trong một số mô hình, allocator cấp vùng đã được zero; trong mô hình khác, vùng nhận được chứa dữ liệu chưa khởi tạo. Có hệ thống tách bước tạo đối tượng khỏi cấp vùng nhớ; có hệ thống gộp hai thao tác. Hợp đồng của nền tảng quyết định chi tiết.

Điều quan trọng là **không giải phóng khi vẫn còn người dùng hợp lệ**, và **không tiếp tục sử dụng sau khi vùng đã được giải phóng**.

## 3. “Thủ công” không có nghĩa allocator không tự làm việc

Manual memory management thường bị hiểu nhầm là chương trình tự tìm từng byte RAM. Trên thực tế, chương trình thường yêu cầu một allocator cấp một khối có kích thước phù hợp. Allocator quản lý free list, size class, pool, page hoặc nguồn vùng nhớ khác.

Phần thủ công là trách nhiệm của mã gọi:

- Chọn thời điểm cấp phát.
- Theo dõi vùng nào đã được cấp.
- Xác định thành phần sở hữu vùng.
- Bảo đảm không truy cập ngoài lifetime.
- Gọi đúng thao tác giải phóng.
- Xử lý lỗi cấp phát và các đường thoát sớm.

Một hệ thống có thể kết hợp nhiều cơ chế: vùng tĩnh được giữ suốt vòng đời chương trình, stack được quản lý theo lời gọi, heap được cấp phát thủ công, pool được quản lý theo nhóm, còn một số đối tượng khác do garbage collector hoặc runtime thu hồi. Vì vậy, không nên gắn toàn bộ chương trình vào một nhãn duy nhất.

## 4. Ghép cặp cấp phát và giải phóng

Nguyên tắc cốt lõi là **mỗi vùng được cấp phải được trả về bằng thao tác giải phóng tương thích với cách nó được cấp**, đúng memory domain và đúng số lần theo hợp đồng API.

| Cách cấp phát khái niệm | Cách kết thúc tương ứng | Điều cần bảo đảm |
| --- | --- | --- |
| Cấp khối từ allocator tổng quát | Trả khối về cùng allocator tương ứng | Địa chỉ đúng, chưa được giải phóng trước đó. |
| Cấp đối tượng từ object pool | Trả slot về đúng pool | Slot thuộc pool đó và không còn được sử dụng. |
| Cấp vùng từ arena/region | Giải phóng/reset arena theo hợp đồng | Không còn đối tượng nào trong vùng được truy cập. |
| Cấp mảng/khối có quy tắc riêng | Dùng thao tác release tương ứng | Khớp loại allocation và metadata cần thiết. |
| Cấp bộ nhớ từ API hệ điều hành/thiết bị | Dùng API unmap/release tương ứng | Đúng handle, kích thước, địa chỉ và miền quản lý nếu API yêu cầu. |

Một số họ API có các cặp khác nhau cho vùng đơn và vùng mảng, hoặc yêu cầu chỉ định kích thước/alignment khi giải phóng. Một vùng lấy từ pool A không được tự ý trả cho allocator B chỉ vì cả hai đều quản lý bộ nhớ.

### 4.1. Ví dụ ghép cặp ở mức khái niệm

~~~text
vùng = allocator_A.allocate(kích_thước)
nếu vùng không hợp lệ:
    xử lý lỗi cấp phát
ngược lại:
    khởi_tạo(vùng)
    sử_dụng(vùng)
    kết_thúc_đối_tượng_nếu_cần(vùng)
    allocator_A.release(vùng)
~~~

Tên thao tác trong ví dụ là mã giả, không phải API của một ngôn ngữ cụ thể. Điểm quan trọng là cùng một memory domain được dùng cho cả hai đầu của cặp.

### 4.2. Những trường hợp không được giải phóng

Không được gọi thao tác giải phóng tùy tiện với:

- Địa chỉ của biến/vùng tĩnh không được allocator cấp.
- Vùng stack thuộc quản lý tự động của cơ chế gọi hàm.
- Con trỏ trỏ vào giữa một khối thay vì địa chỉ allocation được hợp đồng yêu cầu.
- Địa chỉ đã được giải phóng trước đó.
- Địa chỉ thuộc allocator hoặc pool khác.
- Vùng ánh xạ/thiết bị cần thao tác unmap hoặc release riêng.

API có thể yêu cầu một giá trị null/empty được xử lý đặc biệt, nhưng điều đó không biến mọi địa chỉ không hợp lệ thành đầu vào an toàn. Phải theo đúng hợp đồng của thao tác release.

## 5. Đối tượng và vùng lưu trữ là hai vòng đời khác nhau

Trong một số mô hình, cấp vùng nhớ chỉ tạo ra **storage** đủ lớn và đủ alignment; nó chưa chắc đã khởi tạo một đối tượng có trạng thái hợp lệ. Tương tự, kết thúc đối tượng và trả storage về allocator có thể là hai bước riêng.

Ví dụ khái niệm:

1. Cấp một khối đủ lớn.
2. Khởi tạo đối tượng trong khối.
3. Sử dụng đối tượng.
4. Gọi thao tác kết thúc/cleanup đối tượng nếu hợp đồng yêu cầu.
5. Giải phóng khối lưu trữ.

~~~mermaid
flowchart TD
    A["Cấp storage"]
    B["Khởi tạo object"]
    C["Sử dụng object"]
    D["Kết thúc object / cleanup"]
    E["Release storage"]
    A --> B --> C --> D --> E
~~~

Ở một số API, thao tác giải phóng đã gọi phần cleanup đối tượng hoặc thực hiện cả hai bước. Ở API khác, giải phóng chỉ trả vùng byte về allocator. Không được tự suy ra từ tên hàm; cần biết hợp đồng của loại allocation đang dùng.

### 5.1. Vì sao thứ tự quan trọng?

Nếu đối tượng cần đóng một handle, nhả khóa, unregister callback hoặc giải phóng tài nguyên con, những việc đó phải diễn ra khi trạng thái đối tượng và vùng nhớ còn hợp lệ. Trả storage trước rồi mới cố chạy cleanup sẽ dẫn đến truy cập vùng đã giải phóng.

Ngược lại, nếu chỉ kết thúc đối tượng mà không trả storage trong mô hình yêu cầu giải phóng tường minh, vùng nhớ vẫn có thể bị giữ lại và gây leak.

## 6. Ownership: ai chịu trách nhiệm giải phóng?

**Ownership (quyền sở hữu)** xác định thành phần nào chịu trách nhiệm bảo đảm vùng nhớ được giải phóng đúng thời điểm. Một thiết kế rõ ràng thường có một chủ sở hữu chính cho mỗi allocation, ngay cả khi nhiều thành phần được phép đọc hoặc mượn dữ liệu.

Các vai trò thường gặp:

- **Owner:** chịu trách nhiệm kết thúc vòng đời và trả vùng nhớ.
- **Borrower/user:** sử dụng dữ liệu trong thời hạn được owner cho phép, không tự ý giải phóng.
- **Allocator:** quản lý khối vật lý và cung cấp thao tác cấp/thu hồi.
- **Container/manager:** giữ nhiều đối tượng và có thể là owner của các vùng chứa chúng.

Ví dụ, một bộ phân tích nhận buffer từ bộ nhận mạng. Bộ nhận có thể chuyển ownership cho bộ phân tích; sau khi chuyển, bộ nhận không được tiếp tục giải phóng buffer. Bộ phân tích xử lý xong sẽ trả buffer về pool hoặc chuyển ownership tiếp cho thành phần lưu trữ.

### 6.1. Quy tắc một owner

Một quy tắc dễ kiểm soát là mỗi vùng có một owner chịu trách nhiệm release. Những thành phần khác chỉ mượn tham chiếu trong một khoảng thời gian đã xác định.

Điều này không có nghĩa hệ thống không thể có shared ownership. Nhưng nếu nhiều thành phần cùng có quyền giải phóng độc lập, cần một cơ chế phối hợp rõ như reference count, control block hoặc giao thức chuyển quyền. Nếu không, rất dễ xảy ra double free hoặc leak.

### 6.2. Ownership phải được ghi rõ trong hợp đồng

Một API nhận hoặc trả vùng nhớ nên nói rõ:

- Hàm có nhận ownership hay chỉ mượn dữ liệu?
- Hàm trả về vùng mới hay view tới vùng do bên gọi sở hữu?
- Bên nào phải giải phóng?
- Vùng nhớ còn hợp lệ đến khi nào?
- Thao tác nào có thể làm địa chỉ thay đổi?
- Khi lỗi xảy ra, ownership vẫn thuộc bên nào?

Nếu những điều này không rõ, người dùng API rất dễ giải phóng quá sớm hoặc quên release.

## 7. Borrowing, tham chiếu và lifetime

**Borrowing** là việc một thành phần tạm thời sử dụng vùng nhớ do thành phần khác sở hữu. Borrower không được giải phóng vùng đó nếu hợp đồng không chuyển ownership.

Lifetime là khoảng thời gian mà tham chiếu có thể được dùng hợp lệ. Tham chiếu có thể hợp lệ trong lúc hàm gọi đang chạy nhưng không còn hợp lệ sau khi hàm trả về, sau khi owner release hoặc sau khi vùng bị tái cấp phát.

~~~text
Owner tạo buffer
      |
      v
  [ vùng nhớ còn sống ] --------------------+
      |                                     |
      +--> borrower A dùng trong thời hạn  |
      +--> borrower B dùng trong thời hạn  |
                                            |
Owner chờ các borrower kết thúc ------------+
      |
      v
Release vùng nhớ
~~~

Một view/slice hoặc con trỏ không tự giữ vùng nhớ sống. Việc một địa chỉ vẫn còn giá trị số không chứng minh vùng nhớ tại địa chỉ đó còn thuộc đối tượng cũ.

### 7.1. Không trả tham chiếu tới dữ liệu đã hết lifetime

Một lỗi phổ biến là tạo dữ liệu trong một phạm vi có vòng đời ngắn, rồi trả tham chiếu ra ngoài phạm vi đó. Khi vùng lưu trữ hết lifetime, tham chiếu bên ngoài trở thành dangling reference.

Ví dụ khái niệm:

~~~text
hàm tạo_view():
    vùng_tạm = cấp phát()
    view = tham_chiếu(vùng_tạm)
    giải_phóng(vùng_tạm)
    trả_về(view)       # view không còn hợp lệ
~~~

Muốn trả dữ liệu cho bên gọi, cần chuyển ownership, sao chép dữ liệu sang vùng có lifetime đủ dài hoặc trả một handle có cơ chế quản lý vòng đời rõ ràng.

## 8. Chuyển ownership và shared ownership

Có nhiều cách quản lý khi dữ liệu cần đi qua nhiều thành phần:

| Cách | Mô tả | Điều cần kiểm soát |
| --- | --- | --- |
| **Ownership transfer** | Bên A chuyển trách nhiệm release cho bên B. | A không tiếp tục sử dụng/giải phóng sau khi chuyển nếu hợp đồng không cho phép. |
| **Borrowing** | Bên B dùng tạm vùng do A sở hữu. | A phải giữ vùng sống cho đến khi B dùng xong. |
| **Shared ownership** | Nhiều bên cùng giữ quyền sở hữu theo cơ chế phối hợp. | Xác định thời điểm tham chiếu cuối cùng kết thúc và tránh chu trình tham chiếu. |
| **Copying** | Tạo vùng độc lập chứa bản sao dữ liệu. | Tốn bộ nhớ/thời gian nhưng vòng đời ít phụ thuộc nhau hơn. |
| **Handle/lease** | Cấp một định danh hoặc quyền sử dụng có thời hạn. | Kiểm tra tính hợp lệ, thu hồi và thời điểm hết hạn. |

### 8.1. Reference counting

Một cách triển khai shared ownership là đếm số tham chiếu đang giữ đối tượng. Khi một bên nhận quyền sở hữu, bộ đếm tăng; khi một bên nhả quyền, bộ đếm giảm. Khi bộ đếm về 0, đối tượng có thể được kết thúc và vùng nhớ được giải phóng.

~~~mermaid
flowchart TD
    A["Tạo đối tượng<br/>refcount = 1"]
    B["Thành phần khác giữ tham chiếu<br/>refcount = 2"]
    C["Một thành phần nhả tham chiếu<br/>refcount = 1"]
    D["Tham chiếu cuối cùng được nhả<br/>refcount = 0"]
    E["Cleanup và release"]
    A --> B --> C --> D --> E
~~~

Reference counting cần xử lý an toàn khi nhiều luồng cùng tăng/giảm bộ đếm. Nó cũng có thể không thu hồi được chu trình tham chiếu nếu các đối tượng giữ lẫn nhau và không còn đường tham chiếu từ bên ngoài. Một số hệ thống dùng weak reference hoặc cơ chế phát hiện chu trình để giải quyết.

### 8.2. Ownership transfer không phải copy

Khi chuyển ownership, dữ liệu thường vẫn ở cùng vùng nhớ; chỉ trách nhiệm quản lý được chuyển. Khi copy, một vùng mới được tạo và nội dung được sao chép. Hai thao tác có chi phí và ngữ nghĩa khác nhau. Chọn sai có thể gây giải phóng hai lần hoặc tạo bản sao không cần thiết.

## 9. Cleanup trên mọi đường đi của chương trình

Một vùng nhớ có thể được cấp phát rồi chương trình rời khỏi hàm hoặc tác vụ qua nhiều đường:

- Hoàn thành bình thường.
- Gặp lỗi và trả kết quả thất bại.
- Có nhánh điều kiện thoát sớm.
- Nhận yêu cầu hủy (cancellation).
- Phát sinh ngoại lệ hoặc lỗi không đồng bộ.
- Timeout hoặc tiến trình bị chấm dứt.

Nếu release chỉ nằm ở cuối đường đi bình thường, những đường khác có thể làm rò rỉ vùng nhớ hoặc tài nguyên liên quan.

### 9.1. Mô hình một điểm cleanup

Một cách tổ chức là tập trung các nhánh xử lý về một điểm cleanup chung:

~~~text
buffer = allocate(size)
nếu cấp phát thất bại:
    trả lỗi

kết_quả = xử_lý(buffer)
nếu xử lý thất bại:
    đi tới cleanup

cleanup:
    kết thúc đối tượng nếu cần
    release(buffer)
    trả kết quả
~~~

Đây là mã giả mô tả ý tưởng. Mỗi nhánh phải bảo đảm không release vùng chưa được cấp, và không bỏ qua cleanup sau khi đã nhận ownership.

### 9.2. Scope guard, defer và cơ chế tương đương

Một số môi trường cung cấp cơ chế tự động chạy cleanup khi rời phạm vi, chẳng hạn scope guard, defer, destructor hoặc cấu trúc quản lý tài nguyên. Những cơ chế này giúp gắn thao tác release với lifetime của một phạm vi và giảm nguy cơ quên cleanup.

Tên và thời điểm thực thi phụ thuộc môi trường. Chúng cũng không nhất thiết chạy khi tiến trình bị kết thúc cưỡng bức, máy mất nguồn hoặc runtime gặp lỗi nghiêm trọng. Vì vậy, không nên coi cleanup theo scope là bảo đảm cho mọi loại gián đoạn.

### 9.3. Cleanup lồng nhau theo thứ tự ngược

Nếu tài nguyên B phụ thuộc vào tài nguyên A, thường phải kết thúc B trước khi release A. Ví dụ, một view phụ thuộc buffer; view cần ngừng sử dụng trước khi buffer được giải phóng. Một đối tượng có handle tới tài nguyên hệ thống cần đóng handle trước khi vùng chứa trạng thái của đối tượng bị release.

## 10. Xử lý lỗi cấp phát và lỗi xử lý

Yêu cầu cấp phát có thể thất bại vì hết bộ nhớ, vượt giới hạn, allocator không tìm được khối phù hợp hoặc hệ thống từ chối cấp tài nguyên. Chương trình cần xác định hành vi khi đó:

- Trả lỗi cho bên gọi.
- Dùng vùng dự phòng có giới hạn.
- Giảm kích thước hoặc xử lý theo từng khối.
- Từ chối yêu cầu mới và áp dụng backpressure.
- Kết thúc tác vụ/tiến trình nếu không thể tiếp tục an toàn.

Không được sử dụng địa chỉ chưa được cấp thành công. Tương tự, nếu bước khởi tạo thất bại sau khi storage đã được cấp, phải release storage theo đúng hợp đồng dù đối tượng chưa hoàn tất.

### 10.1. Bảo toàn ownership khi một thao tác thất bại

Giả sử thành phần A chuyển buffer cho B. Nếu B không thể tiếp nhận vì queue đầy, hợp đồng cần nói rõ:

- B đã nhận ownership rồi và sẽ release khi từ chối; hay
- A vẫn sở hữu buffer và phải release hoặc thử lại.

Nếu cả hai bên đều nghĩ bên kia chịu trách nhiệm, buffer bị leak. Nếu cả hai cùng release, có thể xảy ra double free. Mọi thao tác chuyển ownership cần xác định rõ điểm chuyển giao và kết quả khi thất bại.

### 10.2. Reallocation và lỗi mở rộng

Một thao tác mở rộng vùng có thể cần cấp vùng mới, chuyển dữ liệu rồi release vùng cũ. Nếu cấp vùng mới thất bại, nhiều API giữ nguyên vùng cũ; một số API có hợp đồng khác. Cần kiểm tra kết quả trước khi ghi đè địa chỉ cũ.

~~~text
old_region = current_region
new_region = resize_or_allocate(old_region, new_size)

nếu thao tác thất bại theo hợp đồng:
    tiếp tục dùng old_region nếu nó vẫn còn hợp lệ
ngược lại:
    cập nhật owner sang new_region
    không dùng old_region nữa nếu API đã release nó
~~~

Không được giả định mọi hàm resize có cùng quy tắc khi thất bại hoặc khi vùng được di chuyển.

## 11. Các lỗi quản lý bộ nhớ thủ công thường gặp

| Lỗi | Nguyên nhân | Hậu quả có thể có |
| --- | --- | --- |
| **Memory leak** | Không release vùng sau khi hết sử dụng hoặc mất dấu owner. | Bộ nhớ sử dụng tăng dần, cuối cùng cạn tài nguyên. |
| **Double free** | Nhiều đường code hoặc nhiều owner cùng release một vùng. | Metadata allocator hỏng, crash hoặc hành vi không xác định theo nền tảng. |
| **Use-after-free** | Tiếp tục đọc/ghi sau khi release. | Dữ liệu sai, crash hoặc truy cập đối tượng mới đã tái sử dụng vùng cũ. |
| **Invalid free** | Release địa chỉ không phải allocation hợp lệ hoặc không đúng allocator. | Lỗi allocator, hỏng heap hoặc chấm dứt tiến trình. |
| **Mismatched allocation/deallocation** | Dùng sai cặp API, sai pool hoặc sai memory domain. | Cleanup không đầy đủ, hỏng metadata hoặc lỗi runtime. |
| **Dangling reference** | Tham chiếu sống lâu hơn vùng được tham chiếu. | Truy cập vùng không còn hợp lệ. |
| **Uninitialized read** | Đọc dữ liệu trước khi khởi tạo. | Kết quả không xác định hoặc rò rỉ dữ liệu cũ. |
| **Premature release** | Release khi borrower hoặc callback vẫn có thể truy cập. | Use-after-free, race hoặc crash. |

### 11.1. Leak và use-after-free là hai hướng đối lập

Memory leak xảy ra khi vùng vẫn được giữ dù không còn cần và không còn đường release. Use-after-free xảy ra khi vùng đã được trả lại nhưng một thành phần vẫn tiếp tục truy cập.

Một thiết kế ownership rõ ràng giúp tránh cả hai: owner phải release đúng lúc, nhưng chỉ sau khi tất cả người dùng hợp lệ đã kết thúc.

### 11.2. Double free không phải lúc nào cũng xuất hiện ngay

Allocator có thể phát hiện double free ngay lúc thao tác, nhưng cũng có thể chỉ phát hiện sau đó khi cấu trúc free list bị sử dụng. Vì vậy, crash xảy ra trong allocator không nhất thiết có nghĩa lỗi bắt đầu ở chính dòng release cuối cùng; vùng nhớ có thể đã bị ghi hỏng trước đó.

## 12. Kích thước, alignment và loại allocation

Một cặp cấp phát/giải phóng có thể phụ thuộc vào:

- Kích thước yêu cầu.
- Alignment.
- Loại vùng (đơn, mảng, raw storage, đối tượng).
- Allocator hoặc pool đã cấp.
- Memory domain, arena hoặc thiết bị.
- Metadata cần cung cấp khi release.

Ví dụ, API có thể yêu cầu kích thước và alignment tương ứng khi trả vùng; API khác chỉ nhận địa chỉ vì metadata đã được lưu trong allocator. Một allocation mảng có thể cần cleanup cho từng phần tử trước khi trả toàn bộ storage; một vùng raw bytes có thể không có bước hủy đối tượng.

Không nên giải phóng một vùng theo kích thước tự suy ra từ dữ liệu hiện tại nếu hợp đồng yêu cầu kích thước ban đầu. Cần lưu metadata hoặc dùng abstraction đảm bảo cặp thao tác khớp nhau.

### 12.1. Kiểm tra overflow trước cấp phát

Nếu yêu cầu N phần tử, mỗi phần tử S byte, kích thước cơ bản là:

\[
total = N \times S
\]

Phép nhân có thể overflow. Trước khi cấp phát, cần kiểm tra:

~~~text
nếu S != 0 và N > MAX / S:
    từ chối kích thước
ngược lại:
    total = N * S
    yêu cầu cấp phát total byte
~~~

Nếu có header, padding hoặc phần phụ thêm, phép cộng cũng cần kiểm tra overflow. Một kích thước bị tính nhỏ hơn thực tế có thể dẫn đến ghi vượt vùng sau khi cấp phát.

## 13. Giải phóng không có nghĩa dữ liệu đã bị xóa

Thao tác release thường cho allocator biết vùng nhớ có thể được tái sử dụng. Nó không nhất thiết xóa các byte cũ và cũng không nhất thiết trả ngay RAM về hệ điều hành.

Sau release:

- Con trỏ/tham chiếu cũ không còn được dùng để truy cập đối tượng cũ.
- Allocator có thể ghi metadata vào vùng vừa giải phóng.
- Dữ liệu cũ có thể còn lại cho đến khi bị ghi đè hoặc xóa.
- Khối có thể được cấp lại cho yêu cầu khác.
- Bộ nhớ vật lý/ảo có thể vẫn được allocator giữ để tái sử dụng.

Nếu vùng từng chứa mật khẩu, khóa, token hoặc dữ liệu nhạy cảm, hệ thống cần chính sách xóa phù hợp trước khi trả vùng về miền có thể được thành phần khác sử dụng. Việc xóa phải được thực hiện theo cách mà compiler/runtime hoặc allocator không loại bỏ ngoài ý muốn, và cần tuân thủ đặc tính của nền tảng.

Không phải mọi dữ liệu đều cần xóa trước khi release; việc xóa có chi phí. Quyết định phụ thuộc mức nhạy cảm và ranh giới tin cậy.

## 14. Quản lý thủ công trong môi trường đa luồng

Khi nhiều luồng cùng tham chiếu một vùng, owner phải biết **thời điểm cuối cùng không còn luồng nào sử dụng**. Nếu release khi một luồng khác vẫn đang đọc/ghi, lỗi use-after-free hoặc data race có thể xảy ra.

Một số cách phối hợp:

- Chỉ một luồng sở hữu và các luồng khác mượn trong thời hạn có đồng bộ.
- Chuyển ownership qua queue có quy tắc rõ.
- Dùng reference counting an toàn luồng.
- Dùng lock để bảo vệ cả việc truy cập lẫn thời điểm release.
- Dùng epoch/hazard pointer hoặc cơ chế trì hoãn thu hồi trong cấu trúc dữ liệu đồng thời phù hợp.

~~~mermaid
sequenceDiagram
    participant O as Owner
    participant A as Luồng A
    participant B as Luồng B
    O->>A: Cho phép mượn vùng
    O->>B: Cho phép mượn vùng
    A->>A: Đọc dữ liệu
    B->>B: Đọc dữ liệu
    A-->>O: Kết thúc sử dụng
    B-->>O: Kết thúc sử dụng
    O->>O: Xác nhận không còn borrower
    O->>O: Release vùng
~~~

Sơ đồ mô tả giao thức mượn có phối hợp. Nếu một borrower có thể bị treo hoặc callback chưa hoàn tất, owner phải có cơ chế timeout/cancel nhưng không được release chỉ vì hết thời gian chờ nếu borrower vẫn có thể truy cập.

### 14.1. Callback và tác vụ bất đồng bộ

Một lỗi khó phát hiện xảy ra khi hàm đăng ký callback giữ con trỏ tới dữ liệu cục bộ, sau đó hàm đăng ký trả về và giải phóng dữ liệu trước khi callback được gọi. Khi callback chạy, nó truy cập vùng đã hết lifetime.

Với tác vụ bất đồng bộ, phải xác định dữ liệu được copy, chuyển ownership hay mượn đến khi future/promise/event hoàn tất. “Đã gửi yêu cầu” không có nghĩa “đã dùng xong dữ liệu”.

## 15. Quản lý thủ công và cơ chế thu hồi tự động

Quản lý thủ công và thu hồi tự động là hai cách tổ chức trách nhiệm vòng đời:

| Tiêu chí | Quản lý thủ công | Thu hồi tự động |
| --- | --- | --- |
| Ai quyết định thời điểm thu hồi? | Mã hoặc owner được chỉ định. | Runtime/collector hoặc cơ chế vùng nhớ tự động. |
| Độ chính xác thời điểm | Có thể xác định rõ nếu thiết kế đúng. | Có thể phụ thuộc chu kỳ hoặc chính sách thu hồi. |
| Rủi ro điển hình | Leak, double free, use-after-free, mismatch. | Giữ tham chiếu không cần thiết, áp lực heap, thời điểm thu hồi không dự đoán. |
| Tài nguyên ngoài bộ nhớ | Cần cleanup rõ ràng. | Thường vẫn cần cleanup tường minh hoặc cơ chế quản lý tài nguyên riêng. |
| Chi phí | Có thể thấp và kiểm soát được, nhưng yêu cầu kỷ luật. | Có chi phí theo dõi/thu hồi; giảm một số lỗi lifetime. |

Một runtime có garbage collector vẫn có thể cần quản lý tường minh đối với file, socket, khóa, thiết bị hoặc vùng nhớ native. Ngược lại, một chương trình quản lý heap thủ công vẫn có thể dùng stack, pool hoặc vùng tĩnh được quản lý theo cơ chế khác.

Không nên hiểu manual management luôn nhanh hơn hoặc garbage collection luôn an toàn hơn. Hiệu năng và độ an toàn phụ thuộc workload, cách thiết kế, implementation và yêu cầu thời gian thực.

## 16. Tái sử dụng vùng nhớ và object pool

Một pool có thể giữ sẵn các slot để đối tượng được tạo/hủy lặp lại mà không cần gọi allocator tổng quát mỗi lần. Khi đối tượng kết thúc, owner trả slot về pool; yêu cầu sau có thể nhận lại slot đó.

Điều này làm cho vòng đời logic của đối tượng khác với vòng đời vùng lưu trữ:

- Storage của slot có thể tồn tại suốt vòng đời pool.
- Đối tượng A trong slot có thể kết thúc.
- Slot được khởi tạo lại để chứa đối tượng B.
- Địa chỉ vật lý có thể giống nhau nhưng identity và lifetime của đối tượng đã khác.

Do đó, một tham chiếu cũ đến đối tượng A không trở nên hợp lệ chỉ vì cùng địa chỉ hiện đang chứa đối tượng B. Đây là một nguồn lỗi stale reference và ABA trong một số cấu trúc đồng thời.

Pool nên xác định rõ trạng thái slot, cách khởi tạo lại, cách trả slot, giới hạn số lượng và cách xử lý khi hết chỗ. Không được để hai owner cùng trả một slot.

## 17. Chẩn đoán lỗi vòng đời bộ nhớ

Khi có crash, bộ nhớ tăng bất thường hoặc dữ liệu bị hỏng, cần xác định:

| Câu hỏi | Mục tiêu |
| --- | --- |
| Allocation được tạo ở đâu? | Tìm nguồn cấp phát và kích thước ban đầu. |
| Allocator/memory domain nào sở hữu vùng? | Kiểm tra thao tác release có khớp không. |
| Owner hiện tại là ai? | Xác định thành phần chịu trách nhiệm release. |
| Những thành phần nào đang borrow? | Tìm tham chiếu có thể còn hoạt động. |
| Đường đi nào kết thúc lifetime? | Kiểm tra success, error, cancel, timeout và exception. |
| Release đã xảy ra bao nhiêu lần? | Phát hiện double free hoặc release trùng. |
| Có thao tác nào sau release không? | Tìm use-after-free và stale reference. |
| Vùng có được khởi tạo/xóa theo yêu cầu không? | Phát hiện uninitialized read hoặc dữ liệu nhạy cảm còn sót. |

### Công cụ và kỹ thuật hỗ trợ

Tùy nền tảng, có thể dùng:

- Debug allocator hoặc heap checker để phát hiện metadata hỏng.
- Canary/guard region để nhận diện ghi vượt vùng.
- Address sanitizer hoặc công cụ tương tự để phát hiện use-after-free, overflow và một số lỗi truy cập.
- Leak detector để tìm vùng không được thu hồi.
- Allocation tracing để liên kết cấp phát với release.
- Thống kê pool/arena để theo dõi slot đang dùng, slot trống và peak usage.
- Log ownership transfer và mã định danh allocation trong môi trường cần truy vết.

Các công cụ này có giới hạn và có thể thay đổi timing/memory layout. Kết quả cần được đối chiếu với hợp đồng allocator và đường đi thực tế của chương trình.

## 18. Ví dụ xuyên suốt: xử lý một buffer có nhiều nhánh lỗi

Giả sử một thành phần nhận dữ liệu, cấp buffer, giải mã và chuyển kết quả cho thành phần lưu trữ:

~~~text
buffer = pool.acquire(required_size)
nếu buffer không có:
    trả lỗi quá tải

ownership = thành_phần_hiện_tại

nếu đọc dữ liệu thất bại:
    pool.release(buffer)
    trả lỗi

nếu giải mã thất bại:
    pool.release(buffer)
    trả lỗi

nếu lưu trữ chấp nhận buffer:
    chuyển ownership cho thành_phần_lưu_trữ
    thành_phần_hiện_tại không release nữa
ngược lại:
    pool.release(buffer)
    trả lỗi
~~~

Ví dụ cho thấy mọi đường đi sau khi acquire đều phải có quyết định ownership:

- Khi đọc hoặc giải mã lỗi, thành phần hiện tại vẫn là owner nên phải release.
- Khi lưu trữ nhận ownership thành công, thành phần hiện tại không được release.
- Nếu lưu trữ từ chối, ownership vẫn thuộc thành phần hiện tại và cần release hoặc thử lại theo chính sách.

~~~mermaid
flowchart TD
    A["Acquire buffer"]
    B{"Cấp phát thành công?"}
    C["Đọc dữ liệu"]
    D{"Đọc thành công?"}
    E["Giải mã"]
    F{"Giải mã thành công?"}
    G["Chuyển ownership cho storage"]
    H{"Storage nhận?"}
    R["Owner hiện tại release về pool"]
    X["Trả lỗi"]
    Z["Storage quản lý lifetime tiếp"]
    A --> B
    B -->|"Không"| X
    B -->|"Có"| C --> D
    D -->|"Không"| R --> X
    D -->|"Có"| E --> F
    F -->|"Không"| R
    F -->|"Có"| G --> H
    H -->|"Có"| Z
    H -->|"Không"| R
~~~

Trong triển khai thực tế, thao tác release cũng có thể thất bại hoặc có điều kiện riêng; khi đó phải theo hợp đồng API. Mã giả chỉ minh họa luồng ownership và cleanup.

## 19. Những nhầm lẫn thường gặp

**“Allocator tự cấp và thu hồi nên ứng dụng không cần theo dõi.”** Không. Trong mô hình thủ công, ứng dụng hoặc owner vẫn phải quyết định lifetime và gọi đúng thao tác release.

**“Giải phóng vùng nhớ là xóa dữ liệu.”** Không. Release thường chỉ trả khối về allocator; byte cũ có thể còn lại hoặc bị metadata ghi đè.

**“Chỉ cần gọi free ở cuối hàm.”** Không. Cần xét mọi đường thoát, chuyển ownership, callback và borrower còn hoạt động.

**“Mọi con trỏ đều có thể được giải phóng.”** Không. Chỉ vùng được cấp theo hợp đồng tương ứng mới được release bằng thao tác phù hợp; địa chỉ stack, static, interior pointer hoặc vùng thuộc allocator khác không hợp lệ.

**“Một vùng có nhiều tham chiếu thì có thể giải phóng khi một tham chiếu không dùng nữa.”** Không. Phải xác nhận không còn borrower hoặc cơ chế shared ownership còn hiệu lực.

**“Kết thúc đối tượng và giải phóng storage luôn là một thao tác.”** Không. Một số mô hình tách cleanup đối tượng khỏi release vùng lưu trữ.

**“Chuyển con trỏ cho thành phần khác là đã chuyển ownership.”** Không. Việc chuyển quyền phải được quy định rõ trong hợp đồng; nếu không, hai bên có thể cùng release hoặc không bên nào release.

**“Cleanup theo scope luôn chạy khi chương trình dừng.”** Không. Chấm dứt cưỡng bức, crash nghiêm trọng, reset hoặc mất nguồn có thể bỏ qua cleanup ở cấp ứng dụng/runtime.

## 20. Tình huống tự kiểm tra

**Tình huống A — Sai allocator.** Một vùng được cấp từ pool A nhưng thành phần khác trả nó về allocator tổng quát B. Vì sao nguy hiểm? **Vì metadata và quy tắc quản lý thuộc pool A; release qua B có thể làm hỏng cấu trúc hoặc gây lỗi.**

**Tình huống B — Hai owner.** A và B cùng nghĩ mình sở hữu một buffer và đều release khi hoàn tất. Lỗi gì có thể xảy ra? **Double free.** Cần quy định một owner hoặc dùng shared ownership có phối hợp.

**Tình huống C — Borrower còn hoạt động.** Owner release buffer trong khi callback đang đọc buffer. Lỗi gì có thể xảy ra? **Use-after-free.** Owner phải chờ callback hoàn tất hoặc hủy theo cơ chế bảo đảm không còn truy cập.

**Tình huống D — Nhánh lỗi.** Chương trình cấp buffer, giải mã thất bại và trả lỗi mà không release. Đây là lỗi gì? **Memory leak**, vì vùng đã cấp không còn đường trả về allocator.

**Tình huống E — Pool reuse.** Slot chứa đối tượng A được trả về pool rồi cấp cho đối tượng B tại cùng địa chỉ. Một tham chiếu cũ vẫn trỏ đến địa chỉ đó. Tham chiếu có hợp lệ với B không? **Không.** Địa chỉ giống nhau không làm lifetime/identity của đối tượng cũ tiếp tục.

**Tình huống F — Cleanup và storage.** Đối tượng cần đóng một handle trước khi vùng nhớ được release. Thứ tự nào đúng? **Đóng/cleanup đối tượng khi storage còn hợp lệ, sau đó mới release storage**, trừ khi API đã gộp hai thao tác.

**Tình huống G — Mất nguồn.** Thiết bị mất điện trước khi hàm cleanup chạy. Có thể dựa vào thao tác release để bảo đảm dữ liệu được lưu không? **Không.** Release bộ nhớ không bảo đảm dữ liệu bền vững; dữ liệu cần được ghi theo cơ chế lưu trữ chịu gián đoạn.

## 21. Ghi nhớ

Quản lý bộ nhớ thủ công đặt trách nhiệm vòng đời lên mã chương trình hoặc owner được chỉ định. Mỗi vùng cần được cấp và release theo đúng allocator/memory domain, đúng loại allocation và đúng số lần. **Ownership** xác định ai chịu trách nhiệm release; **borrowing** cho phép sử dụng tạm trong lifetime; **ownership transfer** chuyển trách nhiệm; **shared ownership** cần cơ chế phối hợp rõ ràng.

Hãy kết thúc đối tượng và cleanup tài nguyên trước khi trả storage nếu hợp đồng yêu cầu; bảo đảm mọi nhánh lỗi, hủy và thoát sớm đều có đường xử lý ownership. Trước khi release, xác nhận không còn borrower hoặc callback có thể truy cập. Các nguyên tắc này giúp tránh leak, double free, use-after-free và lỗi ghép cặp, áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
