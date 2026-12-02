# Vấn đề ABA và thu hồi nút khi vẫn còn người đọc

Trong chương **Truy cập đồng thời** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta tìm hiểu cách nhiều luồng cùng thao tác trên cấu trúc dữ liệu mà vẫn giữ được bất biến. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời rèn cách phân tích thao tác, độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp.

Khi một cấu trúc dữ liệu được nhiều luồng truy cập, việc cập nhật một con trỏ nguyên tử chưa đủ để bảo đảm an toàn. Một luồng có thể đang giữ địa chỉ của một nút trong khi luồng khác gỡ nút ấy khỏi cấu trúc và giải phóng bộ nhớ. Ngoài ra, giá trị con trỏ có thể thay đổi rồi quay lại đúng giá trị ban đầu, khiến phép so sánh nguyên tử không nhận ra các thay đổi đã xảy ra. Hiện tượng thứ hai gọi là **ABA**.

Bài học này phân biệt hai vấn đề liên quan nhưng khác nhau: ABA làm một phép kiểm tra thay đổi bỏ sót lịch sử trung gian; thu hồi bộ nhớ không an toàn khiến một luồng tiếp tục đọc hoặc ghi vào vùng nhớ mà luồng khác đã giải phóng hoặc tái sử dụng. Các kỹ thuật như tagged pointer, hazard pointer, epoch-based reclamation và RCU giải quyết những phần khác nhau của bài toán.

## 1. Vì sao cấu trúc dữ liệu đồng thời khó hơn cấu trúc tuần tự?

Trong chương trình tuần tự, ta thường suy luận theo thứ tự câu lệnh: một thao tác hoàn tất rồi thao tác tiếp theo mới bắt đầu. Trong chương trình đồng thời, các luồng có thể xen kẽ từng bước. Một đoạn mã ngắn có thể có nhiều lịch thực thi hợp lệ.

Ví dụ, stack dùng danh sách liên kết đơn có thể lưu con trỏ top đến nút đầu. Thao tác push thêm nút vào đầu danh sách; thao tác pop lấy nút đầu ra. Nếu chỉ có một luồng, ta có thể cập nhật top bằng phép gán thông thường. Nếu nhiều luồng cùng thao tác, cần cơ chế đồng bộ để tránh ghi đè cập nhật của nhau.

Một cách triển khai có thể dùng **CAS** (*Compare-And-Swap*): đọc một giá trị nguyên tử, rồi chỉ cập nhật nó nếu giá trị hiện tại vẫn bằng giá trị mong đợi. CAS giúp một luồng phát hiện rằng con trỏ đã thay đổi kể từ lần đọc trước. Tuy nhiên, CAS so sánh giá trị tại thời điểm hiện tại; nó không tự ghi nhớ toàn bộ lịch sử của giá trị đó.

Đồng thời, con trỏ chỉ là địa chỉ. Một luồng đọc được địa chỉ của nút không có nghĩa nút đó sẽ còn tồn tại khi luồng thực sự truy cập trường dữ liệu. Vì thế, thiết kế đồng thời phải trả lời cả hai câu hỏi:

- **Tính đúng đắn của cập nhật:** phép CAS có phát hiện được thay đổi làm thao tác của luồng không còn hợp lệ không?
- **Vòng đời bộ nhớ:** làm sao bảo đảm nút vẫn còn sống trong toàn bộ khoảng thời gian một luồng có thể truy cập nó?

## 2. CAS và hiện tượng ABA

CAS thường được mô tả bằng ba giá trị: vị trí nguyên tử, giá trị mong đợi và giá trị mới. Về ý tưởng:

~~~text
CAS(address, expected, desired):
    nếu *address == expected:
        *address = desired
        trả về thành công
    ngược lại:
        trả về thất bại
~~~

Phép toán thực tế phải là nguyên tử: không luồng nào có thể chen vào giữa bước so sánh và bước cập nhật. Với CAS trên con trỏ top, một luồng có thể đọc top, chuẩn bị con trỏ mới, rồi dùng CAS để công bố cập nhật nếu top vẫn giống giá trị đã đọc.

ABA xảy ra khi giá trị ở vị trí nguyên tử đi theo chuỗi:

~~~text
A  ->  B  ->  A
~~~

Một luồng đọc A, tạm dừng, rồi quay lại thấy A. CAS so sánh con trỏ hiện tại với A và thành công, dù giữa hai lần quan sát đã có thay đổi. Luồng đó có thể dựa trên giả định cũ không còn đúng.

