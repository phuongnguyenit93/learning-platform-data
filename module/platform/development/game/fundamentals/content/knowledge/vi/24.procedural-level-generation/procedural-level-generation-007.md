# Chạy một tập seed cố định, lưu phiên bản bộ sinh và đưa màn lỗi vào bộ kiểm thử hồi quy

> **Trọng tâm bài học:** Xây dựng bộ hồi quy cố định để phân biệt màn ứng viên còn đúng luật, bố cục có đổi so với golden hay không và lỗi cũ có thật sự tái hiện bằng đúng nguồn sinh hay không. **Nguyên tắc cốt lõi:** Giữ nguyên bằng chứng lỗi, khóa đầy đủ seed–cấu hình–phiên bản và chỉ công nhận kết quả ở đúng tầng đã kiểm; fingerprint giống nhau hoặc tìm được một đường thắng không thay thế các kiểm tra còn thiếu.

## Mục tiêu học tập

1. Lập danh sách ca kiểm thử hữu hạn từ seed, tham số và nhóm tình huống, thay vì chọn ngẫu nhiên rồi quên đầu vào.
2. Đóng gói thông tin tái hiện gồm phiên bản bộ sinh, thuật toán ngẫu nhiên, cấu hình, dữ liệu màn và phiên bản luật kiểm tra.
3. Phân biệt kiểm tra bất biến, so khớp dữ liệu chuẩn và xác nhận tái hiện lỗi.
4. Lưu một màn lỗi thành bằng chứng giữ nguyên được, đồng thời chạy lại yêu cầu tương ứng trên bản sửa.
5. Không biến kết quả hết ngân sách hoặc không có bộ sinh cũ thành một lần kiểm tra thành công.
6. Chuyển từ kiểm thử dữ liệu độc lập engine sang kiểm tra tích hợp, mà không nhận nhầm kết quả đồ thị là bằng chứng chơi được trong engine.

Một màn sinh theo quy tắc có thể chạy đúng hôm nay nhưng hỏng sau một thay đổi tưởng như chỉ liên quan đến trang trí. Ngược lại, nó có thể đổi hình dạng hoàn toàn mà vẫn đáp ứng mọi luật đã công bố. Hai tình huống đó cần hai kiểu kiểm tra khác nhau.

Bài này xây dựng một bộ hồi quy nhỏ cho trò chơi nhà kính. Nó trả lời ba câu hỏi riêng:

- Cùng đầu vào và đúng bản bộ sinh cũ có tái hiện được màn đã ghi nhận không?
- Màn ứng viên có thỏa luật di chuyển, chìa khóa và checkpoint trong mô hình không?
- Hình dạng gameplay có thay đổi so với bản chuẩn đã được duyệt không?

Không gộp ba câu thành “hash giống nhau là màn tốt”. Hash giúp nhận diện dữ liệu. Quy tắc kiểm tra mới quyết định tính hợp lệ trong một mô hình; việc chơi thử trong bản dựng mới cung cấp bằng chứng về trải nghiệm thực tế.

## 1. Bối cảnh và kiến thức đầu vào

Nên biết mảng hai chiều, hàng đợi, tập hợp, hàm thuần và tìm kiếm trạng thái cơ bản. Đoạn mã dùng JavaScript chạy trong Node.js, không cần gói ngoài. Nó không tạo scene, collider hay tệp lưu game; các nhãn cửa và chìa khóa đều là quy tắc của trò chơi ảo.

**Phạm vi ví dụ:** người chơi đi bốn hướng trên ô sàn, nhặt một chìa khóa vĩnh viễn, qua checkpoint, qua cửa và tới lối ra. Không có tiêu hao chìa khóa, chuyển động liên tục, vật lý, nhiều người chơi hay đồ vật chắn đường động. Nếu thêm những cơ chế đó, phải bổ sung trạng thái và luật chuyển, không chỉ tăng số seed.

## 2. Seed là đầu vào, không phải địa chỉ vĩnh viễn của màn

### 2.1 Vì sao “seed 17” chưa đủ?

Hãy tưởng tượng hai lần chạy đều dùng số 17:

- Lần trước gọi RNG ba lần để chọn nhánh, rồi một lần để chọn độ dài.
- Lần sau chèn thêm một lần gọi để chọn màu chậu cây trước khi chọn nhánh.

Trạng thái RNG ở bước chọn độ dài có thể khác. Cả hai lần đều có tính xác định nếu chạy lại đúng mã tương ứng; chúng không nhất thiết sinh cùng màn với nhau.

Một lỗi khác xuất hiện khi danh sách mẫu phòng được sắp theo thứ tự tải bất đồng bộ. Chỉ số ngẫu nhiên vẫn bằng nhau nhưng chỉ vào mẫu phòng khác. Đặt seed không tự cố định thứ tự dữ liệu, bộ lọc ứng viên, phép làm tròn hay thứ tự duyệt collection.

Trong một hợp đồng đã khóa, có thể hình dung:

\[
L = G(V_g, V_r, V_d, P, S)
\]

Trong đó:

- \(L\): dữ liệu màn gameplay;
- \(V_g\): phiên bản triển khai bộ sinh;
- \(V_r\): định nghĩa RNG và cách rút số;
- \(V_d\): phiên bản dữ liệu đầu vào như mẫu phòng;
- \(P\): toàn bộ cấu hình đã giải quyết giá trị mặc định;
- \(S\): seed thuộc miền xác định rõ.

Nếu một thành phần thay đổi, không còn là cùng yêu cầu tái hiện. Có thể chạy nó như một ứng viên nâng cấp, nhưng phải ghi rõ điều đó.

### 2.2 Ghi phiên bản nào?

| Thành phần | Ví dụ trong bài | Điều cần biết khi tái hiện |
|---|---|---|
| Bộ sinh | `garden-grid`, `1.0.1` | Phiên bản thuật toán, không phải chỉ phiên bản trò chơi |
| Triển khai RNG | `lcg32-v1` | Cách cập nhật trạng thái 32 bit và cách dùng kết quả |
| Schema màn | `grid-v1` | Diễn giải hàng, tọa độ, cửa, chìa khóa |
| Phép chiếu để so sánh | `gameplay-array-v1` | Trường nào tham gia nhận diện gameplay |
| Bộ luật kiểm tra | `grid-keys-cp-v1` | Định nghĩa đi được, thắng và trạng thái mắc kẹt |
| Cấu hình | kích thước, phần trăm nhánh, số mục trang trí | Bao gồm giá trị mặc định đã được chốt |
| Mã nguồn hoặc gói dựng | `codeId` minh họa | Trong dự án thật phải dẫn tới đúng mã/gói còn lấy lại được |
| Môi trường | runtime Node thực chạy, engine `none` | Không được ghi một engine chưa chạy như thể đã kiểm chứng |

