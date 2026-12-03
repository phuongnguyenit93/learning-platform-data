# Con trỏ treo, dùng sau giải phóng và giải phóng lặp

Một vùng nhớ được cấp phát có thời gian sống (lifetime). Khi vùng nhớ được giải phóng, quyền sử dụng vùng đó kết thúc và allocator có thể tái sử dụng nó cho một mục đích khác. Tuy nhiên, các biến con trỏ hoặc tham chiếu từng trỏ đến vùng nhớ ấy có thể vẫn giữ nguyên giá trị địa chỉ cũ. Chúng trở thành **con trỏ treo** (dangling pointer) hoặc tham chiếu không còn hợp lệ. Nếu chương trình tiếp tục đọc, ghi hoặc gọi thao tác qua địa chỉ đó, nó có thể gặp lỗi **dùng sau giải phóng** (use-after-free). Nếu cùng một vùng nhớ bị giải phóng nhiều lần, chương trình gặp lỗi **giải phóng lặp** (double free).

Ba vấn đề này liên quan chặt chẽ nhưng không đồng nghĩa. Con trỏ treo mô tả trạng thái tham chiếu đã mất hiệu lực; use-after-free là hành vi sử dụng tham chiếu đó sau khi lifetime kết thúc; double free là hành vi yêu cầu thu hồi cùng một vùng nhớ nhiều lần. Chúng có thể gây crash, hỏng dữ liệu, lỗi khó tái hiện và lỗ hổng bảo mật.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này nói về runtime của chương trình và phần mềm nói chung, **độc lập với một ngôn ngữ lập trình cụ thể**. Ví dụ dùng con trỏ và allocator ở mức khái niệm; cùng vấn đề có thể xuất hiện với tham chiếu, handle, iterator, view hoặc bất kỳ giá trị nào dùng để truy cập một tài nguyên đã hết thời gian sống.

## 1. Vòng đời của một vùng nhớ

### 1.1. Các giai đoạn cơ bản

Một vùng nhớ động thường đi qua các giai đoạn:

1. **Chưa cấp phát:** allocator chưa dành block cho đối tượng.
2. **Được cấp phát:** allocator dành một vùng và bên gọi có quyền sử dụng theo hợp đồng.
3. **Đang sử dụng:** chương trình đọc/ghi dữ liệu trong giới hạn và lifetime hợp lệ.
4. **Được giải phóng:** quyền sử dụng của bên gọi kết thúc; allocator có thể đưa block về cấu trúc rảnh hoặc trả vùng lên tầng quản lý bên dưới.
5. **Được tái sử dụng:** cùng vùng địa chỉ có thể được cấp cho một đối tượng hoặc mục đích khác.

~~~text
Chưa cấp phát
     │ allocate
     ▼
Đã cấp phát ───────► Đang sử dụng
     ▲                    │
     │                    │ free / release
     │                    ▼
     └──── tái sử dụng  Đã giải phóng
                          │
                          └──► có thể trả về hệ thống
~~~

Khi vùng nhớ được giải phóng, allocator biết block đó không còn thuộc về bên gọi. Nhưng allocator thường **không thể tự tìm và sửa tất cả biến đang giữ địa chỉ của block**. Những biến đó có thể nằm trong stack, heap, thanh ghi, cấu trúc dùng chung hoặc một tiến trình khác.

### 1.2. Địa chỉ còn tồn tại không có nghĩa đối tượng còn tồn tại

Giả sử một biến p chứa địa chỉ 0x1000. Sau khi vùng nhớ tại địa chỉ đó được giải phóng, giá trị số trong p có thể vẫn là 0x1000. CPU không tự biết địa chỉ ấy từng thuộc một đối tượng đã bị hủy. Việc kiểm tra hợp lệ phụ thuộc mô hình bộ nhớ, runtime, công cụ bảo vệ và trạng thái ánh xạ hiện tại.

~~~text
Trước khi giải phóng:

p ─────────► [ Vùng A đang sống tại 0x1000 ]

Sau khi giải phóng:

p ─────────► [ Địa chỉ 0x1000 ]
              Vùng A đã hết lifetime
              p không còn quyền truy cập A
~~~

Đây là **dangling pointer**. Con trỏ vẫn chứa một địa chỉ có vẻ hợp lệ về mặt số học, nhưng đối tượng mà nó từng đại diện đã không còn tồn tại theo hợp đồng quản lý bộ nhớ.

### 1.3. Lifetime và ownership

Để truy cập bộ nhớ an toàn, cần biết:

- Ai tạo hoặc cấp phát vùng nhớ?
- Thành phần nào sở hữu quyền giải phóng?
- Vùng nhớ được phép dùng đến thời điểm nào?
- Những thành phần nào chỉ mượn hoặc quan sát vùng nhớ?
- Khi đối tượng bị giải phóng, các tham chiếu còn lại được xử lý ra sao?