Điều quan trọng là ABA không nhất thiết yêu cầu địa chỉ được giải phóng rồi cấp phát lại. Nó có thể xảy ra khi cùng một nút được gỡ ra rồi đưa trở lại cấu trúc. Tái sử dụng địa chỉ sau khi giải phóng bộ nhớ là một con đường khác làm giá trị con trỏ quay lại A.

## 3. Ví dụ ABA trên stack không khóa

Xét stack liên kết với các nút A, B, C. Ban đầu:

~~~text
top
 |
 v
 A -> B -> C -> null
~~~

Luồng T1 bắt đầu thao tác pop:

1. Đọc top và nhận được A.
2. Đọc next của A và nhận được B.
3. Tạm dừng trước khi CAS.

Trong lúc đó, T2 thực hiện các thao tác:

1. Pop A, làm top chuyển thành B.
2. Pop B, làm top chuyển thành C.
3. Push lại A, đặt A.next = C rồi làm top chuyển thành A.

Trạng thái hiện tại là:

~~~text
top
 |
 v
 A -> C -> null

B đã bị gỡ khỏi stack
~~~

T1 tiếp tục và thực hiện CAS với kỳ vọng top vẫn là A, giá trị mới là B. Vì top hiện tại lại bằng A, CAS thành công và đặt top = B.

Nhưng B đã bị T2 gỡ khỏi stack. Stack lúc này trỏ đến một nút không còn thuộc cấu trúc. Nếu B đã bị giải phóng hoặc được tái sử dụng cho mục đích khác, việc truy cập qua top có thể gây lỗi nghiêm trọng.

Lịch xen kẽ có thể tóm tắt:

| Thời điểm | Luồng T1 | Luồng T2 | top |
|---|---|---|---|
| 0 | Đọc A, next = B | — | A |
| 1 | Tạm dừng | Pop A | B |
| 2 | Tạm dừng | Pop B | C |
| 3 | Tạm dừng | Push lại A, A.next = C | A |
| 4 | CAS(A, B) thành công | — | B |

T1 chỉ kiểm tra rằng top đang bằng A. Nó không biết A đã bị gỡ ra và đưa trở lại, cũng không biết B đã bị lấy khỏi stack. Đây là lỗi logic do ABA.

## 4. Thu hồi nút: vì sao gỡ khỏi cấu trúc chưa có nghĩa là được giải phóng?

Giả sử T1 đọc con trỏ đến nút A. Ngay sau đó, T2 gỡ A khỏi danh sách và gọi hàm giải phóng bộ nhớ. T1 vẫn giữ địa chỉ A và tiếp tục đọc A.next.

Tình huống này là **use-after-free**: chương trình truy cập một vùng nhớ sau khi vùng nhớ đó đã được giải phóng. Kết quả có thể là dữ liệu rác, lỗi truy cập bộ nhớ, hoặc hỏng cấu trúc dữ liệu. Nếu allocator đã dùng lại địa chỉ đó cho một đối tượng khác, T1 thậm chí có thể đọc dữ liệu hợp lệ về mặt địa chỉ nhưng sai về mặt ý nghĩa.

Cần phân biệt hai thời điểm:

- **Unlink:** nút không còn được xem là thành viên của cấu trúc dữ liệu.
- **Reclaim/free:** vùng nhớ của nút được phép trả về allocator hoặc tái sử dụng.

Một nút đã unlink vẫn có thể đang được luồng khác giữ trong biến cục bộ. Vì vậy, thiết kế an toàn phải trì hoãn free cho đến khi chứng minh không còn luồng nào có thể truy cập nút đó.

Bất biến quan trọng là:

> Chỉ thu hồi một nút khi không còn người đọc hợp lệ nào có thể giữ hoặc lấy được tham chiếu đến nút đó.

Việc chứng minh điều kiện này là trọng tâm của các kỹ thuật thu hồi bộ nhớ đồng thời.

## 5. Tagged pointer: gắn phiên bản vào con trỏ

Một cách xử lý ABA là so sánh cả địa chỉ và một bộ đếm phiên bản. Thay vì chỉ lưu A, vị trí nguyên tử lưu cặp:

~~~text
(pointer, version)
~~~

Mỗi lần cập nhật con trỏ, phiên bản được tăng lên. Ví dụ:

~~~text
(A, 7) -> (B, 8) -> (A, 9)
~~~