Một nhãn phiên bản không lưu hộ mã nguồn. Nếu kho chỉ còn hàm mới, tệp có ghi “bản cũ” vẫn không đủ để tái hiện. Cần giữ revision, gói công cụ hoặc ảnh môi trường theo quy trình lưu trữ của nhóm. Có thể lấy định danh revision bằng công cụ quản lý mã, nhưng revision cũng chưa bao gồm thay đổi chưa lưu vào revision, plugin ngoài hoặc tài nguyên tải về. [Tài liệu Git về `rev-parse`](https://git-scm.com/docs/git-rev-parse) mô tả cách giải quyết và xác minh tên revision; đừng coi một chuỗi đặt tên tùy ý là bằng chứng đã có bản mã tương ứng.

Trong ví dụ, registry giữ cả bộ sinh có lỗi và bộ sinh đã sửa trong cùng chương trình, với nhãn `inline-lesson-r1`. Đây là định danh của ví dụ giảng dạy, không phải mã commit có thật. Vì mã cũ vẫn có sẵn, phép tái hiện trong chương trình mới thực hiện được.

### 2.3 Không suy diễn bảo đảm từ tên phiên bản

Godot lưu ý thuật toán bên dưới `RandomNumberGenerator` là chi tiết triển khai. Bởi vậy, seed cũ không phải lời hứa rằng mọi bản engine tương lai đều sinh cùng chuỗi. [Godot 4.5, RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html) là ví dụ cụ thể cho lý do cần khóa phiên bản thay vì dựa vào trí nhớ về thuật toán hiện tại.

Cũng không nên suy “patch thì chắc chắn giữ nguyên mọi bản đồ”. Semantic Versioning dựa trên hợp đồng API mà dự án công bố. Nếu ánh xạ seed → hình dạng là phần tương thích công khai, thay nó có thể là thay đổi phá vỡ hợp đồng. Ví dụ ở đây chỉ cam kết tái hiện trong từng phiên bản, không cam kết giống nhau giữa `1.0.0-bug`, `1.0.1` và `2.0.0`. [Semantic Versioning 2.0.0](https://semver.org/) không thay thế việc định nghĩa rõ hợp đồng đó.

## 3. Chọn tập seed cố định có mục đích

### 3.1 Một ma trận nhỏ nhưng đọc được

Bộ chính của bài dùng ba cấu hình, mỗi cấu hình có tám seed:

| Hồ sơ | Kích thước ô | Xác suất thử nhánh | Số mục trang trí |
|---|---:|---:|---:|
| `p0` | 9 × 5 | 0% | 0 |
| `p1` | 11 × 7 | 60% | 4 |
| `p2` | 13 × 9 | 100% | 32 |

Seed cố định là `0, 1, 2, 3, 4, 17, 42, 4294967295`.

Có **24 ca**, không phải tích chéo riêng mọi chiều rộng, chiều cao và xác suất. ID `p1-s5` chỉ hồ sơ thứ hai, seed ở vị trí thứ sáu trong danh sách. ID không được dùng thay cho giá trị seed trong bằng chứng; thay thứ tự danh sách mà vẫn giữ ID sẽ gây hiểu sai nếu không cập nhật manifest.

Các giá trị biên có lý do:

- `0` và `4294967295` kiểm tra miền số nguyên không dấu 32 bit.
- Không nhánh tạo một hình học dễ tự đối chiếu.
- Luôn thử nhánh tạo nhiều ô hơn, dễ lộ lỗi ngân sách trạng thái.
- Trang trí tối đa kiểm tra phép chiếu gameplay có thật sự độc lập với dữ liệu trang trí hay không.
- Seed nhỏ liên tiếp không đại diện cho toàn bộ không gian; chúng chỉ là các ca được giữ nguyên để phát hiện hồi quy.

Một tập seed cố định có ích vì trước và sau thay đổi đều chạy cùng đầu vào. Nó không trở thành mẫu thống kê đại diện chỉ vì số lượng tròn, và seed khác nhau có thể trùng một bố cục.

### 3.2 Ba lớp corpus nên tách nhau

1. **Ca ranh giới có chủ đích:** kích thước nhỏ nhất, lớn nhất, không nhánh, đầu vào sai, ngân sách quá thấp.
2. **Ca hồi quy từ lỗi đã biết:** dữ liệu màn và yêu cầu gốc đã được lưu khi phát hiện lỗi.
3. **Ca thăm dò bổ sung:** seed mới, thay đổi tham số hoặc sinh theo thuộc tính nhằm tìm điều chưa nghĩ tới.

Lớp ba mở rộng khả năng phát hiện. Lớp một và hai giữ ổn định bài kiểm tra trước mỗi thay đổi. Khi một lượt thăm dò phát hiện lỗi, lưu ca đó trước rồi mới sửa; đừng hy vọng lần thăm dò tiếp theo lại rút đúng số.

Không cần đưa mọi lỗi vào cùng một tập khổng lồ. Một nhóm nhỏ chạy nhanh trước mỗi thay đổi, nhóm sâu chạy ở một bước kiểm tra khác, nhưng cả hai phải công bố rõ phạm vi. “Chạy 24/24 ca nhanh” không được ghi thành “toàn bộ seed đã qua”.

### 3.3 Ngân sách là một phần kết quả

Ví dụ giới hạn:

- tối đa 256 ca trong một lời gọi bộ chạy;
- mỗi ca tối đa 2.000 trạng thái theo hợp đồng API của checker;
- bộ chuẩn dùng 24 ca, giới hạn 500 trạng thái cho mỗi ca;
- lưới lớn nhất 13 × 9 và hai cờ boolean, nên có tối đa \(13 \times 9 \times 4 = 468\) trạng thái trừu tượng.

Giới hạn 500 đủ để duyệt đầy đủ miền trạng thái được khai báo này. Nó không suy ra engine cũng chạy nhanh hay ít bộ nhớ. Số trạng thái không phải mili giây CPU, và các phép tính kiểm tra schema, duyệt ô phụ vẫn có chi phí riêng.

Nếu hạ ngân sách xuống một trạng thái, checker trả `UNKNOWN` khi chuẩn bị thêm trạng thái thứ hai. Nó không trả “không có lối ra”. Lượt tìm kiếm chưa kết thúc không chứng minh không có lời giải.

Bộ chạy từ chối manifest rỗng, trùng ID hoặc vượt số ca cho phép trước khi sinh màn. Nó không âm thầm cắt danh sách rồi báo xanh trên phần đã chạy.

## 4. Ba phép kiểm tra không được nhập làm một

### 4.1 Kiểm tra bất biến: điều gì vẫn phải đúng?

Các bất biến gameplay ở ví dụ:

- Dữ liệu có đúng schema và tọa độ nằm trên sàn.
- Người chơi có thể đi tới một trạng thái thắng: ở lối ra, đã nhặt chìa khóa và đã qua checkpoint.
- Từ mọi trạng thái đã đạt tới được, vẫn còn một đường tới thắng.
- Không tồn tại đường nối đầu vào với lối ra nếu loại bỏ ô cửa; nghĩa là cửa không bị bỏ qua trong mô hình này.
- Tương tự, checkpoint là điểm bắt buộc khi coi mọi cửa đều mở.

Checker xây đồ thị trạng thái `(ô, đã có chìa, đã qua checkpoint)`. Nó không gọi lại hàm “chọn đường đúng” của bộ sinh để kết luận đường đó đúng. Sau duyệt thuận, duyệt ngược từ các trạng thái thắng xác định trạng thái nào còn có thể hoàn thành.

Tuy vậy, “độc lập” ở đây là tách logic sinh và logic duyệt luật, không phải tuyên bố checker đã được chứng minh hoàn hảo. Chúng vẫn dùng cùng hợp đồng dữ liệu. Cần kiểm thử checker bằng ca tốt đã hiểu, ca xấu đã hiểu và các biến đổi nhỏ có kết quả kỳ vọng rõ ràng.

### 4.2 So bản chuẩn chính xác: cái gì không được tự ý đổi?

Một bản chuẩn, thường gọi là golden, là dữ liệu kỳ vọng đã được xem xét và chấp nhận. Trong ví dụ, nó là chuỗi mảng JSON literal của một hành lang 9 × 5.

Điểm quan trọng: **bản chuẩn không được tính bằng chính hàm đang kiểm tra trong cùng lần chạy**. Nếu viết `expected = generate(seed)` rồi so với một lần `generate(seed)` khác, ta chủ yếu kiểm tính xác định hiện tại. Cả hai lần có thể cùng lặp lại lỗi mới.

Bản chuẩn phải:

- được tạo và duyệt trong một lần có ngữ cảnh;
- giữ cố định trong bộ kiểm thử;
- có tiêu chí thay đổi và người xem xét;
- được so cùng hợp đồng canonical và thông tin phiên bản tương ứng.

Ví dụ dịch chìa khóa từ ô `(2,2)` sang `(3,2)` trong hành lang:

- mọi trạng thái vẫn có thể hoàn thành;
- cửa và checkpoint vẫn bắt buộc;
- checker bất biến vẫn `PASS`;
- chuỗi gameplay khác bản chuẩn.

Đó có thể là thay đổi hợp lý, nhưng không phải “không thay đổi”. Nếu mục tiêu của golden là giữ đúng bố cục đã thiết kế, cần xem diff và duyệt; không được dùng `PASS` của bất biến để tự ghi đè bản chuẩn.

### 4.3 Tái hiện lỗi: có đúng vấn đề cũ không?

Một bản sửa chỉ có ý nghĩa khi biết chính xác lỗi cũ:

1. Đọc bản ghi lỗi.
2. Xác minh dữ liệu đã lưu khớp fingerprint.
3. Chạy đúng yêu cầu trên đúng bộ sinh cũ.
4. So phép chiếu gameplay của màn tái sinh với dữ liệu đã lưu.
5. Kiểm tra bộ luật cũ vẫn phát hiện lỗi đã ghi nhận.
6. Chạy cùng seed và cấu hình trên bộ sinh ứng viên.
7. Kiểm tra ứng viên bằng luật hiện hành; giữ bằng chứng cũ nguyên vẹn.

Nếu bước ba không thực hiện được vì không còn bộ sinh, phải nói “chỉ kiểm tra lại được snapshot”, không nói “đã tái hiện bộ sinh”. Snapshot vẫn rất có giá trị để kiểm thử checker và engine adapter, chỉ khác loại bằng chứng.

### 4.4 Đọc trạng thái chính xác

| Trạng thái | Ý nghĩa | Có đủ để nhận ứng viên không? |
|---|---|---|
| `PASS` | Các luật đã khai báo qua trong mô hình và ngân sách đủ | Chỉ qua tầng đó, chưa qua golden hoặc engine |
| `FAIL` | Có phản ví dụ hoặc vi phạm xác định được | Không |
| `INVALID` | Màn sai hợp đồng dữ liệu | Không |
| `UNKNOWN` | Chưa đủ ngân sách để kết luận | Không |
| `ERROR` | Bộ sinh hoặc bộ công cụ phát sinh lỗi chạy | Không |

Một fixture cố ý xấu trả `FAIL` có thể khiến **bài kiểm tra bộ phát hiện lỗi** thành công. Nhưng ứng viên do bộ sinh sản xuất trả `FAIL` không được đổi tên thành thành công. Phân biệt mục tiêu kiểm thử và đối tượng đang được kiểm.

## 5. Nhận diện dữ liệu: canonical trước, hash sau

### 5.1 Hash phụ thuộc vào byte nào?

Trong bài, chuỗi canonical là mảng theo thứ tự cố định:

\[
[\text{canonicalVersion}, \text{schema}, w, h, \text{rows},
 \text{start}, \text{checkpoint}, \text{exit}, \text{key}, \text{gate}]
\]

Các tọa độ là `[x,y]`, gốc trên trái, `y` tăng xuống dưới. Dòng `rows[y]` có đúng `width` ký tự. `#` là tường, `.` là sàn. Biên ngoài luôn là tường.

Trang trí không nằm trong phép chiếu gameplay. Đó là **quyết định của schema trong bài**: vật trang trí không có collider, không đổi tầm nhìn và không làm đổi khả năng tương tác. Nếu một cây trong dự án thật che bảng chỉ dẫn hoặc chắn lối, loại cây ấy khỏi kiểm tra gameplay là sai hợp đồng. Khi đó cần phân loại lại tài nguyên hoặc bổ sung phép chiếu/kiểm tra tương ứng.

Metadata phiên bản cũng không trộn vào hash hình dạng. Nhờ vậy có thể hỏi riêng:

- Hai phiên bản có sinh cùng dữ liệu gameplay không?
- Chúng có cùng danh tính triển khai không?

Hai câu có đáp án độc lập. Cần so metadata ở tầng hợp đồng, không dựa vào một hash tổng duy nhất để đoán chuyện gì thay đổi.

### 5.2 Vì sao không gọi đây là JCS?

`JSON.stringify` trên một object nhận từ nhiều nguồn không tự giải quyết mọi yêu cầu chuẩn hóa. Bài dùng một mảng chứa dữ liệu hẹp, đã kiểm tra, không dùng số thực hay object tùy ý trong chuỗi canonical. Vì thứ tự mảng được định nghĩa rõ nên phép so cụ thể này xác định được.

Đây không phải cài đặt JSON Canonicalization Scheme tổng quát. [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) mô tả một cơ chế rộng hơn với các ràng buộc biểu diễn và sắp xếp thuộc tính. Nếu dự án cần tương tác đa ngôn ngữ theo chuẩn ấy, dùng một triển khai phù hợp và kiểm thử tương thích; đừng chỉ gắn tên JCS cho một hàm sắp khóa tự viết.

Các chuỗi định danh gameplay trong ví dụ đều là token ASCII cố định. Việc so nội dung văn bản dịch, Unicode tương đương, số thực hoặc thứ tự entity có ý nghĩa khác cần hợp đồng riêng.

### 5.3 SHA-256 là dấu nhận diện, không phải chứng nhận

Chương trình băm UTF-8 bằng `node:crypto`, xuất hex. [Tài liệu Node về `createHash`](https://nodejs.org/docs/latest-v24.x/api/crypto.html#cryptocreatehashalgorithm-options) giải thích API dùng trong ví dụ.

Khi hash khác, dữ liệu so sánh chắc chắn không giống byte theo phép băm ấy. Khi hash trùng, trong công việc hồi quy thông thường nó là fingerprint tiện dụng, nhưng bài còn so chuỗi canonical trực tiếp ở bước tái hiện và so literal ở golden. Không cần biến một dấu nhận diện thành lập luận duy nhất.

Một người có quyền sửa cả snapshot lẫn hash có thể thay cả hai. Không có chữ ký, quyền ghi hay nguồn tin cậy được thiết lập chỉ bằng việc tính SHA-256. Artifact của bài là dữ liệu nội bộ được tin cậy trong bộ kiểm thử, không phải định dạng nhập an toàn tùy ý từ Internet.

## 6. Lưu đúng xuất xứ: lỗi được sinh và fixture được viết tay

### 6.1 Bản ghi lỗi được sinh

Với bản có lỗi `1.0.0-bug`, seed chia hết cho bốn đặt chìa khóa sau chính cửa cần chìa. Seed 0, cấu hình hành lang 9 × 5 là ca dễ nhìn:

- start `(1,2)`;
- chìa khóa `(6,2)`;
- checkpoint `(4,2)`;
- cửa `(5,2)`;
- lối ra `(7,2)`.

Không thể qua cửa để lấy chìa, nên không có trạng thái thắng. Checker duyệt được 7 trạng thái, cả 7 không thể tới thắng. Số trạng thái không chỉ là số ô: cùng một ô có thể xuất hiện với cờ checkpoint khác nhau.

Artifact lưu **cả** yêu cầu và dữ liệu đã sinh. Yêu cầu cho phép chạy lại nguồn gây lỗi; dữ liệu giữ bằng chứng ngay cả khi phiên bản cũ khó khởi động về sau.

Thông tin tối thiểu nên có:

- ID/phiên bản định dạng artifact;
- origin là generated;
- seed nguyên vẹn, không ép kiểu;
- cấu hình đã chốt;
- phiên bản generator, RNG, schema, canonical và validator;
- định danh gói/mã triển khai;
- môi trường thực chạy;
- dữ liệu màn, chuỗi canonical và fingerprint;
- luật vi phạm, ngân sách và kết quả gốc.

Có thể thêm đường tái hiện trong engine, ảnh/trace và bước thao tác khi chúng thực sự được thu. Không được bịa ảnh hay thời gian CPU để tệp trông đầy đủ.

### 6.2 Fixture được viết tay

Ta cũng viết trực tiếp một hành lang có chìa sau cửa, rồi dùng nó để kiểm tra rằng checker biết từ chối. Fixture này có cùng nội dung hình học với một lỗi được sinh vẫn không có nghĩa ta đã quan sát bộ sinh tạo nó.

Origin thích hợp là:

- `kind: "authored"`;
- `fixtureId: "key-behind-own-gate"`;
- phiên bản fixture;
- dữ liệu và kết quả kỳ vọng.

Nó **không có seed và không có yêu cầu bộ sinh**. Không gán seed 0 chỉ vì thử một lần thấy trùng dữ liệu. Xuất xứ là câu chuyện bằng chứng đã xảy ra, không phải một trường điền cho hết chỗ trống.

Một ca đã được thu nhỏ thủ công cũng cần giữ liên kết với artifact gốc. Bản gốc giữ seed/phiên bản gốc; bản thu nhỏ là fixture dẫn xuất có ghi cách thay đổi. Nếu không còn sinh ra bản thu nhỏ bằng yêu cầu cũ, không quảng cáo nó là kết quả trực tiếp của yêu cầu ấy.

### 6.3 Không cập nhật bằng chứng cũ tại chỗ

Sau sửa, “kết quả kỳ vọng” của hai phép thử khác nhau:

- **Snapshot xấu gốc:** checker vẫn phải phát hiện lỗi.
- **Yêu cầu gốc chạy trên bản sửa:** dữ liệu mới phải qua bất biến.

Đổi snapshot xấu thành snapshot tốt và giữ nguyên tên “lỗi đã tái hiện” sẽ mất công cụ kiểm tra detector. Cũng không nên bắt snapshot mới phải cùng hash với snapshot xấu; sửa vị trí chìa khóa tất nhiên đổi hash gameplay.

## 7. Ví dụ hoàn chỉnh: bộ hồi quy nhà kính

### 7.1 Hợp đồng đầu vào, sản phẩm và quyết định thiết kế

**Đầu vào tái hiện:** ba hồ sơ `p0`–`p2`, tám seed nêu ở mục 3, các bản bộ sinh có trong registry và ngân sách 500 trạng thái mỗi ca. **Sản phẩm hoàn chỉnh:** một chương trình chạy độc lập, báo cáo JSON 24 ca của ứng viên, golden literal và artifact lỗi generated/authored riêng; mục 7.3 công bố kết quả kỳ vọng để tự đối chiếu. Chỉ nhận tầng dữ liệu khi bản sửa qua bất biến, không có ca bị cắt và những phép so bắt buộc khớp; `UNKNOWN`, sai runtime hoặc thiếu bộ sinh cũ phải được giữ là nhánh chưa đạt/chưa tái hiện, không tự thay thế phiên bản.

Ví dụ có ba phiên bản bộ sinh:

- `1.0.0-bug`: seed chia hết cho bốn đặt chìa khóa sau cửa.
- `1.0.1`: đặt chìa trước cửa.
- `2.0.0`: vẫn đặt chìa đúng, nhưng đảo phía trên/dưới của các nhánh để minh họa thay đổi hình dạng có chủ đích.

Đây đều là phiên bản minh họa trong cùng file, không phải bản phát hành có thật của một engine.

Một số lựa chọn đáng chú ý:

1. **RNG layout và decor riêng.** Thay số mục trang trí không đẩy trạng thái RNG của bố cục. Hàm LCG được viết rõ để ví dụ không phụ thuộc RNG mặc định của runtime.
2. **Nhánh cách nhau một cột.** Chúng là các hốc thẳng đứng, không tạo cầu nối ngang vòng qua cửa hoặc checkpoint. Dù vậy checker vẫn kiểm bỏ qua cửa/checkpoint để phát hiện lỗi sửa mã sau này.
3. **Checker duyệt trạng thái, không chỉ ô.** Cờ chìa và checkpoint là phần của tình trạng gameplay.
4. **Kết thúc thắng là trạng thái terminal.** Ví dụ không định nghĩa việc đi tiếp sau khi đã thắng. Nếu trò chơi cho phép tiếp tục, phải sửa quan hệ chuyển.
5. **Giữ lại mọi trạng thái đã đạt.** Chỉ tìm một đường thắng sẽ bỏ sót softlock. Duyệt ngược xác định khả năng hoàn thành từ từng trạng thái trong đồ thị đã duyệt đầy đủ.
6. **Golden là literal.** Nó không được dựng bằng chính bộ sinh đang kiểm trong lần chạy.
7. **Replay khóa môi trường.** Ví dụ yêu cầu runtime đã ghi trùng runtime hiện tại. Dự án thật có thể hỗ trợ nhiều runtime, nhưng đó phải là một chế độ kiểm tra tương thích được định nghĩa rõ, không lặng lẽ bỏ qua khác biệt.

RNG trong bài có miền 32 bit và có thể dùng phép modulo gây thiên lệch nhỏ. Nó đủ minh họa tính tái hiện của một thuật toán đã định nghĩa; không phải RNG bảo mật, không chứng minh chất lượng thống kê hay tính độc lập xác suất giữa hai luồng.

### 7.2 Chạy chương trình

Lưu toàn bộ khối sau thành một tệp, chẳng hạn `regression.cjs`, rồi chạy `node regression.cjs` trong môi trường học tập của bạn. Không chạy từng mảnh rời vì phần cuối chứa dữ liệu chuẩn và kiểm tra phụ thuộc các hàm ở đầu.

Chương trình chỉ làm việc trong bộ nhớ và in báo cáo. Nó không ghi đè artifact hoặc golden trên đĩa. Việc lưu tệp artifact trong dự án thật được bàn ở mục tiếp theo.

Đã chạy ví dụ bằng Node.js `v24.24.0`; không dùng package ngoài.

```javascript
"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
let checks = 0;
const eq = (a,b) => { assert.deepStrictEqual(a,b); checks++; };
const ok = x => { assert.ok(x); checks++; };
const throws = (f, pattern) => { assert.throws(f,pattern); checks++; };
const clone = x => JSON.parse(JSON.stringify(x));
const RULES = "grid-keys-cp-v1";
const CANON = "gameplay-array-v1";
const REGISTRY = Object.freeze({
  "1.0.0-bug": Object.freeze({ codeId:"inline-lesson-r1", rng:"lcg32-v1" }),
  "1.0.1": Object.freeze({ codeId:"inline-lesson-r1", rng:"lcg32-v1" }),
  "2.0.0": Object.freeze({ codeId:"inline-lesson-r1", rng:"lcg32-v1" })
});
function need(condition, code) {
  if (!condition) throw new Error(code);
}
function exactKeys(o, wanted, code) {
  need(o && Object.getPrototypeOf(o) === Object.prototype, code);
  const got = Object.keys(o).sort();
  const want = [...wanted].sort();
  need(got.length === want.length &&
       got.every((x,i) => x === want[i]), code);
}
function integer(x, lo, hi) {
  return Number.isSafeInteger(x) && x >= lo && x <= hi;
}
function inputOf(x) {
  exactKeys(x, ["width","height","branchPercent","decorCount"], "INPUT_KEYS");
  need([9,11,13].includes(x.width) && [5,7,9].includes(x.height), "INPUT_SIZE");
  need(integer(x.branchPercent,0,100), "INPUT_BRANCH");
  need(integer(x.decorCount,0,32), "INPUT_DECOR");
  return {width:x.width,height:x.height,
          branchPercent:x.branchPercent,decorCount:x.decorCount};
}
function request(seed, input, version) {
  need(integer(seed,0,0xffffffff), "SEED_UINT32");
  need(Object.hasOwn(REGISTRY,version), "GENERATOR_UNAVAILABLE");
  return {seed,input:inputOf(input),version};
}
function lcg32(seed) {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(1664525,state) + 1013904223) >>> 0;
    return state;
  };
}
function generate(seed, rawInput, version) {
  const r = request(seed,rawInput,version), p = r.input;
  const layoutRng = lcg32(seed);
  const decorRng = lcg32((seed ^ 0xa5a5a5a5) >>> 0);
  const y0 = Math.floor(p.height/2);
  const a = Array.from({length:p.height},
                      () => Array(p.width).fill("#"));
  for (let x=1;x<p.width-1;x++) a[y0][x] = ".";
  for (let x=2;x<p.width-2;x+=2) {
    if (layoutRng()%100 >= p.branchPercent) continue;
    let side = layoutRng()%2 === 0 ? -1 : 1;
    if (version === "2.0.0") side = -side;
    const length = 1 + layoutRng()%(y0-1);
    for (let d=1;d<=length;d++) a[y0+side*d][x] = ".";
  }
  const floor = [];
  for (let y=0;y<p.height;y++)
    for (let x=0;x<p.width;x++)
      if (a[y][x] === ".") floor.push([x,y]);
  const decor = [];
  for (let i=0;i<p.decorCount;i++) {
    const [x,y] = floor[decorRng()%floor.length];
    decor.push([x,y,decorRng()%2 === 0 ? "leaf" : "flower"]);
  }
  const broken = version === "1.0.0-bug" && seed%4 === 0;
  return {
    schema:"grid-v1",width:p.width,height:p.height,
    rows:a.map(row=>row.join("")),
    start:[1,y0],checkpoint:[Math.floor(p.width/2),y0],
    exit:[p.width-2,y0],key:[broken ? p.width-3 : 2,y0],
    gate:[p.width-4,y0],decor
  };
}
function shape(level) {
  exactKeys(level,["schema","width","height","rows",
                  "start","checkpoint","exit","key","gate","decor"],"LEVEL_KEYS");
  need(level.schema === "grid-v1", "SCHEMA");
  need([9,11,13].includes(level.width) &&
       [5,7,9].includes(level.height), "LEVEL_SIZE");
  need(Array.isArray(level.rows) && level.rows.length === level.height, "ROWS");
  for (const row of level.rows)
    need(typeof row === "string" && row.length === level.width &&
         /^[#.]+$/.test(row), "ROW");
  for (let y=0;y<level.height;y++)
    for (let x=0;x<level.width;x++)
      if (x===0 || y===0 || x===level.width-1 || y===level.height-1)
        need(level.rows[y][x] === "#", "BORDER");
  const seen = new Set();
  for (const name of ["start","checkpoint","exit","key","gate"]) {
    const p = level[name];
    need(Array.isArray(p) && p.length===2 &&
         integer(p[0],0,level.width-1) &&
         integer(p[1],0,level.height-1), "POINT");
    need(level.rows[p[1]][p[0]] === ".", "POINT_BLOCKED");
    const id = p[1]*level.width+p[0];
    need(!seen.has(id), "POINT_OVERLAP"); seen.add(id);
  }
  need(Array.isArray(level.decor) && level.decor.length<=32, "DECOR");
  for (const d of level.decor)
    need(Array.isArray(d) && d.length===3 &&
         integer(d[0],0,level.width-1) &&
         integer(d[1],0,level.height-1) &&
         level.rows[d[1]][d[0]]==="." &&
         ["leaf","flower"].includes(d[2]), "DECOR_ITEM");
  return level;
}
function canonical(level) {
  shape(level);
  // This schema-specific array format is NOT a generic JSON canonicalizer.
  return JSON.stringify([
    CANON,level.schema,level.width,level.height,level.rows,
    level.start,level.checkpoint,level.exit,level.key,level.gate
  ]);
}
function sha(text) {
  return createHash("sha256").update(text,"utf8").digest("hex");
}
function analyze(level, maxStates=500) {
  need(integer(maxStates,1,2000), "STATE_BUDGET");
  try { shape(level); }
  catch (e) { return {status:"INVALID",rules:RULES,issue:e.message}; }
  const w=level.width, h=level.height;
  const cell = p => p[1]*w+p[0];
  const start=cell(level.start), gate=cell(level.gate);
  const key=cell(level.key), cp=cell(level.checkpoint), exit=cell(level.exit);
  const adjacent = p => {
    const x=p%w, y=Math.floor(p/w), out=[];
    for (const [dx,dy] of [[1,0],[0,1],[-1,0],[0,-1]]) {
      const nx=x+dx, ny=y+dy;
      if (nx>=0 && nx<w && ny>=0 && ny<h && level.rows[ny][nx]===".")
        out.push(ny*w+nx);
    }
    return out;
  };
  // Check bypasses independently of the generator: every gate is open here.
  function exitWithout(blocked) {
    const q=[start], visited=new Set(q);
    for(let i=0;i<q.length;i++) {
      if(q[i]===exit) return true;
      for(const n of adjacent(q[i]))
        if(n!==blocked && !visited.has(n)) {visited.add(n);q.push(n);}
    }
    return false;
  }
  const stateKey = (p,k,c) => p+":"+Number(k)+":"+Number(c);
  const initial={p:start,k:start===key,c:start===cp};
  const id0=stateKey(initial.p,initial.k,initial.c);
  const q=[id0], states=new Map([[id0,initial]]);
  const reverse=new Map([[id0,[]]]), winners=[];
  for(let head=0;head<q.length;head++) {
    const id=q[head], s=states.get(id);
    if(s.p===exit && s.k && s.c) {winners.push(id);continue;}
    for(const p of adjacent(s.p)) {
      if(p===gate && !s.k) continue;
      const t={p,k:s.k||p===key,c:s.c||p===cp};
      const next=stateKey(t.p,t.k,t.c);
      if(!states.has(next)) {
        if(states.size===maxStates)
          return {status:"UNKNOWN",rules:RULES,issue:"STATE_BUDGET",
                  reached:states.size};
        states.set(next,t);q.push(next);reverse.set(next,[]);
      }
      reverse.get(next).push(id);
    }
  }
  const canWin=new Set(winners), back=[...winners];
  for(let i=0;i<back.length;i++)
    for(const prev of reverse.get(back[i]))
      if(!canWin.has(prev)) {canWin.add(prev);back.push(prev);}
  const stranded=q.filter(id=>!canWin.has(id));
  const issues=[];
  if(winners.length===0) issues.push("NO_WIN");
  if(stranded.length>0) issues.push("STRANDED_STATE");
  if(exitWithout(gate)) issues.push("GATE_BYPASS");
  if(exitWithout(cp)) issues.push("CHECKPOINT_BYPASS");
  return {status:issues.length ? "FAIL":"PASS",rules:RULES,
          reached:states.size,winners:winners.length,
          stranded:stranded.length,issues};
}
function provenance(req) {
  const r=request(req.seed,req.input,req.version);
  return {generatorId:"garden-grid",generatorVersion:r.version,
          codeId:REGISTRY[r.version].codeId,rng:REGISTRY[r.version].rng,
          input:r.input,seed:r.seed,schema:"grid-v1",canonical:CANON,
          rules:RULES,environment:{engine:"none",runtime:process.version}};
}
function captureFailure(req, maxStates=500) {
  const p=provenance(req);
  const level=generate(p.seed,p.input,p.generatorVersion);
  const audit=analyze(level,maxStates);
  need(audit.status==="FAIL","NOT_A_CONFIRMED_FAILURE");
  const text=canonical(level);
  return {format:"regression-artifact-v1",origin:{kind:"generated",request:p},
          maxStates,level,gameplayText:text,sha256:sha(text),audit};
}
function authoredFailure(level, fixtureId) {
  need(typeof fixtureId==="string" && /^[a-z0-9-]{1,64}$/.test(fixtureId),"FIXTURE_ID");
  const audit=analyze(level,500);
  need(audit.status==="FAIL","NOT_A_CONFIRMED_FAILURE");
  const text=canonical(level);
  return {format:"regression-artifact-v1",
          origin:{kind:"authored",fixtureId,fixtureVersion:1},
          maxStates:500,level:clone(level),gameplayText:text,
          sha256:sha(text),audit};
}
function verifyArtifact(record) {
  need(record && record.format==="regression-artifact-v1","ARTIFACT_FORMAT");
  const text=canonical(record.level);
  need(record.gameplayText===text && record.sha256===sha(text),"ARTIFACT_INTEGRITY");
  need(record.audit && record.audit.rules===RULES &&
       record.audit.status==="FAIL","ARTIFACT_RULES");
  need(integer(record.maxStates,1,2000),"ARTIFACT_BUDGET");
  need(["generated","authored"].includes(record.origin?.kind),"ARTIFACT_ORIGIN");
  eq(analyze(record.level,record.maxStates),record.audit);
  return record;
}
function replayOriginal(raw) {
  const record=verifyArtifact(JSON.parse(raw));
  if(record.origin.kind==="authored")
    return {status:"SNAPSHOT_CONFIRMED",audit:record.audit};
  const p=record.origin.request;
  need(p.generatorId==="garden-grid" && p.schema==="grid-v1" &&
       p.canonical===CANON && p.rules===RULES,"REPLAY_CONTRACT");
  need(p.environment?.engine==="none" &&
       p.environment?.runtime===process.version,"REPLAY_ENVIRONMENT");
  const req=request(p.seed,p.input,p.generatorVersion);
  need(p.rng===REGISTRY[req.version].rng &&
       p.codeId===REGISTRY[req.version].codeId,"REPLAY_IMPLEMENTATION");
  const reproduced=generate(req.seed,req.input,req.version);
  need(canonical(reproduced)===record.gameplayText,"REPLAY_DIVERGED");
  need(sha(canonical(reproduced))===record.sha256,"REPLAY_HASH");
  eq(analyze(reproduced,record.maxStates),record.audit);
  return {status:"REPRODUCED",audit:record.audit};
}
function checkFix(raw, targetVersion) {
  const record=JSON.parse(raw);
  need(record.origin?.kind==="generated","NOT_GENERATED_PROVENANCE");
  replayOriginal(raw); // Do not call a different problem "fixed".
  const p=record.origin.request;
  const candidate=generate(p.seed,p.input,targetVersion);
  const audit=analyze(candidate,record.maxStates);
  return {oldVersion:p.generatorVersion,targetVersion,
          changed:canonical(candidate)!==record.gameplayText,
          status:audit.status,audit};
}
function runSuite(manifest, version, caseBudget=64) {
  need(integer(caseBudget,1,256) && Array.isArray(manifest) &&
       manifest.length>0 && manifest.length<=caseBudget,"CASE_BUDGET");
  const ids=new Set();
  for(const c of manifest) {
    need(c && typeof c.id==="string" && /^[a-z0-9-]{1,64}$/.test(c.id) &&
         !ids.has(c.id),"CASE_ID");
    ids.add(c.id);request(c.seed,c.input,version);
    need(integer(c.maxStates,1,2000),"STATE_BUDGET");
  }
  const results=manifest.map(c=>{
    try {
      const level=generate(c.seed,c.input,version);
      const audit=analyze(level,c.maxStates);
      if(audit.status==="INVALID") return {id:c.id,status:"INVALID",audit};
      return {id:c.id,status:audit.status,digest:sha(canonical(level)),audit};
    } catch(e) {
      return {id:c.id,status:"ERROR",issue:e.message};
    }
  });
  const status=["ERROR","INVALID","FAIL","UNKNOWN"].find(
    s=>results.some(r=>r.status===s)) || "PASS";
  return {status,total:results.length,results};
}
// The baseline below is literal, reviewed data, not generate(...) at runtime.
const PLAIN_GOLDEN = '["gameplay-array-v1","grid-v1",9,5,["#########","#########","#.......#","#########","#########"],[1,2],[4,2],[7,2],[2,2],[5,2]]';
const base={width:9,height:5,branchPercent:0,decorCount:0};
const seeds=[0,1,2,3,4,17,42,0xffffffff];
const profiles=[
  base,
  {width:11,height:7,branchPercent:60,decorCount:4},
  {width:13,height:9,branchPercent:100,decorCount:32}
];
const suite=[];
for(let i=0;i<profiles.length;i++)
  for(let j=0;j<seeds.length;j++)
    suite.push({id:"p"+i+"-s"+j,seed:seeds[j],
                input:clone(profiles[i]),maxStates:500});
const good=runSuite(suite,"1.0.1");
eq(good.status,"PASS");eq(good.total,24);
const reversed=runSuite([...suite].reverse(),"1.0.1");
const ordered = r=>[...r.results].sort((a,b)=>a.id.localeCompare(b.id));
eq(ordered(good),ordered(reversed));
for(const c of suite) {
  const a=generate(c.seed,c.input,"1.0.1");
  eq(a,generate(c.seed,c.input,"1.0.1"));
  const decorated=generate(c.seed,{...c.input,decorCount:32},"1.0.1");
  eq(canonical(a),canonical(decorated));
  eq(sha(canonical(a)),sha(canonical(decorated)));
  ok(analyze(a).reached<=a.width*a.height*4);
}
eq(canonical(generate(0,base,"1.0.1")),PLAIN_GOLDEN);
const changedButValid=generate(0,base,"1.0.1");
changedButValid.key=[3,2];
eq(analyze(changedButValid).status,"PASS");
ok(canonical(changedButValid)!==PLAIN_GOLDEN);
const branch={width:9,height:7,branchPercent:100,decorCount:0};
eq(analyze(generate(17,branch,"2.0.0")).status,"PASS");
ok(canonical(generate(17,branch,"1.0.1"))!==
   canonical(generate(17,branch,"2.0.0")));
const artifact=captureFailure({seed:0,input:base,version:"1.0.0-bug"});
const raw=JSON.stringify(artifact);
eq(artifact.audit.status,"FAIL");
eq(replayOriginal(raw).status,"REPRODUCED");
const fix=checkFix(raw,"1.0.1");
eq(fix.status,"PASS");eq(fix.changed,true);
eq(JSON.stringify(artifact),raw); // Old evidence not overwritten.
const hand=authoredFailure({
  schema:"grid-v1",width:9,height:5,
  rows:["#########","#########","#.......#","#########","#########"],
  start:[1,2],checkpoint:[4,2],exit:[7,2],key:[6,2],gate:[5,2],decor:[]
},"key-behind-own-gate");
ok(!Object.hasOwn(hand.origin,"seed"));
ok(!Object.hasOwn(hand.origin,"request"));
eq(replayOriginal(JSON.stringify(hand)).status,"SNAPSHOT_CONFIRMED");
throws(()=>checkFix(JSON.stringify(hand),"1.0.1"),/NOT_GENERATED/);
const damaged=clone(artifact); damaged.level.key=[2,2];
throws(()=>replayOriginal(JSON.stringify(damaged)),/ARTIFACT_INTEGRITY/);
const unknown=runSuite([{id:"tiny-budget",seed:0,input:base,maxStates:1}],"1.0.1");
eq(unknown.status,"UNKNOWN");eq(unknown.results[0].audit.reached,1);
throws(()=>runSuite(suite,"1.0.1",23),/CASE_BUDGET/);
throws(()=>runSuite([suite[0],suite[0]],"1.0.1"),/CASE_ID/);
throws(()=>runSuite([],"1.0.1"),/CASE_BUDGET/);
const otherRuntime=clone(artifact);
otherRuntime.origin.request.environment.runtime="not-this-runtime";
throws(()=>replayOriginal(JSON.stringify(otherRuntime)),/REPLAY_ENVIRONMENT/);
throws(()=>generate(-1,base,"1.0.1"),/SEED_UINT32/);
throws(()=>generate(0x100000000,base,"1.0.1"),/SEED_UINT32/);
throws(()=>generate("17",base,"1.0.1"),/SEED_UINT32/);
throws(()=>generate(0,{...base,branchPercent:101},"1.0.1"),/INPUT_BRANCH/);
throws(()=>generate(0,base,"missing"),/GENERATOR_UNAVAILABLE/);
throws(()=>captureFailure({seed:0,input:base,version:"1.0.1"}),/NOT_A_CONFIRMED/);
const bad=generate(0,base,"1.0.1");bad.rows[2]="#..x....#";
eq(analyze(bad).status,"INVALID");
const sameMeaning={...generate(0,base,"1.0.1")};
const reordered=Object.fromEntries(Object.entries(sameMeaning).reverse());
eq(canonical(reordered),canonical(sameMeaning));
const old=runSuite(suite,"1.0.0-bug");
eq(old.status,"FAIL");
eq(old.results.filter(x=>x.status==="FAIL").length,6);
console.log(JSON.stringify({
  fixedSuite:{status:good.status,total:good.total},
  oldSuite:{status:old.status,failed:old.results.filter(x=>x.status==="FAIL").length},
  generatedReplay:replayOriginal(raw).status,
  fixCandidate:fix.status,authoredReplay:replayOriginal(JSON.stringify(hand)).status,
  cappedSuite:unknown.status,plainGoldenSha256:sha(PLAIN_GOLDEN),
  upgrade:{invariant:"PASS",exact:"DIFF_REVIEW"},
  checks
},null,2));
```

### 7.3 Đầu ra và cách tự đối chiếu

Kết quả của chương trình trên:

```json
{
  "fixedSuite": {
    "status": "PASS",
    "total": 24
  },
  "oldSuite": {
    "status": "FAIL",
    "failed": 6
  },
  "generatedReplay": "REPRODUCED",
  "fixCandidate": "PASS",
  "authoredReplay": "SNAPSHOT_CONFIRMED",
  "cappedSuite": "UNKNOWN",
  "plainGoldenSha256": "5a9f890b4cce116cd5c909cf3ef7be86c9a37ec81784f26f74b64b812b66ac87",
  "upgrade": {
    "invariant": "PASS",
    "exact": "DIFF_REVIEW"
  },
  "checks": 139
}
```

**Vì sao bản cũ có sáu ca hỏng?** Trong danh sách có hai seed chia hết cho bốn: 0 và 4. Mỗi seed xuất hiện trong ba hồ sơ. Vì vậy bản có lỗi trả sáu màn không thể hoàn thành. Số 139 là số lần gọi assertion được bộ đếm của ví dụ ghi nhận; không phải số seed, số màn độc nhất hay số người chơi đã thử.

**Vì sao bộ mới qua nhưng vẫn có dòng `DIFF_REVIEW`?** Hai điều khác nhau được kiểm:

- Bản `1.0.1` qua bộ 24 ca và khớp golden hành lang.
- Với seed 17, cấu hình 9 × 7 và luôn thêm nhánh, bản `2.0.0` vẫn qua bất biến nhưng đảo các hốc từ trên xuống dưới hoặc ngược lại. Phép so chính xác với kết quả `1.0.1` phát hiện khác biệt; ví dụ không tự chấp nhận đó là golden mới.

**Vì sao chương trình không dừng khi chạy `oldSuite`?** Đây là phần minh họa detector phải phát hiện lỗi đã biết: assertion mong đợi trạng thái `FAIL`. Trong đường kiểm nhận bản sửa, chính `good.status` bắt buộc là `PASS`. Khi mang bộ chạy vào CI, không dùng logic “bất cứ kết quả nào cũng là kiểm thử thành công” cho ứng viên thật.

Ở cấu hình hành lang không nhánh:

| Phiên bản | Vị trí chìa | Trạng thái đạt tới | Thắng | Mắc kẹt |
|---|---:|---:|---:|---:|
| `1.0.0-bug`, seed 0 | (6,2) | 7 | 0 | 7 |
| `1.0.1`, seed 0 | (2,2) | 11 | 1 | 0 |

Những số này là kết quả đồ thị theo đúng luật chương trình, không phải số khung hình hay thời gian chơi. Cờ checkpoint làm cùng ô có thể được đếm nhiều lần ở các trạng thái khác nhau.

### 7.4 Đường xử lý một ca hỏng

```mermaid
flowchart TD
    A["Chọn ca cố định: seed và cấu hình"] --> B["Khóa bộ sinh, RNG và dữ liệu"]
    B --> C["Sinh snapshot gameplay"]
    C --> D["Kiểm schema và luật trong ngân sách"]
    D -->|"Không đủ ngân sách"| U["UNKNOWN: chưa đủ bằng chứng"]
    D -->|"Có lỗi xác định"| E["Giữ snapshot, yêu cầu và kết quả gốc"]
    D -->|"Qua luật"| P["So bản chuẩn nếu hợp đồng yêu cầu"]
    P -->|"Khác"| Q["Xem diff và duyệt có chủ đích"]
    P -->|"Giống"| R["Qua tầng dữ liệu đã khai báo"]
    E --> F["Tái hiện bằng đúng bộ sinh cũ"]
    F -->|"Thiếu bản cũ hoặc sai dữ liệu"| X["Báo chưa tái hiện được nguồn lỗi"]
    F -->|"Khớp gameplay và lỗi"| G["Chạy cùng yêu cầu trên ứng viên sửa"]
    G --> H["Kiểm bất biến và các ca lân cận"]
    H --> I["Kiểm engine, xuất bản dựng và chơi thử phù hợp"]
    Q --> I
    R --> I
```

Nhánh `UNKNOWN` không nối thẳng tới “qua”. Nhánh không tái hiện được cũng không nối thẳng tới “đã sửa”. Cần bổ sung bằng chứng hoặc ghi trạng thái chưa xác minh rõ ràng.

### 7.5 Những gì đã và chưa được kiểm tra

Ví dụ kiểm tra chạy được:

- ma trận 24 ca trên bản sửa;
- chạy cùng ca hai lần nhận cùng object dữ liệu;
- chạy manifest theo thứ tự ngược vẫn có cùng kết quả từng ID;
- thay số mục decor vẫn giữ chuỗi và hash gameplay;
- golden hành lang literal;
- một thay đổi gameplay vẫn hợp lệ nhưng khác golden;
- một thay đổi phiên bản đảo nhánh vẫn hợp lệ nhưng khác bản cũ;
- lỗi generated được lưu trong bộ nhớ, tái hiện và chạy thử bản sửa;
- authored fixture không có seed, chỉ được xác nhận lại snapshot;
- sửa snapshot mà không cập nhật fingerprint bị phát hiện;
- sai runtime, sai miền seed, ID trùng, manifest rỗng và ngân sách quá nhỏ.

Trong lần soạn, ngoài 139 checks nằm trong khối chương trình, các kiểm tra độc lập bổ sung đã chạy trên ba hồ sơ với seed 0–127, cùng các đáp án và ca provenance. Chúng không được biến thành khẳng định bao phủ mọi seed.

Chưa kiểm:

- tính đúng của engine adapter, collider, camera hoặc khả năng đi qua hành lang theo kích thước nhân vật thật;
- ánh sáng, tài nguyên tải bất đồng bộ, màn hình, phông chữ hay hiểu biết của người chơi;
- tái lập kết quả giữa các engine hoặc mọi phiên bản Node;
- độ đa dạng thống kê, tính bảo mật hoặc chất lượng ngẫu nhiên;
- lưu tệp bền vững, đứt điện khi ghi artifact hay cơ chế phân quyền;
- hiệu năng thực trên thiết bị đích.

`REPRODUCED` trong mã là **tái hiện đúng phép chiếu gameplay và kết quả audit của lỗi**, không phải tuyên bố byte-identical toàn bộ scene, ảnh chụp hay âm thanh. Nếu decor, tài nguyên hoặc scene tree cần tái hiện chính xác, tạo phép so tương ứng và lưu hợp đồng của nó riêng.

## 8. Biến lỗi mới thành một ca hồi quy dùng được lâu

### 8.1 Thu trước khi sửa

Khi tìm thấy màn hỏng, đừng bắt đầu bằng việc sửa vị trí chìa trong tệp duy nhất rồi đóng báo lỗi. Giữ lại hai thứ:

1. **Bằng chứng lỗi gốc:** snapshot, yêu cầu, kết quả, môi trường, mô tả tình huống.
2. **Tiêu chí chấp nhận bản sửa:** thuộc tính nào phải đúng khi chạy lại yêu cầu trên ứng viên.

Nếu lỗi chỉ xảy ra trong engine, cần thêm bước thao tác và trạng thái runtime. Ví dụ dữ liệu nói ô cửa đang mở nhưng collider vẫn tồn tại sau khi tải scene. Trường hợp này seed và bố cục hợp lệ chưa tái hiện đầy đủ lỗi; cần ghi thứ tự tải, phiên bản adapter và trạng thái cửa khi bắt đầu.

Một bản báo ngắn có thể chứa:

- “Loại lỗi: không có trạng thái thắng.”
- “Yêu cầu: generator `1.0.0-bug`, seed 0, cấu hình hành lang 9 × 5.”
- “Luật: `grid-keys-cp-v1`; ngân sách 500.”
- “Bằng chứng: 7 trạng thái, không có thắng, 7 trạng thái không còn đường hoàn thành.”
- “Tệp snapshot và fingerprint: giữ nguyên trong corpus.”
- “Chấp nhận: chạy cùng yêu cầu trên ứng viên cho `PASS`, không che kết quả bằng fallback chưa kiểm tra.”

Trong ví dụ, `captureFailure` chỉ thu lỗi `FAIL` có dữ liệu đúng schema. Nó cố ý không nhận `UNKNOWN` như lỗi không thể hoàn thành. Dự án thật cũng nên có bản ghi riêng cho lỗi schema, crash và hết ngân sách; đừng bỏ chúng khỏi báo cáo chỉ vì chưa thể tạo cùng loại artifact.

### 8.2 Một lỗi nên sinh ra ít nhất hai phép thử

**Thử detector trên snapshot xấu:**

- Dữ liệu cũ không đổi.
- Luật gốc hoặc phiên bản tương thích vẫn nhận ra lỗi.
- Nếu checker đột nhiên trả `PASS`, cần điều tra checker hoặc việc thay đổi luật, không tự tuyên bố lỗi đã biến mất.

**Thử bộ sinh ứng viên trên yêu cầu cũ:**

- Không thay seed hay tham số để né lỗi.
- Ghi phiên bản ứng viên riêng.
- Yêu cầu kết quả thỏa bất biến hiện hành.
- Thử thêm biên hoặc nhóm gần nguyên nhân lỗi, chẳng hạn các seed rơi vào cùng nhánh điều kiện.

Đối với lỗi ví dụ, chỉ sửa seed 0 sẽ không đủ: điều kiện có lỗi là `seed % 4 === 0`. Seed 4 trong bộ cố định cũng phải qua bản sửa; kiểm bổ sung seed 8 giúp phát hiện một bản vá chỉ đặc trị seed đầu tiên. Dùng phân tích nguyên nhân để chọn lân cận kiểm thử, không chỉ chọn các số gần nhau về giá trị.

### 8.3 Thu nhỏ phản ví dụ nhưng không làm mất quan hệ nhân quả

Một màn 200 phòng có thể chỉ cần ba phòng để thể hiện lỗi đặt chìa sau cửa. Có thể thu nhỏ để người đọc hiểu và checker chạy nhanh hơn. Nhưng cần kiểm lại hai điều:

1. Sau mỗi thay đổi, lỗi quan tâm vẫn tồn tại với cùng ý nghĩa.
2. Bản rút gọn không bị một lỗi khác làm checker từ chối trước khi chạm tới lỗi quan tâm.

Ví dụ xóa nhầm ô start khiến snapshot `INVALID`, không còn là chứng cứ gọn cho “chìa nằm sau cửa”. Một regression chỉ kiểm “không PASS” có thể bỏ sót sự khác biệt này. Nên khẳng định mã lỗi hoặc kết quả cốt lõi đúng loại.

Nếu dùng thư viện sinh kiểm thử theo thuộc tính, lưu đầy đủ tham số replay mà thư viện cung cấp và khóa phiên bản thư viện. Chẳng hạn fast-check có cơ chế seed và đường thu nhỏ trong báo cáo. Đó là replay của bộ sinh kiểm thử, không mặc nhiên là seed của bộ sinh màn. [Hướng dẫn đọc báo cáo của fast-check](https://fast-check.dev/docs/get-started/quick-start/read-test-reports) minh họa sự khác biệt giữa giá trị thất bại và thông tin để tái chạy quá trình tìm nó.

Tài liệu fast-check trực tuyến có thể chuyển đường dẫn hoặc cập nhật theo bản thư viện. Khi áp dụng, chọn hướng dẫn đúng phiên bản đã khóa; không trộn seed/path và cấu hình replay giữa các phiên bản.

Không có fast-check trong đoạn mã của bài. Tên thư viện chỉ là hướng áp dụng tiếp nếu cần sinh và thu nhỏ đầu vào có hệ thống.

### 8.4 Lưu tệp theo cách không đánh mất bằng chứng

Chương trình minh họa giữ JSON trong bộ nhớ để người học tập trung vào ngữ nghĩa. Trong công cụ thật, nên có bước lưu artifact với:

- tên hoặc ID không ghi đè lỗi cũ;
- nội dung UTF-8 và phiên bản định dạng;
- ghi hoàn chỉnh vào tệp tạm rồi chuyển sang tên đích theo cơ chế nền tảng hỗ trợ;
- đọc lại và xác minh kích thước, fingerprint, parse và trường bắt buộc;
- trạng thái “lưu thất bại” rõ nếu không giữ được bằng chứng;
- retention phù hợp, không đưa bí mật hoặc thông tin người chơi vào log seed.

Chuyển tên tệp đơn lẻ có thể hữu ích cho việc thay tệp, nhưng không tự là giao dịch nhiều tệp hoặc bảo đảm sống sót sau mọi tình huống mất điện. Nếu cần mức bền vững cụ thể, phải thiết kế và kiểm thử trên nền tảng thật.

Không cần lưu dữ liệu nhận dạng người chơi để tái hiện bộ sinh thuần. Với cấu hình hoặc nội dung do người chơi cung cấp, hạn chế thông tin, làm sạch trường log và quản lý quyền đọc. Hash của một cấu hình nhạy cảm không tự biến nó thành dữ liệu vô danh.

## 9. Nâng phiên bản mà không “duyệt xanh” bằng cách đổi kỳ vọng

### 9.1 Lập bảng thay đổi

Trước khi thay golden, ghi tối thiểu:

| Câu hỏi | Ví dụ câu trả lời có thể kiểm tra |
|---|---|
| Định thay cái gì? | Đảo phía nhánh trong generator `2.0.0` |
| Những gì phải giữ? | Qua cửa/checkpoint, mọi trạng thái còn có thể thắng |
| Những gì được đổi? | Hàng chứa các hốc, fingerprint gameplay |
| Có ảnh hưởng người chơi cũ không? | Cần chính sách đối với seed đã chia sẻ hoặc màn đang lưu |
| Ai xem xét? | Người chịu trách nhiệm luật màn và người kiểm tra tích hợp |
| Bằng chứng nào còn thiếu? | Collider/camera và chơi thử bản dựng đích |
| Giữ baseline nào? | Bản cũ cho kiểm tương thích cũ, bản mới cho hợp đồng mới |

Đừng chỉ thấy hàng trăm tệp golden đổi rồi nhấn “chấp nhận tất cả”. Khi diff lớn, phân nhóm nguyên nhân: thứ tự serialize, metadata, vị trí vật thể, kết nối phòng, luật hoặc chất lượng hình ảnh. Một lỗi canonical có thể khiến mọi hash đổi mà gameplay không đổi; một lỗi bỏ trường gate khỏi canonical có thể khiến hash không đổi dù gameplay hỏng.

### 9.2 Phân biệt ba loại migration

- **Chỉ thay cách biểu diễn:** cùng ngữ nghĩa, chẳng hạn schema mới dùng tọa độ dạng object. Cần phép chuyển đổi và kiểm tương đương đã định nghĩa.
- **Thay bố cục nhưng giữ luật:** bản `2.0.0` của ví dụ. Invariant có thể qua nhưng golden cũ đổi.
- **Thay luật:** chìa khóa nay bị tiêu hao hoặc checkpoint không còn bắt buộc. Phải đổi phiên bản rules và bộ trạng thái; không chỉ sửa giá trị kỳ vọng.

Nếu checker cũ và mới bất đồng, báo cả hai với phiên bản tương ứng. Không sửa nhãn rules trong artifact cũ để làm như nó đã được đánh giá bằng luật mới từ đầu.

### 9.3 Với màn đã lưu hoặc seed đã gửi cho người khác

Có vài chính sách hợp lý, nhưng cần chọn trước:

1. Lưu cả snapshot đủ để tải lại, không sinh lại bằng bản mới.
2. Giữ bộ sinh cũ cho nội dung cũ.
3. Migration snapshot sang schema mới, kiểm lại và có fallback rõ.
4. Công bố seed chỉ có nghĩa cùng phiên bản nội dung; từ chối mã chia sẻ thiếu phiên bản.

Không có lựa chọn nào được thực hiện tự động chỉ bởi một chuỗi SemVer. Nếu game lưu cả inventory và checkpoint, việc sinh lại bố cục mới mà giữ chìa khóa cũ có thể làm trạng thái không nhất quán. Cần kiểm snapshot ghép: vị trí, inventory, trạng thái cửa và phiên bản level.

Bài này không triển khai save migration. Nó cung cấp thông tin xuất xứ để bước ấy có đủ dữ liệu quyết định, thay vì đoán từ seed.

## 10. Đưa bộ kiểm thử vào vòng làm việc của nhóm

### 10.1 Tầng dữ liệu chạy trước

Một pipeline vừa sức cho dự án nhỏ:

1. Xác minh manifest và đầu vào.
2. Kiểm schema, miền seed và ngân sách.
3. Chạy ca tốt/ca xấu đã biết để xác nhận detector.
4. Chạy bộ seed cố định trên ứng viên.
5. So kết quả gameplay chính xác ở những ca có golden.
6. Kiểm các quan hệ biến đổi, như đổi decor không đổi đường.
7. Đóng gói báo cáo phiên bản và ca không qua.
8. Chạy tích hợp engine, sau đó quan sát chơi thực phù hợp.

Lượt thăm dò mở rộng có thể bổ sung sau, nhưng không thay thế bộ ổn định. Nếu chạy song song, mỗi ca cần RNG và trạng thái riêng. Tập seed cố định mà dùng một RNG toàn cục chung sẽ nhạy với lịch chạy.

Mã ví dụ đảo thứ tự manifest để kiểm sự độc lập theo thứ tự gọi. Nó chưa chạy tiến trình song song. Trong engine, cần thử riêng callback tải tài nguyên, thứ tự thread, cache và cơ chế tái sử dụng scene.

### 10.2 Thiết kế báo cáo để quyết định được

Một dòng “24/24” chưa cho biết đã chạy gì. Báo cáo nên có:

- ID tập ca, phiên bản manifest hoặc digest;
- generator/rules/schema/canonical và revision thực tế;
- số ca được yêu cầu, được chạy, bị từ chối, `PASS`, `FAIL`, `INVALID`, `UNKNOWN`, `ERROR`;
- ID của từng ca không qua;
- tham số và artifact đầy đủ ở nơi được phép đọc;
- tóm tắt mức bằng chứng: dữ liệu, engine hay quan sát người chơi;
- ngân sách và tình trạng lưu báo cáo.

Không tự bỏ seed “hay lỗi” khỏi mẫu số. Nếu tạm loại một nhóm vì bộ công cụ chưa hỗ trợ, phải hiển thị số ca không chạy và lý do; báo cáo khi ấy không tương đương bộ đầy đủ qua hết.

Một danh sách hạt giống rất dài nhưng tất cả trả cùng một topology không thay thế ca ranh giới tốt. Có thể ghi số fingerprint gameplay khác nhau để quan sát độ đa dạng, nhưng đó cũng chỉ là một chỉ báo: hai hash khác nhau có thể khác một hốc không ảnh hưởng quyết định của người chơi.

### 10.3 Kết nối với engine

Chỉ số ô `[x,y]` phải được chuyển nhất quán sang tọa độ thế giới và kích thước ô. Đặt scene bằng cùng dữ liệu đã audit, không sinh lại một bản khác trong adapter.

Các kiểm tra tích hợp nên gồm:

- cửa hiển thị và collider dùng cùng trạng thái;
- điểm start/checkpoint không nằm trong collider;
- route được xem là đi được theo lưới phù hợp kích thước nhân vật;
- nhánh không bị decor hoặc ánh sáng che lối cần thiết;
- tài nguyên tải chậm không tạo trạng thái “đã vào chơi” trước khi sẵn sàng;
- cùng snapshot chạy trên các nền tảng mục tiêu theo chính sách hỗ trợ;
- replay nhận đúng version, không mặc định dùng generator mới nhất khi thiếu.

Một ca đồ thị `PASS` nhưng nhân vật không đi qua collider là lỗi tầng tích hợp, không phải lý do giảm bớt bất biến đồ thị. Ngược lại, điều khiển trong engine giúp người chơi nhảy qua một cửa “bắt buộc” có thể cho thấy mô hình gameplay thiếu chuyển trạng thái nhảy. Khi ấy cần sửa mô hình hoặc thiết kế màn, rồi chạy lại bộ hồi quy tương ứng.

### 10.4 Hiệu năng: đo riêng, không lấy số checks làm benchmark

Bộ 24 ca và 139 checks chỉ là cấu trúc kiểm chứng logic. Muốn đánh giá thời gian sinh màn, phải định nghĩa:

- thiết bị và bản dựng;
- cold/warm cache;
- seed và cấu hình;
- có tính cả tải tài nguyên, bake navigation hay không;
- đo CPU nào, luồng nào;
- cách xử lý ca timeout và outlier;
- phân vị hoặc phân bố thời gian phù hợp, không chỉ một giá trị tốt nhất.

Một seed lặp lại chạy nhanh hơn có thể do cache. Một bản sửa ít ô hơn có thể chạy nhanh nhưng giảm chất lượng bố cục. Báo cáo đúng câu hỏi, không dùng một con số hiệu năng để chứng minh mọi mặt của bộ sinh đã tốt.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Seed cũ không ra màn đã chụp | Thiếu phiên bản bộ sinh/dữ liệu hoặc khác thứ tự RNG | Không biết đang sửa cùng lỗi hay lỗi khác | Giữ request đầy đủ, snapshot và gói mã cũ; so canonical trước khi thử bản sửa |
| Đổi số chậu cây làm đổi đường | RNG layout và decor dùng chung trạng thái | Bố cục hồi quy theo thay đổi hình ảnh | Tách quyền sở hữu RNG; thêm test đổi decor mà giữ gameplay |
| Kiểm thử luôn xanh sau cập nhật | Golden được sinh lại tự động | Cùng lỗi mới tạo cả actual lẫn expected | Giữ literal/baseline đã duyệt; xuất diff, không tự overwrite |
| Hash khác nhưng không rõ khác gì | Chỉ lưu digest | Không chẩn đoán được schema hay gameplay đổi | Giữ dữ liệu canonical và diff trường/ô cùng hash |
| Hash giống nhưng cửa sai | Phép chiếu bỏ trường ảnh hưởng gameplay | Bỏ sót thay đổi thật | Liệt kê trường có ngữ nghĩa; kiểm mutation vị trí/cờ cửa làm fingerprint đổi |
| Có đường thắng nhưng vẫn có softlock | Chỉ dừng ở lời giải đầu tiên | Một lựa chọn khác không hồi phục được | Duyệt đầy đủ trạng thái rồi reverse reachability, không chỉ BFS vị trí |
| Hết ngân sách bị ghi “không có lời giải” | Đồng nhất chưa tìm thấy với không tồn tại | Loại nhầm màn hoặc sửa sai | Trả `UNKNOWN` và giữ ngân sách/counter; không duyệt xanh |
| Corpus tăng nhưng chạy ít ca hơn | Cắt danh sách hoặc nuốt lỗi manifest | Mẫu số báo cáo sai | Từ chối trước khi chạy hoặc báo thiếu ca; kiểm ID duy nhất |
| Fixture viết tay có seed tưởng tượng | Muốn ép mọi lỗi vào cùng schema origin | Tạo xuất xứ giả | Origin authored không có seed; giữ liên kết tới nguồn gốc nếu dẫn xuất |
| Một bản vá qua seed 0 nhưng seed 4 hỏng | Chỉ xử lý ca cụ thể, không sửa điều kiện | Lỗi quay lại ở họ đầu vào khác | Chọn thêm ca cùng nhánh điều kiện theo phân tích nguyên nhân |
| Chạy lần đầu qua, lần hai hỏng | RNG/cache/global state bị giữ giữa ca | Phụ thuộc thứ tự hoặc lịch chạy | Hàm thuần từng ca; chạy lặp và đảo manifest; kiểm cache riêng |
| Replay báo đã sửa nhưng dữ liệu cũ bị thay | Artifact được cập nhật tại chỗ | Mất ca xấu để kiểm detector | Tách snapshot gốc và kết quả ứng viên; kiểm bản gốc không đổi |
| Nâng engine làm mọi seed khác | Dựa vào RNG nội bộ không có cam kết xuyên phiên bản | Mã chia sẻ và save có thể mất tương thích | Khóa phiên bản, giữ snapshot hoặc công bố chính sách migration |
| Checker qua nhưng người chơi mắc ở cửa | Mô hình lưới bỏ kích thước collider/trạng thái runtime | Nhận nhầm kiểm logic là playtest | Chạy snapshot đã audit trong engine; bổ sung hợp đồng adapter và bài thử thực |

## Bài thực hành

Mỗi bài độc lập. Không giữ mutation của bài trước khi chạy bài sau. Dùng đúng mã ở mục 7 trừ khi đề yêu cầu thay đổi.

### Bài 1 — Mẫu số của tập ca

Bộ ban đầu có ba hồ sơ và tám seed: `0,1,2,3,4,17,42,4294967295`. Mỗi hồ sơ chạy một lần cho mỗi seed. Bản có lỗi hỏng khi seed chia hết cho bốn.

1. Tính số ca và số ca hỏng của bộ ban đầu.
2. Thêm seed 8 vào **mỗi** hồ sơ, không xóa seed cũ và đặt ID mới duy nhất. Tính số ca/số ca hỏng mới.
3. Nếu giữ `caseBudget = 23` cho bộ ban đầu, bộ chạy có được chạy 23 ca rồi báo `PASS` không? Nêu kết quả đúng.
4. Các con số trên có chứng minh tỷ lệ màn hỏng trong toàn bộ miền seed là 25% không? Giải thích phạm vi bằng chứng.

### Bài 2 — Cùng gameplay hay chỉ cùng object?

Bắt đầu từ `generate(0, base, "1.0.1")`, luôn lấy bản gốc mới cho từng hàng.

Xác định với mỗi biến đổi: schema hợp lệ không, canonical gameplay có đổi không, và có đủ để nhận thay đổi là “không ảnh hưởng gameplay thật trong engine” không.

- A: tạo lại object với thứ tự các property đảo ngược.
- B: sinh lại cùng seed/cấu hình nhưng đổi `decorCount` từ 0 thành 32.
- C: sửa `key` từ `[2,2]` thành `[3,2]`.
- D: sửa `gate` thành `[4,2]`, giữ checkpoint là `[4,2]`.
- E: giữ snapshot trong artifact xấu, thay trường key thành `[2,2]` nhưng không thay chuỗi canonical/hash đã lưu.

Với C, chạy `analyze` để biết thay đổi có bị bất biến từ chối hay chỉ khác golden. Với E, xét phép xác minh artifact chứ không chỉ schema của riêng level.

### Bài 3 — Xuất xứ của fixture rút gọn

Bạn có một artifact generated chứa seed 0, generator `1.0.0-bug` và cấu hình 9 × 5. Sau đó bạn viết tay một hành lang thể hiện cùng lỗi chìa sau cửa để giải thích cho đồng đội. Bạn không chạy một thuật toán thu nhỏ nào và không có bằng chứng bộ sinh trực tiếp tạo bản viết tay từ một seed khác.

Hãy đề xuất hai bản ghi giữ lại được câu chuyện đúng:

1. Bản nào chứa yêu cầu gốc và seed?
2. Bản nào có `kind: "authored"` và có nên tự gán một seed không?
3. Nêu hai phép thử khác nhau cần giữ khi sửa generator.
4. Nếu chỉ còn snapshot nhưng mất bộ sinh cũ, nên báo kết quả nào thay vì `REPRODUCED` cho nguồn lỗi?

### Bài 4 — Chưa biết không phải đã sai

Dùng cấu hình `base` và seed 0 của generator `1.0.1`.

1. Chạy checker với `maxStates = 1`; ghi trạng thái và số trạng thái đã giữ.
2. Chạy lại với 500; ghi trạng thái, số trạng thái, số thắng và số mắc kẹt.
3. Có được lấy “đã thấy một lối ra” làm lý do bỏ qua phần duyệt còn lại nếu mục tiêu là không có softlock không?
4. Đề xuất hành động của bước kiểm nhận khi một trong 24 ca trả `UNKNOWN` mà 23 ca kia qua.

### Bài 5 — Kiểm bản ghi trước khi thử bản sửa

Lấy JSON `raw` của artifact generated trong chương trình, tạo bản sao riêng cho từng tình huống:

- A: chỉ đổi `origin.request.environment.runtime` sang `"not-this-runtime"`.
- B: chỉ đổi `origin.request.codeId` sang `"changed"`.
- C: chỉ đổi `origin.request.generatorVersion` sang `"9.9.9"` không có trong registry.
- D: không đổi metadata, gọi `checkFix(raw, "1.0.1")`.

Dự đoán ba lỗi từ chối ở A/B/C. Với D, dự đoán `status` và `changed`, giải thích vì sao hash khác snapshot lỗi không có nghĩa bản sửa thất bại. Bản ghi `artifact` ban đầu có được sửa theo kết quả D không?

### Bài 6 — Nâng phiên bản có chủ đích

Dùng seed 17 và cấu hình `{width:9,height:7,branchPercent:100,decorCount:0}`.

1. So chuỗi canonical của `1.0.1` và `2.0.0`, rồi kiểm bất biến của từng bản. Chúng có cùng hình dạng không?
2. Tạo một bảng bốn cột: “được phép đổi”, “bắt buộc giữ”, “bằng chứng dữ liệu”, “bằng chứng còn thiếu”. Điền cho trường hợp đảo phía nhánh.
3. Viết ba điều kiện để chấp nhận golden cho phiên bản mới mà không xóa bằng chứng tương thích cũ.
4. Nêu một kiểm thử engine cần chạy trước khi cho rằng thay đổi không làm khó quan sát lối đi.

### Đáp án và hướng tự đối chiếu

<details>
<summary>Mở sau khi đã tự tính hoặc chạy kiểm tra</summary>

**Bài 1**

1. `3 × 8 = 24` ca. Chỉ seed 0 và 4 chia hết cho bốn trong danh sách; `2 × 3 = 6` ca hỏng.
2. Mỗi hồ sơ có chín seed: `27` ca, `9` ca hỏng.
3. Bộ chạy từ chối bằng `CASE_BUDGET` trong preflight; không sinh 23 ca rồi bỏ ca thứ 24. Không có một kết quả `PASS 23/24` hợp lệ ở API này.
4. Không. Đây là các seed được chọn có chủ đích và ba cấu hình cụ thể. Tỷ lệ trong corpus không tự là ước lượng đại diện cho mọi seed/cấu hình. Trong bản lỗi minh họa ta biết điều kiện mã nguồn là chia hết cho bốn, nhưng đó là phân tích thuật toán, không phải suy luận thống kê từ 24 ca.

**Bài 2**

| Hàng | Schema | Canonical gameplay | Kết luận đúng |
|---|---|---|---|
| A | Hợp lệ | Giống | Thứ tự property nguồn không ảnh hưởng mảng projection |
| B | Hợp lệ | Giống | Chỉ xác nhận decor bị loại theo hợp đồng mô hình; chưa chứng minh collider/visibility thật |
| C | Hợp lệ | Khác | `analyze` vẫn `PASS`, nhưng golden hành lang không khớp |
| D | Không hợp lệ | Hàm canonical từ chối | Gate trùng checkpoint, bị `POINT_OVERLAP`; không tạo hash như thể hợp lệ |
| E | Level mới tự nó có thể hợp lệ | Không khớp dữ liệu đã lưu | `verifyArtifact` từ chối `ARTIFACT_INTEGRITY` trước khi gọi đó là tái hiện |

Không có hàng nào thay thế kiểm tra engine. Trong mô hình, việc loại decor khỏi gameplay là một giả định được công bố, không phải phát hiện về mọi loại cây cỏ trong trò chơi thật.

**Bài 3**

- Giữ artifact generated nguyên vẹn với seed/cấu hình/phiên bản gốc, snapshot, fingerprint và audit.
- Giữ fixture viết tay với ID/phiên bản riêng, `kind: "authored"`, có thể kèm tham chiếu tới artifact gốc và giải thích cách xây lại. Không tự gán seed.
- Detector phải vẫn từ chối snapshot lỗi; generator mới chạy cùng yêu cầu gốc phải qua luật. Hai phép này không có cùng expected result.
- Khi không còn bộ sinh cũ, xác nhận được snapshot bằng checker thì báo dạng `SNAPSHOT_CONFIRMED` hoặc ghi rõ chỉ xác nhận dữ liệu, chưa tái hiện được quá trình sinh. Trong mã, status đó dành cho authored origin; không đổi origin của artifact generated chỉ để vượt nhánh replay.

**Bài 4**

1. `UNKNOWN`, `reached: 1`.
2. `PASS`, 11 trạng thái đạt tới, 1 trạng thái thắng, 0 mắc kẹt.
3. Không. Một đường thắng chứng minh tồn tại lời giải nhưng không chứng minh mọi trạng thái có thể đạt tới đều còn lời giải.
4. Chặn nhận kết quả toàn bộ là `PASS`; lưu ca thiếu kết luận, kiểm nguyên nhân và ngân sách. Có thể chạy lại có chủ đích với tài nguyên đủ hoặc sửa mô hình, nhưng không mặc định gán thất bại gameplay hay xóa ca khỏi mẫu số.

**Bài 5**

- A bị `REPLAY_ENVIRONMENT` vì ví dụ dùng chính sách runtime khớp chính xác.
- B bị `REPLAY_IMPLEMENTATION`.
- C bị `GENERATOR_UNAVAILABLE`; không tự chuyển sang bản mới nhất.
- D: `status: "PASS"` và `changed: true`. Bản sửa chuyển chìa từ sau cửa về trước cửa, nên dữ liệu gameplay phải đổi; luật qua mới là tiêu chí sửa lỗi.
- Không sửa artifact ban đầu. Tạo báo cáo ứng viên riêng, giữ hash và snapshot xấu cho detector. Trong ví dụ có assertion xác nhận JSON của artifact không bị thay sau `checkFix`.

**Bài 6**

Cả hai bản qua bất biến; chuỗi canonical khác nhau. Bản cũ có hốc ở phía trên cột 4, còn bản mới chuyển chúng xuống dưới, và đổi phía các hốc tương ứng khác. Không cần dựa vào ảnh để thấy rows khác.

Một bảng hợp lệ:

| Được phép đổi | Bắt buộc giữ | Bằng chứng dữ liệu | Còn thiếu |
|---|---|---|---|
| Phía và hash của các nhánh | Schema, cửa/checkpoint bắt buộc, mọi trạng thái còn hoàn thành được | Diff rows, bất biến qua, metadata phiên bản mới | Collider, camera, ánh sáng và quan sát người chơi |
| Mẫu bố cục thuộc hợp đồng `2.0.0` | Khả năng đọc lại artifact `1.0.1` theo chính sách lưu trữ | Giữ registry/baseline cũ và test replay | Kiểm save/mã chia sẻ nếu dự án hỗ trợ |
| Golden mới sau duyệt | Không ghi đè bằng chứng lỗi cũ | Golden riêng được xem diff và xác nhận | Quy trình nhóm chấp thuận thay đổi |

Ba điều kiện tối thiểu: lý do đổi được công bố; mọi bất biến hiện hành và ca lỗi liên quan qua; golden mới được xem xét cùng phiên bản riêng trong khi bằng chứng/baseline cũ vẫn được giữ theo chính sách. Tính hợp lệ dữ liệu không tự cho phép bỏ bước kiểm tích hợp.

Ví dụ kiểm engine: cùng camera và nhân vật, đi tới điểm rẽ có hốc sau thay đổi, kiểm bảng chỉ dẫn và lối chính không bị hình học/trang trí che; đo hoặc quan sát ở bản dựng đích theo kế hoạch. Chưa thực hiện thì ghi là còn thiếu, không giả sử màu sắc không đổi nên việc đọc màn cũng không đổi.

</details>

## Câu hỏi tự kiểm tra

1. Bạn có thể tìm lại đúng bản bộ sinh, dữ liệu mẫu và môi trường từ một artifact không, hay chỉ có nhãn phiên bản?
2. Tập cố định của bạn là các cặp seed/cấu hình nào? Có ca nào bị cắt, bỏ qua hoặc trùng ID?
3. Những trường nào thực sự đi vào fingerprint gameplay? Có trường bị loại nhưng tác động collider hoặc khả năng đọc không?
4. Bạn có một golden độc lập với lần chạy hiện tại, hay expected cũng được sinh bằng mã mới?
5. Snapshot xấu gốc có còn nguyên để kiểm detector sau khi generator đã sửa?
6. Bạn trả gì khi hết ngân sách trước khi duyệt đầy đủ?
7. Một authored fixture hoặc bản thu nhỏ có đang bị gán seed không có bằng chứng?
8. Báo cáo `PASS` của bạn nói về đồ thị, tích hợp engine, hay quan sát người chơi? Có viết rõ tầng nào chưa chạy không?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. Artifact phải dẫn tới đúng triển khai generator, dữ liệu mẫu, quy tắc, cấu hình đã chốt và môi trường có thể lấy lại. Nhãn phiên bản chỉ là tham chiếu; nếu mất gói mã thì chỉ xác minh được snapshot, chưa chứng minh tái hiện nguồn sinh.
2. Manifest phải liệt kê rõ từng cặp seed–cấu hình, ID duy nhất và số ca yêu cầu/đã chạy. Preflight từ chối corpus rỗng, ID trùng hoặc vượt budget để không báo thành công trên một phần bị cắt ngầm.
3. Phải công bố projection gameplay gồm những trường nào và đối chiếu từng trường bị loại với ngữ nghĩa thật. Decor chỉ được bỏ khi không đổi collider, tầm nhìn hoặc tương tác; nếu giả định sai thì fingerprint thiếu dữ liệu quan trọng dù hash tính đúng.
4. Golden cần là dữ liệu kỳ vọng độc lập đã được duyệt, không phải `generate(...)` chạy bằng chính mã ứng viên để tự tạo expected. Hai lời gọi mới cùng sai vẫn có thể giống nhau, nên tính xác định không chứng minh tương thích với baseline cũ.
5. Giữ snapshot xấu gốc cùng audit và hash để checker vẫn phải phát hiện đúng loại lỗi. Kiểm generator sửa bằng yêu cầu cũ tạo một báo cáo khác; thay artifact xấu bằng màn tốt sẽ làm mất phép thử detector.
6. Trả `UNKNOWN` cùng lý do/ngân sách/số trạng thái đã giữ; không diễn giải là không có lời giải hay qua toàn bộ. Với mục tiêu mọi trạng thái còn thắng được, một witness tìm sớm cũng chưa đủ để bỏ phần duyệt còn lại.
7. Fixture viết tay không có seed trừ khi có bằng chứng trực tiếp về yêu cầu sinh tương ứng. Bản rút gọn nên giữ xuất xứ dẫn xuất và liên kết artifact gốc, tránh biến thao tác sửa tay thành một lịch sử sinh chưa xảy ra.
8. Báo cáo phải tách kiểm schema/đồ thị, tích hợp engine và quan sát người chơi. Ví dụ hiện tại chỉ có bằng chứng chương trình Node trong bộ nhớ; collider, ảnh, thiết bị, lưu bền và trải nghiệm thực vẫn chưa được kiểm.

</details>

Một bộ hồi quy đáng tin không chỉ làm lỗi khó quay lại. Nó còn giúp người sửa biết **mình đang so cái gì, bằng đúng phiên bản nào, với loại bằng chứng nào**. Khi ba phần ấy rõ ràng, thêm seed mới hoặc nâng engine sẽ là thay đổi có thể xem xét, thay vì một loạt hash đỏ không ai hiểu.

## Checklist nghiệm thu

- [ ] Manifest ghi chính xác seed, cấu hình đã chốt, ID duy nhất và số ca được yêu cầu; không cắt ngầm khi vượt budget.
- [ ] Tìm lại được đúng generator, dữ liệu và môi trường từ provenance; báo thiếu triển khai thay vì dùng bản mới nhất.
- [ ] Schema/rules/canonical có phiên bản riêng và projection gameplay bao gồm mọi dữ kiện ảnh hưởng luật được kiểm.
- [ ] Bộ seed cố định chạy trên ứng viên với ngân sách đủ; giữ rõ `PASS`, `FAIL`, `INVALID`, `UNKNOWN` và `ERROR`.
- [ ] Kiểm không có softlock duyệt toàn bộ trạng thái theo hợp đồng, không dừng khi mới tìm thấy một đường thắng.
- [ ] Golden là literal/baseline đã duyệt độc lập và không bị tự sinh lại bằng mã ứng viên trong cùng lần chạy.
- [ ] Snapshot lỗi generated giữ nguyên request, dữ liệu, fingerprint và audit gốc; detector vẫn phát hiện đúng loại lỗi.
- [ ] Fixture authored không bị gán seed giả; bản dẫn xuất giữ liên kết xuất xứ cùng lý do rút gọn.
- [ ] Replay xác nhận đúng phiên bản, runtime và gameplay đã ghi trước khi gắn nhãn `REPRODUCED`; chỉ kiểm snapshot thì báo đúng loại bằng chứng.
- [ ] Bản sửa chạy lại yêu cầu gốc và ca cùng nguyên nhân, không thay seed để né lỗi và không ghi đè artifact xấu.
- [ ] Thay đổi decor, thứ tự manifest và property được kiểm đúng hợp đồng; diff gameplay/golden có lý do và quy trình duyệt riêng.
- [ ] Báo rõ engine/collider/render/lưu bền và chơi thử nào chưa chạy; không suy số checks thành hiệu năng hay tính đại diện toàn bộ seed.

## Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra khi biên soạn. Cấu hình nhà kính, lỗi có chủ đích, corpus, mã nguồn và số checks trong bài là ví dụ tự xây dựng, không phải benchmark hoặc cam kết của các công cụ được dẫn.

1. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): phân biệt seed/state và giới hạn của việc dựa vào thuật toán RNG nội bộ giữa phiên bản engine.
2. [Node.js — Crypto, `createHash`](https://nodejs.org/docs/latest-v24.x/api/crypto.html#cryptocreatehashalgorithm-options): tạo hash, cập nhật bằng UTF-8 và lấy digest; khóa phiên bản tài liệu theo runtime dự án khi cần đối chiếu chi tiết API.
3. [Node.js — Assert](https://nodejs.org/api/assert.html): phép so strict và assertion lỗi dùng trong bộ kiểm chứng; assertion chỉ kiểm điều được viết ra, không tự sinh oracle gameplay.
4. [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): nguồn để đối chiếu khi cần một chuẩn canonical JSON rộng hơn phép chiếu mảng hẹp của bài.
5. [fast-check — Read test reports](https://fast-check.dev/docs/get-started/quick-start/read-test-reports): báo cáo seed, đường thu nhỏ và dữ liệu thất bại của kiểm thử theo thuộc tính; khóa cả phiên bản thư viện và property khi replay.
6. [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse): lấy và xác minh định danh revision; còn phải bảo quản đúng code/data/build ngoài định danh đó.
7. [Semantic Versioning 2.0.0](https://semver.org/): cách diễn đạt phiên bản dựa trên hợp đồng API công bố; không suy ra ánh xạ seed xuyên phiên bản nếu dự án chưa hứa điều đó.