**Ownership** là quy tắc xác định chủ thể chịu trách nhiệm quản lý lifetime và giải phóng tài nguyên. Nếu quyền sở hữu không rõ ràng, hai lỗi đối lập dễ xuất hiện:

- Không ai giải phóng vùng nhớ: rò rỉ bộ nhớ (memory leak).
- Nhiều chủ thể cùng nghĩ mình sở hữu: giải phóng lặp (double free).

## 2. Con trỏ treo (dangling pointer)

### 2.1. Định nghĩa

**Dangling pointer** là con trỏ hoặc tham chiếu vẫn giữ khả năng biểu diễn một địa chỉ/đối tượng nhưng đối tượng mà nó từng trỏ đến đã hết lifetime, bị thu hồi hoặc không còn hợp lệ theo quy tắc của môi trường.

Con trỏ treo có thể xuất hiện khi:

- Vùng nhớ động được giải phóng nhưng một hay nhiều alias vẫn còn.
- Hàm trả về địa chỉ của dữ liệu cục bộ có lifetime kết thúc cùng hàm.
- Một container thay đổi kích thước và di chuyển vùng lưu trữ, làm tham chiếu cũ mất hiệu lực.
- Một đối tượng bị hủy trong khi callback, iterator hoặc cấu trúc khác vẫn giữ tham chiếu.
- Một tài nguyên bên ngoài bị đóng hoặc thu hồi nhưng handle cũ vẫn được giữ.

### 2.2. Nhiều alias cùng trỏ đến một vùng

Một vùng nhớ có thể được nhiều biến cùng tham chiếu:

~~~text
p ───────┐
         ├────► [ Vùng A ]
q ───────┘
~~~

Nếu p là chủ sở hữu và giải phóng vùng A, q không tự động bị cập nhật. q trở thành dangling pointer. Việc đặt p = null chỉ thay đổi biến p; nó không sửa q hoặc các alias khác.

~~~text
Sau khi giải phóng qua p:

p = null

q ─────────► địa chỉ cũ của vùng A (đã hết lifetime)
~~~

Vì vậy, **xóa hoặc đặt null một biến con trỏ không chứng minh mọi tham chiếu khác đã an toàn**. Cần quy tắc ownership và lifetime cho toàn bộ các alias.

### 2.3. Con trỏ treo không nhất thiết gây lỗi ngay

Một địa chỉ cũ có thể vẫn nằm trong vùng địa chỉ được ánh xạ và trang nhớ vẫn đang tồn tại. Nếu allocator chưa tái sử dụng block, một lần đọc qua con trỏ treo có thể tình cờ trả về dữ liệu cũ. Điều này không làm thao tác trở nên hợp lệ.

Một chương trình có thể chạy đúng trong nhiều lần thử rồi lỗi khi:

- Tải hệ thống thay đổi.
- Allocator tái sử dụng block theo thứ tự khác.
- Một luồng khác cấp phát dữ liệu mới.
- Bố cục heap thay đổi theo phiên bản hoặc cấu hình.
- Tối ưu hóa làm thay đổi thời điểm và vị trí truy cập.

Đó là lý do lỗi lifetime thường khó tái hiện và khó chẩn đoán chỉ bằng cách nhìn vào một lần chạy.

## 3. Dùng sau giải phóng (use-after-free)

### 3.1. Định nghĩa

**Use-after-free (UAF)** xảy ra khi chương trình tiếp tục sử dụng một vùng nhớ sau khi vùng đó đã được giải phóng. Việc sử dụng có thể là:

- Đọc dữ liệu từ vùng nhớ.
- Ghi dữ liệu vào vùng nhớ.
- Truy cập trường hoặc phần tử thông qua tham chiếu cũ.
- Gọi phương thức hoặc hàm yêu cầu đối tượng vẫn còn sống.
- Dùng địa chỉ cũ làm nguồn cho thao tác sao chép, so sánh hoặc I/O.

UAF là hành vi sai về lifetime ngay cả khi địa chỉ chưa bị ánh xạ lại hoặc nội dung vẫn giống trước khi giải phóng.

### 3.2. Ví dụ cơ bản

~~~text
buffer = allocate(64)
ghi_dữ_liệu(buffer)

free(buffer)

đọc_dữ_liệu(buffer)     // sai: vùng nhớ đã được giải phóng
~~~

Sau lệnh free, biến buffer có thể vẫn chứa địa chỉ cũ. Lệnh đọc sau đó truy cập vùng không còn thuộc quyền sử dụng của chương trình.

Một biến thể nguy hiểm hơn:

~~~text
buffer = allocate(64)
alias = buffer

free(buffer)
buffer = null

ghi_dữ_liệu(alias)      // vẫn là use-after-free
~~~

Đặt biến chủ sở hữu thành null không làm alias mất hiệu lực. Cần bảo đảm mọi alias không còn được sử dụng trước khi vùng nhớ bị giải phóng.

### 3.3. Khi allocator tái sử dụng block

Giả sử vùng A được giải phóng và allocator dùng lại đúng địa chỉ đó cho vùng B:

~~~text
Ban đầu:
p ─────► [ Vùng A: thông tin phiên làm việc ]

Sau free(A):
p ─────► [ Block rảnh ]

Allocator cấp cùng block cho B:
p ─────► [ Vùng B: dữ liệu của yêu cầu khác ]
q ─────► [ Vùng B ]
~~~

Nếu chương trình dùng p, nó có thể đọc hoặc ghi dữ liệu của B dù p được tạo ra để truy cập A. Hậu quả có thể là:

- Đọc nhầm dữ liệu.
- Ghi hỏng đối tượng mới.
- Làm sai cấu trúc allocator hoặc runtime.
- Làm thay đổi trạng thái của thành phần khác.
- Tiết lộ dữ liệu của một người dùng hoặc yêu cầu khác.

Địa chỉ giống nhau không có nghĩa đối tượng giống nhau. **Identity và lifetime của đối tượng không được xác định chỉ bằng giá trị địa chỉ.**

### 3.4. UAF trong môi trường nhiều luồng

Một luồng có thể giải phóng đối tượng trong khi luồng khác vẫn đang đọc hoặc ghi nó:

~~~text
Thread A                         Thread B
--------                         --------
đọc tham chiếu shared
                                 free(shared)
đọc trường của shared
~~~

Nếu không có đồng bộ và quy tắc lifetime, luồng A có thể truy cập đối tượng sau khi luồng B giải phóng. Đây là lỗi phối hợp giữa các luồng, không chỉ là lỗi quên đặt con trỏ thành null.

Giải pháp cần bảo đảm đối tượng không bị thu hồi khi còn reader/writer đang sử dụng, ví dụ dùng ownership rõ ràng, khóa, reference counting an toàn, hazard pointer, epoch-based reclamation hoặc cơ chế quản lý vòng đời phù hợp.

## 4. Giải phóng lặp (double free)

### 4.1. Định nghĩa

**Double free** xảy ra khi cùng một block được giải phóng nhiều lần, hoặc một thao tác giải phóng được thực hiện trên block không còn thuộc quyền sở hữu hợp lệ của bên gọi.

Ví dụ:

~~~text
p = allocate(128)

free(p)
free(p)       // sai: cùng block bị giải phóng lần thứ hai
~~~

Sau lần giải phóng đầu tiên, block đã được allocator đánh dấu rảnh hoặc chuyển sang trạng thái khác. Lần giải phóng thứ hai có thể khiến allocator cập nhật free list/metadata không nhất quán.

### 4.2. Double free do nhiều alias cùng nghĩ mình sở hữu

~~~text
ownerA = allocate(128)
ownerB = ownerA

free(ownerA)
free(ownerB)       // hai biến cùng giải phóng một block
~~~

Vấn đề nằm ở việc sao chép địa chỉ nhưng không xác định rõ ai có quyền giải phóng. ownerB thực chất không phải một owner độc lập; nó chỉ là alias đến cùng block.

### 4.3. Double free do nhiều đường xử lý lỗi

Một hàm có thể giải phóng tài nguyên trong nhánh lỗi, rồi đường cleanup chung lại giải phóng lần nữa:

~~~text
p = allocate(256)

nếu bước_1_thất_bại:
    free(p)
    trả_về_lỗi

cleanup:
    free(p)
~~~

Nếu luồng điều khiển vẫn đi qua cleanup sau khi nhánh lỗi đã gọi free, cùng block có thể bị giải phóng hai lần. Cần thiết kế một điểm cleanup duy nhất hoặc cập nhật trạng thái sở hữu theo cách nhất quán.

### 4.4. Tác động của double free

Allocator thường duy trì metadata để biết block nào đang dùng, block nào rảnh và block nào liên kết với block khác. Giải phóng lặp có thể:

- Chèn cùng một block nhiều lần vào free list.
- Làm hỏng liên kết giữa các block.
- Khiến hai lần cấp phát sau nhận cùng một vùng nhớ.
- Gây ghi đè dữ liệu giữa các đối tượng.
- Kích hoạt kiểm tra lỗi và làm tiến trình bị dừng.

Allocator hiện đại có thể phát hiện một số trường hợp double free bằng metadata, checksum, canary hoặc kiểm tra free list. Tuy nhiên, không nên dựa vào việc allocator sẽ luôn phát hiện và ngăn mọi biến thể.

## 5. Phân biệt ba khái niệm và các lỗi gần nhau

| Khái niệm | Mô tả | Ví dụ |
|---|---|---|
| **Dangling pointer** | Tham chiếu còn giữ địa chỉ nhưng đối tượng đã hết lifetime | q vẫn trỏ đến block sau khi p giải phóng block đó |
| **Use-after-free** | Hành vi truy cập vùng nhớ sau khi giải phóng | Đọc trường qua q sau free(p) |
| **Double free** | Giải phóng cùng block nhiều lần | free(p) rồi free(q) khi cả hai là alias |
| **Use-after-return** | Dùng tham chiếu đến dữ liệu cục bộ sau khi hàm sở hữu nó đã trả về | Hàm trả địa chỉ biến cục bộ |
| **Invalid free** | Giải phóng địa chỉ không phải block hợp lệ hoặc không phải block gốc do allocator quản lý | Giải phóng con trỏ ở giữa payload |
| **Memory leak** | Vùng nhớ không còn cần nhưng không được giải phóng hoặc không thể thu hồi | Mất mọi tham chiếu đến block mà vẫn giữ block đã cấp |