Dù địa chỉ quay lại A, cặp hiện tại (A, 9) khác cặp mà T1 đã đọc là (A, 7). CAS vì thế thất bại và T1 phải đọc lại trạng thái mới.

Kỹ thuật này thường gọi là **tagged pointer**, **versioned pointer** hoặc con trỏ có bộ đếm thế hệ. Nó có thể ngăn CAS chấp nhận một chu kỳ ABA trong phạm vi bộ đếm chưa quay vòng.

Tuy nhiên, tagged pointer có những giới hạn:

- Bộ đếm có số bit hữu hạn. Nếu tăng đủ nhiều và quay vòng về giá trị cũ trong khoảng một thao tác đang bị tạm dừng, ABA vẫn có thể xuất hiện.
- Nền tảng phải hỗ trợ thao tác nguyên tử trên toàn bộ cặp con trỏ và phiên bản, hoặc cung cấp cơ chế tương đương.
- Tagged pointer không tự giữ vùng nhớ sống. Luồng vẫn có thể dereference một nút đã bị giải phóng trước khi CAS diễn ra.
- Việc thêm phiên bản vào con trỏ không thay thế quy tắc quản lý vòng đời nút.

Do đó, tagged pointer xử lý vấn đề nhận biết thay đổi của trạng thái nguyên tử; nó không phải giải pháp thu hồi bộ nhớ hoàn chỉnh.

## 6. Hazard pointers: công bố nút đang được bảo vệ

**Hazard pointer** là một cơ chế cho phép mỗi luồng công bố những nút mà nó đang có khả năng truy cập. Bộ thu hồi chỉ giải phóng một nút đã unlink khi không có hazard pointer nào trỏ đến nút đó.

Một luồng thường có một số ô hazard pointer đã đăng ký trước. Khi muốn đọc một nút từ con trỏ nguyên tử, luồng thực hiện quy trình khái niệm sau:

1. Đọc con trỏ ứng viên từ cấu trúc.
2. Ghi địa chỉ ứng viên vào hazard pointer của chính luồng.
3. Đọc lại con trỏ nguồn để xác nhận nó vẫn bằng ứng viên.
4. Nếu con trỏ đã đổi, xóa hazard pointer và thử lại.
5. Chỉ sau khi xác nhận thành công, mới dereference nút.

Bước xác nhận lại rất quan trọng. Nếu luồng công bố hazard sau khi nút đã bị gỡ và thu hồi, việc công bố muộn không thể làm nút sống lại. Đọc lại nguồn giúp phát hiện rằng ứng viên đã thay đổi trong khoảng thời gian công bố.

### Quy trình bảo vệ một con trỏ

~~~text
protect(source, my_hazard):
    lặp:
        p = atomic_load(source)
        atomic_store(my_hazard, p)
    cho đến khi atomic_load(source) == p

    trả về p
~~~

Đây là pseudocode giải thích ý tưởng, chưa phải triển khai dùng trực tiếp trong mọi ngôn ngữ hoặc kiến trúc CPU. Mã thực tế phải chọn memory ordering và hàng rào bộ nhớ đúng theo mô hình bộ nhớ của nền tảng. Nếu cấu trúc có thể bị thay đổi theo cách khiến cùng địa chỉ được tái sử dụng, thuật toán còn cần bảo đảm việc xác nhận và bảo vệ không tạo ra một cửa sổ ABA nguy hiểm.

### Người xóa xử lý nút đã unlink như thế nào?

Luồng gỡ nút không free ngay. Nó đưa nút vào danh sách chờ thu hồi, thường gọi là **retired list**. Định kỳ, nó quét các hazard pointer của các luồng:

- Nếu địa chỉ nút không xuất hiện trong hazard pointer nào, nút có thể được thu hồi theo quy tắc của thuật toán.
- Nếu vẫn có hazard pointer trỏ đến nút, giữ nút trong retired list và thử lại ở lần quét sau.

Ví dụ thao tác pop ở mức ý tưởng:

~~~text
p = protect(top, hazard_top)
n = p.next

nếu CAS(top, p, n) thành công:
    retire(p)       // chưa free ngay
    bỏ bảo vệ p khi không còn dùng p
ngược lại:
    thử lại
~~~

Nếu T1 đang bảo vệ A, T2 có thể unlink A nhưng không được giải phóng A trong khi hazard của T1 còn tồn tại. T1 được bảo đảm rằng vùng nhớ của A chưa bị thu hồi trong khoảng được bảo vệ. Hazard pointer không khóa các trường của nút: nếu luồng khác vẫn có thể sửa A.next đồng thời, thuật toán phải dùng truy cập nguyên tử hoặc một bất biến đồng bộ phù hợp để tránh data race và tránh đọc trạng thái không nhất quán. Khi T1 bỏ hazard, một lần quét sau có thể thu hồi A nếu không luồng nào khác bảo vệ nó.

Nếu thuật toán cần giữ đồng thời nhiều nút, chẳng hạn bảo vệ nút hiện tại và nút kế tiếp, mỗi nút cần được bảo vệ bằng một hazard pointer thích hợp trước khi dereference. Chỉ bảo vệ nút đầu không tự động bảo vệ mọi nút có thể đi tới từ nó.

### Hazard pointer giải quyết phần nào?

Hazard pointer chủ yếu giải quyết **an toàn vòng đời bộ nhớ**: một nút đang được luồng công bố bảo vệ sẽ không bị thu hồi. Nó cũng làm giảm nguy cơ ABA do allocator tái sử dụng địa chỉ của một nút đang được bảo vệ, vì địa chỉ đó chưa thể được cấp phát cho đối tượng khác.

Tuy nhiên, hazard pointer không tự động loại bỏ mọi ABA logic. Nếu thuật toán cho phép cùng một nút còn sống được gỡ ra rồi đưa lại vào cấu trúc, địa chỉ vẫn có thể quay về giá trị cũ. Khi lịch sử thay đổi đó ảnh hưởng đến tính hợp lệ của CAS, cần thêm bộ đếm phiên bản hoặc một bất biến thuật toán ngăn chu kỳ đó.

Chi phí của hazard pointer gồm việc công bố và xóa hazard, xác nhận lại con trỏ, quét các hazard record, và giữ các nút đã retire cho đến khi an toàn. Cơ chế này thường hữu ích khi cần thu hồi tương đối sớm và luồng đọc có thể tạm dừng lâu mà không muốn chặn toàn bộ việc thu hồi của hệ thống.

## 7. Epoch-based reclamation: thu hồi theo thế hệ

**Epoch-based reclamation (EBR)** chia thời gian thực thi thành các epoch hoặc thế hệ. Luồng báo rằng nó đang hoạt động trong một epoch trước khi truy cập cấu trúc. Khi một nút bị unlink, nút được gắn với epoch hiện tại và đưa vào danh sách chờ.

Hệ thống chỉ thu hồi nút khi đã chứng minh rằng mọi luồng có thể đã nhìn thấy nút đó đều rời khỏi epoch cũ. Ý tưởng thường gồm:

1. Luồng vào vùng đọc và công bố epoch đang tham gia.
2. Luồng đọc hoặc duyệt các nút trong cấu trúc.
3. Khi hoàn tất, luồng rời vùng đọc hoặc báo quiescent.
4. Nút đã retire ở epoch cũ chỉ được free sau khi mọi luồng liên quan đã đi qua một điểm an toàn.

Một minh họa:

~~~text
Epoch 12:
  T1 đang đọc nút A
  T2 unlink A và đưa A vào retired list

Epoch 13:
  T2 muốn thu hồi A
  nhưng T1 vẫn còn hoạt động trong epoch cũ
  => giữ A lại

Sau khi T1 rời vùng đọc:
  mọi luồng liên quan đã qua điểm an toàn
  => A có thể được thu hồi
~~~

EBR thường có chi phí thấp cho thao tác đọc: luồng chỉ cần đánh dấu vào/ra vùng đọc thay vì công bố từng con trỏ. Nhưng có một đánh đổi quan trọng. Nếu một luồng bị dừng rất lâu trong vùng đọc, nó có thể ngăn hệ thống tiến qua epoch cần thiết. Nhiều nút đã retire sẽ phải nằm chờ, làm bộ nhớ sử dụng tăng lên.

Một số biến thể như quiescent-state-based reclamation hoặc các cơ chế epoch có khả năng chịu luồng chậm điều chỉnh cách theo dõi điểm an toàn. Dù dùng biến thể nào, điều kiện cốt lõi vẫn là không free một nút cho đến khi không còn luồng nào có thể giữ tham chiếu hợp lệ đến nó.

## 8. RCU: đọc nhanh, thu hồi sau một grace period