Dangling pointer là trạng thái tham chiếu mất hiệu lực; UAF và double free là các hành vi có thể thực hiện với trạng thái hoặc quyền sở hữu sai. Một chương trình có thể có dangling pointer mà chưa bao giờ dereference nó; khi dereference, lỗi trở thành UAF.

## 6. Vì sao các lỗi này nguy hiểm?

### 6.1. Crash và hành vi khó dự đoán

Truy cập vùng đã giải phóng có thể gây lỗi truy cập nếu page không còn ánh xạ hoặc quyền không cho phép. Nhưng nếu block vẫn nằm trong page hợp lệ, chương trình có thể tiếp tục mà không báo lỗi ngay. Hành vi vì thế phụ thuộc allocator, bố cục bộ nhớ và thời điểm.

### 6.2. Hỏng dữ liệu

Nếu block đã được cấp cho đối tượng mới, một con trỏ cũ có thể ghi vào nội dung của đối tượng mới. Lỗi có thể xuất hiện ở một thành phần khác rất xa nơi UAF xảy ra.

### 6.3. Rò rỉ hoặc tiết lộ dữ liệu

Một UAF có thể khiến chương trình đọc nội dung cũ hoặc nội dung của một đối tượng mới được đặt cùng địa chỉ. Nếu dữ liệu chứa thông tin nhạy cảm, điều này có thể trở thành lỗi bảo mật.

### 6.4. Lỗ hổng bảo mật

Trong một số tình huống, kẻ tấn công có thể tác động đến thứ tự cấp phát để block vừa giải phóng được tái sử dụng cho một cấu trúc khác. Nếu chương trình sau đó dùng con trỏ cũ, dữ liệu do đối tượng mới kiểm soát có thể bị diễn giải như đối tượng cũ.

Hậu quả phụ thuộc chi tiết runtime, allocator, quyền tiến trình và các biện pháp bảo vệ. Có thể dẫn đến crash, rò rỉ thông tin, thay đổi trạng thái hoặc thực thi hành vi ngoài dự kiến. Không phải mọi UAF đều có thể khai thác, nhưng cần xem đây là lỗi có mức độ nghiêm trọng cao.

## 7. Nguyên nhân phổ biến

### 7.1. Ownership không rõ ràng

Nhiều thành phần cùng giữ địa chỉ nhưng không có quy tắc ai là chủ sở hữu. Một thành phần giải phóng trong khi thành phần khác vẫn dùng, hoặc hai thành phần cùng giải phóng.

### 7.2. Lifetime không khớp

Một đối tượng được lưu trong cấu trúc có lifetime dài hơn vùng nhớ mà nó tham chiếu. Ví dụ, cache giữ tham chiếu đến buffer tạm đã được giải phóng sau khi request kết thúc.

### 7.3. Callback và sự kiện chạy muộn

Một callback được đăng ký với đối tượng, nhưng đối tượng bị hủy trước khi callback được gọi. Callback vẫn giữ tham chiếu cũ và dùng nó sau khi lifetime kết thúc.

### 7.4. Container thay đổi vùng lưu trữ

Một cấu trúc dữ liệu có thể di chuyển vùng lưu trữ khi tăng dung lượng. Con trỏ, iterator hoặc view cũ có thể mất hiệu lực dù chương trình chưa gọi free trực tiếp. Đây là lỗi invalidation liên quan đến lifetime và quy tắc của container.

### 7.5. Xử lý lỗi và cleanup thiếu nhất quán

Một nhánh giải phóng tài nguyên nhưng nhánh khác vẫn dùng; hoặc cleanup chung và cleanup cục bộ cùng giải phóng. Các đường return, exception, cancellation và timeout cần tuân theo cùng một quy tắc sở hữu.

### 7.6. Race condition

Một luồng giải phóng trong khi luồng khác đang truy cập; hoặc hai luồng cùng quyết định mình là bên giải phóng cuối cùng. Nếu thao tác cập nhật ownership/reference count không đồng bộ, lifetime có thể kết thúc sớm hoặc giải phóng lặp.

## 8. Nguyên tắc phòng ngừa

### 8.1. Một vùng nhớ cần quy tắc ownership rõ ràng

Với mỗi vùng nhớ, cần xác định:

- Ai cấp phát?
- Ai chịu trách nhiệm giải phóng?
- Thành phần nào được phép mượn hoặc đọc?
- Việc mượn kết thúc khi nào?
- Làm sao biết không còn người dùng nào trước khi giải phóng?

Một mô hình phổ biến là **single ownership**: một chủ thể duy nhất chịu trách nhiệm giải phóng; các thành phần khác chỉ mượn trong thời gian được bảo đảm. Khi chuyển ownership, chủ thể cũ không được tiếp tục giải phóng.

### 8.2. Quản lý tài nguyên theo phạm vi

Khi có thể, gắn lifetime của tài nguyên với phạm vi hoặc đối tượng sở hữu rõ ràng. Khi phạm vi kết thúc, cơ chế cleanup giải phóng đúng một lần.

Các kỹ thuật có thể gồm:

- Resource acquisition is initialization (RAII) hoặc quản lý tài nguyên theo vòng đời đối tượng.
- Scope guard, finally hoặc defer.
- Smart pointer/unique owner.
- Reference counting khi cần chia sẻ lifetime.
- Arena hoặc region allocation khi các đối tượng có vòng đời chung.

Tên và ngữ nghĩa cụ thể phụ thuộc runtime/ngôn ngữ. Mục tiêu là tránh các lệnh giải phóng rời rạc ở nhiều nhánh mà không có một quy tắc ownership nhất quán.

### 8.3. Mượn có thời hạn và không lưu tham chiếu quá lifetime

Một thành phần chỉ mượn vùng nhớ nên biết rõ thời gian mượn kết thúc. Không lưu con trỏ vào cache, callback hoặc cấu trúc sống lâu hơn owner trừ khi có cơ chế kéo dài lifetime.

Nếu cần giữ dữ liệu lâu hơn, hãy:

- Sao chép dữ liệu sang vùng nhớ có lifetime phù hợp.
- Chuyển quyền sở hữu.
- Dùng tham chiếu đếm có cơ chế đồng bộ an toàn.
- Lưu handle/ID ổn định do một thành phần quản lý thay vì giữ địa chỉ trực tiếp.

### 8.4. Làm rõ chuyển quyền sở hữu

Khi một hàm nhận quyền sở hữu vùng nhớ, hợp đồng giao diện nên thể hiện rõ:

- Bên gọi vẫn sở hữu hay đã chuyển quyền?
- Hàm có được phép giải phóng không?
- Kết quả trả về có mang quyền sở hữu mới không?
- Nếu hàm thất bại giữa chừng, ai chịu trách nhiệm cleanup?

Tránh thiết kế API mà cùng một con trỏ có lúc được xem là owner, lúc là borrowed reference mà không có cách phân biệt.

### 8.5. Nulling chỉ là biện pháp phụ

Sau khi giải phóng, đặt biến owner thành null có thể giúp phát hiện một số lần truy cập qua chính biến đó hoặc ngăn giải phóng lặp ở cùng đường mã. Nhưng thao tác này:

- Không sửa alias khác.
- Không phát hiện mọi tham chiếu ẩn trong container hoặc callback.
- Không giải quyết race giữa nhiều luồng.
- Không chứng minh block chưa bị giải phóng qua một alias khác.

Do đó, nulling hữu ích như một lớp phòng vệ nhỏ, không thay thế ownership và lifetime.

### 8.6. Không dùng zeroing để che lỗi lifetime

Xóa nội dung block khi giải phóng có thể giảm khả năng đọc dữ liệu cũ, nhưng con trỏ treo vẫn không hợp lệ. Nếu block được cấp lại, dữ liệu mới có thể ghi đè vùng cũ. Zeroing không sửa alias, không ngăn double free và không làm thao tác UAF trở nên hợp lệ.

## 9. Quản lý lifetime trong môi trường nhiều luồng

### 9.1. Khóa có thể bảo vệ lifetime nếu được dùng đúng

Một khóa có thể bảo đảm đối tượng không bị giải phóng trong lúc luồng khác đang truy cập, nếu tất cả reader/writer tuân theo cùng giao thức:

~~~text
Thread A                         Thread B
--------                         --------
lock(object_mutex)
đọc object
                                 chờ lock(object_mutex)
unlock(object_mutex)
                                 lock(object_mutex)
                                 gỡ object khỏi cấu trúc
                                 unlock(object_mutex)
                                 free(object)
~~~

Ví dụ chỉ an toàn nếu không còn tham chiếu nào có thể truy cập object sau khi Thread B nhả khóa và giải phóng nó. Nếu một luồng lấy con trỏ ra khỏi vùng khóa rồi sử dụng sau đó, khóa ngắn không đủ bảo vệ lifetime.

### 9.2. Reference counting

**Reference counting** theo dõi số chủ thể đang giữ tham chiếu sở hữu hoặc tham chiếu được tính. Khi bộ đếm về zero, đối tượng có thể được giải phóng.

~~~text
Tạo object: refcount = 1

Thêm owner/reference hợp lệ:
  refcount = refcount + 1

Một owner kết thúc:
  refcount = refcount - 1

Khi refcount = 0:
  cleanup và giải phóng object
~~~