**RCU** (*Read-Copy-Update*) là một họ kỹ thuật đồng bộ hóa thường phù hợp với workload có nhiều lượt đọc và ít cập nhật hơn. Ý tưởng là người ghi tạo phiên bản mới hoặc thay thế liên kết, công bố phiên bản mới, rồi trì hoãn việc thu hồi phiên bản cũ cho đến khi tất cả luồng đọc đã bắt đầu trước đó kết thúc vùng đọc.

Khoảng thời gian chờ này gọi là **grace period**.

Một quy trình cập nhật khái quát:

1. Người ghi tạo hoặc chuẩn bị phiên bản mới.
2. Công bố con trỏ đến phiên bản mới bằng thao tác đồng bộ thích hợp.
3. Các lượt đọc mới bắt đầu sẽ quan sát phiên bản mới.
4. Người ghi chờ grace period, tức chờ các lượt đọc cũ có thể giữ phiên bản trước đó hoàn tất.
5. Sau grace period, phiên bản cũ có thể được thu hồi nếu không còn cơ chế giữ tham chiếu khác.

Minh họa:

~~~text
Trước cập nhật:
    root ---> phiên_bản_cũ

Người ghi công bố:
    root ---> phiên_bản_mới

Trong grace period:
    T1 (đã đọc trước đó) ---> phiên_bản_cũ
    T2 (đọc sau cập nhật) ---> phiên_bản_mới

Sau khi T1 và mọi reader cũ kết thúc:
    phiên_bản_cũ có thể được thu hồi
~~~

RCU cho phép reader đi qua vùng đọc với chi phí rất thấp trong các triển khai phù hợp. Đổi lại, người ghi phải quản lý phiên bản và đợi grace period trước khi free dữ liệu cũ. Nếu reader không bao giờ rời vùng đọc hoặc hệ thống không ghi nhận được trạng thái quiescent, việc thu hồi có thể bị trì hoãn.

RCU không phải một lệnh khóa duy nhất. Các API, quy tắc vùng đọc, cách công bố con trỏ và cách chờ grace period phụ thuộc hệ điều hành, thư viện hoặc runtime. Người đọc phải tuân theo giao thức RCU cụ thể; chỉ thay con trỏ rồi gọi free ngay sẽ không tạo thành RCU an toàn.


## 9. So sánh các kỹ thuật

Các kỹ thuật trên thường được nhắc chung trong chủ đề ABA và thu hồi bộ nhớ, nhưng chúng bảo vệ những thuộc tính khác nhau.

| Kỹ thuật | Ý tưởng | Bảo vệ chính | Đánh đổi thường gặp |
|---|---|---|---|
| Tagged pointer | So sánh địa chỉ cùng bộ đếm phiên bản | Phát hiện con trỏ đã đổi rồi quay lại cùng địa chỉ | Cần CAS trên cặp giá trị; bộ đếm hữu hạn có thể quay vòng |
| Hazard pointer | Mỗi luồng công bố nút đang truy cập | Ngăn thu hồi nút đang được bảo vệ | Quản lý hazard record, xác nhận lại con trỏ và quét retired list |
| Epoch-based reclamation | Chỉ thu hồi sau khi các luồng rời epoch cũ | Bảo đảm không còn reader thuộc thế hệ có thể thấy nút | Reader bị treo có thể trì hoãn thu hồi và làm bộ nhớ chờ tăng |
| RCU | Chờ grace period sau khi công bố phiên bản mới | Giữ dữ liệu cũ sống cho reader cũ | Phù hợp với mẫu đọc nhiều; cần tuân thủ giao thức RCU |

Có thể phân loại thành hai câu hỏi độc lập:

1. **Làm sao biết trạng thái có bị thay đổi ở giữa không?** Tagged pointer hoặc một thiết kế thuật toán khác giúp phát hiện ABA.
2. **Làm sao biết nút còn sống khi reader dùng nó?** Hazard pointer, epoch-based reclamation hoặc RCU trì hoãn việc thu hồi đến thời điểm an toàn.

Một hệ thống có thể cần kết hợp nhiều cơ chế. Ví dụ, tagged pointer giúp CAS nhận biết chu kỳ thay đổi, còn hazard pointer giữ các nút được reader sử dụng khỏi bị giải phóng. Không nên giả định chọn một kỹ thuật sẽ tự động giải quyết cả hai nhóm vấn đề.

## 10. Lần theo vòng đời của một nút