Reference counting chỉ an toàn khi tăng/giảm bộ đếm đúng quy tắc và đồng bộ phù hợp. Một luồng không được tăng bộ đếm từ một con trỏ đã có thể bị giải phóng; thao tác lấy tham chiếu phải bảo đảm object còn sống trong lúc tăng count.

Reference counting cũng có thể gặp chu trình tham chiếu, khiến bộ đếm không về zero dù các đối tượng không còn cần thiết. Cần cơ chế weak reference hoặc quản lý chu trình khi phù hợp.

### 9.3. Hazard pointers và epoch-based reclamation

Trong cấu trúc dữ liệu lock-free hoặc ít khóa, việc thu hồi ngay một node bị gỡ khỏi cấu trúc có thể nguy hiểm vì luồng khác vẫn đang đọc node đó.

Một số kỹ thuật trì hoãn thu hồi:

- **Hazard pointer:** mỗi luồng công bố những đối tượng mà nó đang có thể truy cập; đối tượng chỉ được thu hồi khi không còn hazard pointer bảo vệ.
- **Epoch-based reclamation:** trì hoãn giải phóng đến khi mọi luồng đã đi qua ranh giới epoch an toàn, bảo đảm không còn reader thuộc giai đoạn cũ.
- **Read-copy-update (RCU):** cập nhật cấu trúc bằng cách tạo phiên bản mới hoặc gỡ tham chiếu, rồi chờ grace period trước khi thu hồi dữ liệu cũ.

Các kỹ thuật này giải quyết bài toán lifetime trong môi trường đồng thời, nhưng cần triển khai đúng giao thức. Chúng không phải lựa chọn mặc định cho mọi ứng dụng; khóa hoặc ownership đơn giản thường dễ kiểm chứng hơn nếu đáp ứng hiệu năng.

## 10. Runtime và công cụ giúp phát hiện lỗi

### 10.1. Address sanitizer và công cụ tương tự

Một số công cụ kiểm tra bộ nhớ có thể phát hiện:

- Heap-use-after-free.
- Double free hoặc invalid free.
- Heap buffer overflow/underflow.
- Use-after-return trong một số cấu hình.
- Một số lỗi lifetime và truy cập ngoài giới hạn khác.

Các công cụ thường đánh dấu vùng nhớ đã giải phóng là không được phép truy cập, dùng shadow memory hoặc metadata riêng để kiểm tra thao tác. Khi phát hiện, chúng báo địa chỉ, loại lỗi và stack trace của nơi cấp phát/giải phóng/truy cập nếu có đủ thông tin.

Tên công cụ và khả năng cụ thể phụ thuộc nền tảng. Một số ví dụ phổ biến trong hệ sinh thái native gồm AddressSanitizer, Hardware-assisted AddressSanitizer, Valgrind Memcheck và các cơ chế page heap/debug heap.

### 10.2. Quarantine và poison

Allocator hoặc công cụ debug có thể trì hoãn tái sử dụng block đã giải phóng (quarantine). Nhờ vậy, UAF dễ bị phát hiện hơn trước khi cùng địa chỉ được cấp cho đối tượng khác.

Một số công cụ ghi mẫu byte đặc biệt (poison pattern) vào vùng nhớ sau khi giải phóng. Nếu chương trình đọc hoặc ghi lại vùng này, công cụ có thể phát hiện thao tác không hợp lệ.

Quarantine và poison tăng khả năng phát hiện nhưng tốn bộ nhớ và thời gian. Khi tắt công cụ, lỗi có thể biểu hiện khác; không nên dựa vào việc chạy dưới sanitizer mà kết luận bản production không thể gặp lỗi.

### 10.3. Static analysis và kiểm tra ownership

Phân tích tĩnh có thể tìm một số đường giải phóng lặp, đường truy cập sau giải phóng hoặc alias có lifetime đáng ngờ. Một số hệ thống kiểu hoặc cơ chế ownership có thể loại bỏ hẳn một số lớp lỗi ở thời điểm xây dựng.

Tuy nhiên, phân tích tĩnh phụ thuộc mô hình và phạm vi. Callback, alias qua API ngoài, dữ liệu native, concurrency và module chỉ nạp lúc chạy có thể làm bài toán khó hơn.

### 10.4. Kiểm thử có chủ đích

Để tăng khả năng phát hiện, có thể:

- Chạy test dưới công cụ kiểm tra bộ nhớ.
- Kiểm thử nhiều thứ tự cấp phát/giải phóng.
- Tạo tải đồng thời và thay đổi thứ tự hoàn tất giữa các luồng.
- Tiêm lỗi tại từng bước để kiểm tra cleanup.
- Dùng fuzzing với dữ liệu đầu vào có cấu trúc.
- Kiểm thử callback bị gọi sau khi đối tượng đã bị hủy.
- Kiểm tra các đường timeout, cancellation và shutdown.

Một test chạy thành công không chứng minh không còn UAF hoặc double free. Mục tiêu là tăng độ bao phủ các đường lifetime và dùng công cụ phát hiện những truy cập không hợp lệ khi chúng xảy ra.

## 11. Những cơ chế không tự động loại bỏ mọi lỗi

### 11.1. Garbage collection

Garbage collector tự động thu hồi một số đối tượng heap khi chúng không còn reachable theo mô hình quản lý của runtime. Điều này có thể giảm lỗi giải phóng thủ công, nhưng không loại bỏ mọi lỗi lifetime:

- Tài nguyên ngoài heap như file, socket, thiết bị hoặc handle vẫn có thể cần đóng rõ ràng.
- Một số runtime có vùng nhớ native hoặc API trả con trỏ thô.
- Đối tượng có thể vẫn reachable nhưng đã ở trạng thái logic không còn hợp lệ.
- Callback hoặc dữ liệu native có thể giữ tham chiếu không được quản lý như đối tượng thông thường.
- Thời điểm finalization/cleanup không nhất thiết xác định chính xác.

Do đó, garbage collection thay đổi cách quản lý lifetime nhưng không làm mọi tham chiếu và tài nguyên trở nên an toàn tự động.

### 11.2. Smart pointer hoặc reference counting

Smart pointer và reference counting giúp tự động hóa ownership trong các trường hợp phù hợp. Nhưng nếu dùng raw pointer lấy ra từ đối tượng đã bị giải phóng, tạo chu trình tham chiếu hoặc truy cập đồng thời không an toàn, lỗi vẫn có thể xảy ra.

Một smart pointer chỉ bảo vệ lifetime nếu mọi đường truy cập tuân thủ hợp đồng của nó và việc chia sẻ/weak reference được xử lý đúng.

### 11.3. Memory protection và page table

MMU và page table bảo vệ quyền đọc/ghi/thực thi ở mức trang. Chúng thường không biết ranh giới lifetime của từng đối tượng nhỏ trong một page. Nếu block A đã được giải phóng nhưng block B cùng page đang sống, truy cập vào địa chỉ cũ của A có thể vẫn nằm trong trang có quyền đọc/ghi hợp lệ.

Vì vậy, page protection có thể phát hiện một số lỗi nhưng không đủ để phát hiện mọi UAF hoặc double free ở cấp đối tượng.

## 12. Ví dụ tổng hợp: cache giữ tham chiếu cũ

Giả sử một dịch vụ xử lý yêu cầu và lưu tham chiếu đến buffer trong cache:

~~~text
request_buffer = allocate(256)
đọc dữ liệu vào request_buffer

cache.store(request_id, request_buffer)

free(request_buffer)

... một thời gian sau ...

buffer = cache.get(request_id)
phân_tích(buffer)       // use-after-free
~~~

Lỗi xảy ra vì cache giữ alias đến vùng nhớ sau khi owner đã giải phóng. Đặt request_buffer = null sau free không sửa tham chiếu đã lưu trong cache.

### 12.1. Cách sửa bằng sao chép

~~~text
request_buffer = allocate(256)
đọc dữ liệu

cache.store(request_id, copy(request_buffer))

free(request_buffer)
~~~

Cache sở hữu bản sao độc lập. Khi buffer tạm được giải phóng, dữ liệu trong cache vẫn còn hợp lệ theo lifetime riêng.

### 12.2. Cách sửa bằng chuyển ownership

~~~text
request_buffer = allocate(256)
đọc dữ liệu

cache.store_and_take_ownership(request_id, request_buffer)
request_buffer = null
~~~

Cache trở thành owner và chịu trách nhiệm giải phóng khi entry hết hạn hoặc bị xóa. Hợp đồng phải bảo đảm bên gọi không tiếp tục sử dụng hoặc giải phóng vùng đã chuyển quyền.

### 12.3. Cách sửa bằng tham chiếu có quản lý lifetime

Nếu cache và request cần cùng giữ đối tượng, có thể dùng một cơ chế chia sẻ lifetime như reference counting hoặc handle do một manager quản lý. Cơ chế phải bảo đảm object chỉ bị thu hồi khi không còn người dùng hợp lệ.

Không có một cách sửa duy nhất cho mọi trường hợp. Cần chọn giữa sao chép, chuyển quyền hoặc chia sẻ lifetime dựa trên kích thước dữ liệu, chi phí, concurrency và yêu cầu nghiệp vụ.

## 13. Checklist rà soát lifetime

Khi xem một đoạn mã có cấp phát hoặc giải phóng bộ nhớ, hãy hỏi:

1. Vùng nhớ được cấp phát ở đâu và ai sở hữu?
2. Có bao nhiêu alias hoặc tham chiếu đến vùng đó?
3. Mỗi alias được phép sử dụng đến thời điểm nào?
4. Có callback, event, queue, cache hoặc luồng khác giữ tham chiếu không?
5. Có đúng một nơi chịu trách nhiệm giải phóng không?
6. Các đường return, exception, cancellation và timeout có thể giải phóng cùng block hai lần không?
7. Sau khi giải phóng, có đường nào còn đọc/ghi hoặc gọi thao tác qua tham chiếu cũ không?
8. Nếu allocator tái sử dụng cùng địa chỉ ngay sau khi giải phóng, chương trình có còn đúng không?
9. Nếu hai luồng cùng kết thúc quyền sử dụng, việc xác định owner cuối cùng có đồng bộ không?
10. Có công cụ kiểm tra bộ nhớ và test các đường lỗi/lifetime không?