Khi thiết kế cấu trúc dữ liệu đồng thời, hãy theo dõi một nút từ lúc được tạo đến lúc bộ nhớ được tái sử dụng:

~~~text
ALLOCATED
    |
    | công bố vào cấu trúc
    v
REACHABLE
    |
    | bị gỡ khỏi liên kết công khai
    v
UNLINKED / RETIRED
    |
    | chờ chứng minh không còn reader giữ tham chiếu
    v
RECLAIMABLE
    |
    | trả về allocator hoặc tái sử dụng
    v
FREED / REUSED
~~~

Mỗi trạng thái có ý nghĩa khác nhau:

- **ALLOCATED:** vùng nhớ đã được cấp phát nhưng chưa nhất thiết có reader nào biết đến nút.
- **REACHABLE:** một reader mới có thể tìm thấy nút qua cấu trúc.
- **UNLINKED / RETIRED:** cấu trúc đã bỏ liên kết đến nút, nhưng reader cũ vẫn có thể đang giữ địa chỉ.
- **RECLAIMABLE:** giao thức thu hồi đã chứng minh không còn reader nào có thể truy cập nút.
- **FREED / REUSED:** allocator được phép sử dụng lại vùng nhớ.

Không được chuyển trực tiếp từ UNLINKED sang FREED chỉ vì CAS gỡ nút thành công. CAS chỉ xác nhận cập nhật liên kết; nó không chứng minh mọi reader khác đã ngừng sử dụng địa chỉ đó.

## 11. Một quy trình suy luận khi cài đặt

Trước khi viết mã, xác định rõ các bất biến và những thời điểm một luồng có thể bị tạm dừng.

### Bước 1: liệt kê các tham chiếu có thể tồn tại

Với mỗi thao tác, ghi lại các con trỏ mà luồng giữ: con trỏ đầu, nút kế tiếp, nút cha, hoặc con trỏ đến bucket. Hỏi mỗi con trỏ được đọc từ đâu và có thể bị luồng nào gỡ khỏi cấu trúc.

### Bước 2: xác định điểm công bố và điểm bảo vệ

Nếu dùng hazard pointer, xác định lúc nào reader công bố địa chỉ và lúc nào xác nhận lại con trỏ nguồn. Không dereference trước khi vùng nhớ được bảo vệ. Nếu dùng epoch hoặc RCU, xác định chính xác ranh giới vào/ra vùng đọc.

### Bước 3: tách unlink khỏi reclaim

Khi một thao tác xóa thành công, đưa nút vào cơ chế trì hoãn thu hồi. Chỉ bộ thu hồi mới quyết định khi nào được free. Các nhánh lỗi hoặc retry cũng phải giải phóng hazard hoặc rời vùng đọc đúng cách.

### Bước 4: xem xét ABA riêng

Hãy kiểm tra xem cùng một nút có thể bị gỡ rồi chèn lại hay không; địa chỉ có thể được allocator tái sử dụng hay không; và CAS dựa trên con trỏ có thể chấp nhận một trạng thái đã thay đổi rồi quay lại hay không. Nếu lịch sử trung gian ảnh hưởng đến kết quả, dùng phiên bản/tag hoặc thiết kế khác để phát hiện nó.

### Bước 5: xác định memory ordering

Các luồng không chỉ cần tránh data race; chúng còn cần nhìn thấy dữ liệu nút đã được khởi tạo trước khi con trỏ được công bố. Thông thường, thao tác công bố dùng ngữ nghĩa release và thao tác đọc tương ứng dùng acquire; CAS có thể cần acquire, release hoặc cả hai tùy vai trò. Hazard pointer, epoch và RCU cũng có quy tắc memory ordering riêng.

Các ví dụ trong bài mô tả thứ tự logic. Khi triển khai thật, hãy dùng thư viện đã được kiểm chứng hoặc tuân theo tài liệu của ngôn ngữ và nền tảng. Chỉ thay mọi phép toán thành atomic hoặc thêm một hàng rào tùy ý không bảo đảm giao thức đúng.

## 12. Lỗi thường gặp

- **Free ngay sau khi unlink:** bỏ qua reader có thể vẫn giữ con trỏ cũ, dẫn đến use-after-free.
- **Nghĩ CAS đã giải quyết ABA:** CAS chỉ so sánh giá trị hiện tại; nó không tự phát hiện lịch sử A → B → A.
- **Chỉ bảo vệ nút đầu:** thuật toán có thể còn dereference nút kế tiếp hoặc nút khác chưa được bảo vệ.
- **Công bố hazard sau khi dereference:** reader đã có thể truy cập vùng nhớ hết hạn trước khi hazard được ghi nhận.
- **Bỏ bước xác nhận lại nguồn:** nút có thể bị gỡ trước khi hazard được công bố.
- **Nhầm tagged pointer với reclamation:** bộ đếm phiên bản không giữ vùng nhớ còn sống.
- **Để reader ở trong epoch hoặc RCU read-side section quá lâu:** các nút cũ có thể phải chờ lâu mới được thu hồi.
- **Quên dọn trạng thái khi retry hoặc thoát sớm:** hazard pointer còn sót hoặc vùng đọc chưa kết thúc có thể làm rò bộ nhớ.
- **Giả định bộ đếm không bao giờ quay vòng:** tagged pointer có số bit hữu hạn; phải đánh giá tốc độ cập nhật và giới hạn thời gian một thao tác có thể bị đình lại.

## 13. Chọn cơ chế nào?

Lựa chọn phụ thuộc vào cấu trúc dữ liệu, tỷ lệ đọc/ghi, yêu cầu độ trễ và cách runtime quản lý bộ nhớ.

- Nếu cần thu hồi nút tương đối độc lập với thời gian một luồng khác bị dừng, hazard pointer là một lựa chọn đáng xem xét. Một reader bị treo thường chỉ giữ lại những nút mà nó đang bảo vệ, thay vì ngăn thu hồi toàn bộ nút đã retire.
- Nếu reader vào/ra vùng đọc thường xuyên và ngắn, epoch-based reclamation có thể giảm chi phí theo từng con trỏ. Cần tính đến rủi ro reader bị treo làm chậm việc tiến epoch.
- Nếu workload chủ yếu đọc và môi trường có hỗ trợ RCU phù hợp, RCU có thể cho đường đọc rất nhẹ. Cần thiết kế cập nhật và grace period theo đúng API.
- Nếu một thuật toán CAS cần biết trạng thái đã thay đổi dù con trỏ quay lại cùng địa chỉ, tagged pointer hoặc bộ đếm phiên bản có thể bổ sung thông tin cần thiết.
- Nếu dùng ngôn ngữ có garbage collector, bộ thu gom có thể giảm nguy cơ use-after-free do giải phóng thủ công, nhưng không tự loại bỏ mọi lỗi ABA logic hoặc mọi vấn đề về tính nhất quán của thuật toán.

Không có lựa chọn chung tốt nhất. Cần đo cả độ trễ thao tác, lượng bộ nhớ bị giữ chờ thu hồi, chi phí quét và tác động của luồng chậm. Với cấu trúc lock-free, cũng cần kiểm tra tính tiến triển: một thao tác có thể hoàn tất sau một số lần retry hay có thể bị một luồng khác làm chậm vô hạn?

## 14. Tự kiểm tra

1. Vì sao CAS có thể thành công dù con trỏ đã thay đổi trong khoảng giữa hai lần đọc?
2. Trong ví dụ stack, T1 giữ A và B. T2 pop A, pop B rồi push A. Vì sao CAS của T1 có thể làm top trỏ đến B đã bị gỡ?
3. Khác nhau giữa unlink và reclaim là gì?
4. Tagged pointer thay đổi phép so sánh như thế nào, và vì sao nó không tự ngăn use-after-free?
5. Hazard pointer yêu cầu reader xác nhận lại con trỏ nguồn sau khi công bố để làm gì?
6. Vì sao một reader bị treo có thể làm epoch-based reclamation giữ lại nhiều bộ nhớ?
7. Grace period của RCU bảo đảm điều gì trước khi phiên bản cũ được thu hồi?
8. Một thuật toán cần cả tagged pointer lẫn hazard pointer trong trường hợp nào?
9. Nếu một reader có thể truy cập cả nút hiện tại và nút kế tiếp, cần bảo vệ những địa chỉ nào trước khi dereference?
10. Những phép đo nào giúp so sánh hazard pointer, epoch-based reclamation và RCU trên workload thực tế?

Khi trả lời, hãy phân biệt **nhận biết trạng thái đã đổi** với **bảo đảm vùng nhớ còn sống**. Đó là hai phần riêng của bài toán truy cập đồng thời; giữ đúng ranh giới này giúp tránh cả lỗi ABA lẫn use-after-free.