Một câu hỏi đặc biệt hữu ích là: **nếu block được cấp lại cho một đối tượng hoàn toàn khác ngay sau khi giải phóng, mọi tham chiếu cũ có chắc chắn không còn được dùng không?** Nếu câu trả lời chưa rõ, lifetime cần được thiết kế lại.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Dangling pointer là gì?

**Trả lời:** Là con trỏ hoặc tham chiếu còn giữ địa chỉ nhưng đối tượng mà nó từng trỏ đến đã hết lifetime hoặc không còn hợp lệ.

**Câu 2.** Dangling pointer và use-after-free có giống nhau không?

**Trả lời:** Không. Dangling pointer là trạng thái tham chiếu mất hiệu lực; use-after-free là hành vi sử dụng vùng nhớ sau khi giải phóng.

**Câu 3.** Vì sao đặt owner pointer thành null không sửa mọi dangling pointer?

**Trả lời:** Các alias khác có thể vẫn giữ địa chỉ cũ. Thay đổi một biến không tự cập nhật mọi tham chiếu đến cùng vùng nhớ.

**Câu 4.** Double free thường xuất phát từ vấn đề nào?

**Trả lời:** Ownership không rõ ràng, nhiều alias cùng nghĩ mình là owner hoặc nhiều nhánh cleanup cùng giải phóng một block.

**Câu 5.** Vì sao UAF có thể không gây crash ngay?

**Trả lời:** Địa chỉ cũ có thể vẫn nằm trong trang nhớ hợp lệ hoặc block chưa được tái sử dụng. Lỗi có thể chỉ biểu hiện khi allocator dùng lại vùng đó hoặc bố cục bộ nhớ thay đổi.

**Câu 6.** Vì sao double free có thể làm hỏng allocator?

**Trả lời:** Allocator có thể cập nhật free list hoặc metadata hai lần, khiến cấu trúc block rảnh không nhất quán và có thể cấp cùng vùng cho nhiều đối tượng.

**Câu 7.** Reference counting có luôn giải quyết lifetime trong môi trường nhiều luồng không?

**Trả lời:** Không. Bộ đếm phải được cập nhật an toàn, và việc lấy một tham chiếu mới phải bảo đảm đối tượng chưa bị giải phóng. Chu trình tham chiếu cũng có thể ngăn đối tượng được thu hồi.

**Câu 8.** Garbage collection có loại bỏ mọi use-after-free không?

**Trả lời:** Không. Nó giảm một số lỗi giải phóng đối tượng được quản lý, nhưng tài nguyên native, handle, trạng thái logic và tham chiếu qua API ngoài vẫn cần quản lý lifetime.

**Câu 9.** Page table có phát hiện mọi UAF không?

**Trả lời:** Không. Page table kiểm soát quyền ở mức trang, trong khi nhiều đối tượng nhỏ cùng nằm trong một page. Địa chỉ cũ có thể vẫn truy cập được ở mức phần cứng.

**Câu 10.** Hai cách sửa phổ biến khi cache cần giữ dữ liệu lâu hơn request là gì?

**Trả lời:** Sao chép dữ liệu sang vùng có lifetime riêng, hoặc chuyển quyền sở hữu/chia sẻ lifetime bằng một cơ chế quản lý phù hợp.

## 15. Tóm lược tư duy

Khi vùng nhớ được giải phóng, lifetime của đối tượng kết thúc nhưng các biến từng giữ địa chỉ có thể vẫn còn. Những tham chiếu đó trở thành **dangling pointer**. Truy cập qua chúng là **use-after-free**; giải phóng lại cùng block là **double free**. Cả ba thường bắt nguồn từ việc ownership, alias và lifetime không được quản lý nhất quán.

Allocator có thể tái sử dụng block tại cùng địa chỉ, khiến tham chiếu cũ vô tình truy cập dữ liệu của đối tượng mới. Lỗi có thể gây crash, hỏng dữ liệu hoặc rủi ro bảo mật. Đặt null một biến hoặc xóa nội dung block không đủ để giải quyết mọi alias.

Muốn phòng ngừa, cần xác định owner duy nhất hoặc cơ chế chia sẻ lifetime rõ ràng, giới hạn thời gian mượn, dọn dẹp theo phạm vi, đồng bộ khi nhiều luồng cùng sử dụng và kiểm tra các đường lỗi. Sanitizer, static analysis, quarantine và kiểm thử đồng thời giúp phát hiện lỗi, nhưng không thay thế thiết kế ownership đúng. Đây là nguyên tắc chung của runtime quản lý bộ nhớ trong phần mềm nói chung.
