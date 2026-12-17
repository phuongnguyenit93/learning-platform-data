# Điều kiện chuyên cần để được đánh giá cuối kỳ

> **Trọng tâm bài học:** Xác định quyền tham gia đánh giá cuối kỳ từ nghĩa vụ chuyên cần của đúng lần đăng ký, thay vì chỉ nhìn tỷ lệ có mặt của sinh viên. **Nguyên tắc cốt lõi:** Chỉ chốt khi đã đối chiếu đúng chương trình theo khóa, cơ sở, phiên bản chính sách và bằng chứng; thiếu dữ liệu phải được xử lý riêng, không tự biến thành vắng hoặc đủ điều kiện.

## Mục tiêu học tập

Chuyên cần không chỉ là số lần người học có mặt. Trong quản lý đào tạo, đây là tập hợp bằng chứng về việc thực hiện nghĩa vụ tham gia học tập của **một lần đăng ký học**, được đối chiếu với **quy định học vụ áp dụng** để xác định người học có đủ điều kiện tham gia một hoạt động đánh giá cuối kỳ hay chưa.

Bài này tập trung vào nghiệp vụ từ dữ liệu buổi học đến quyết định đủ điều kiện, không trình bày lại các kỹ thuật BA cơ bản. Sau bài học, người học cần có khả năng:

- Xác định đúng người học, lớp học phần, lần đăng ký và chính sách cần kiểm tra.
- Tính chuyên cần với mẫu số, đơn vị đo và cách xử lý ngoại lệ rõ ràng.
- Phân biệt “chưa đủ dữ liệu để kết luận” với “không đủ điều kiện”.
- Xử lý buổi hủy, học bù, đi muộn, vắng có phép, học lại và khiếu nại điểm danh.
- Kiểm soát việc chốt, sửa và sử dụng danh sách đủ điều kiện ở khâu tổ chức thi.

> **Giới hạn áp dụng:** Mọi tên cơ sở, mã chương trình, ngưỡng và thời hạn trong tình huống dưới đây đều là giả định để học phân tích nghiệp vụ. Không có một tỷ lệ chuyên cần dùng chung cho mọi trường, mọi học phần hoặc mọi khóa tuyển sinh. Quyết định thực tế phải dựa trên quy định đã ban hành của cơ sở đào tạo và đúng phiên bản có hiệu lực.

## 2. “Được đánh giá cuối kỳ” nghĩa là gì?

Một học phần có thể có nhiều thành phần đánh giá: bài tập, thực hành, đồ án, kiểm tra giữa kỳ, thi viết hoặc vấn đáp cuối kỳ. Điều kiện chuyên cần có thể kiểm soát một thành phần, một nhóm thành phần hoặc toàn bộ hoạt động đánh giá cuối kỳ, tùy chính sách.

Ví dụ, quy định có thể yêu cầu:

- Tỷ lệ tham gia tối thiểu để được dự thi lý thuyết.
- Hoàn thành đủ các buổi thực hành bắt buộc trước khi bảo vệ sản phẩm.
- Tham dự buổi hướng dẫn an toàn trước một đánh giá thực hành.
- Học bù một hoạt động thay vì chỉ đạt tỷ lệ hiện diện tổng thể.

Vì vậy, câu hỏi nghiệp vụ phải là:

> “Lần đăng ký này có đủ điều kiện chuyên cần để tham gia thành phần đánh giá nào, theo chính sách nào và tại thời điểm nào?”

Không nên chỉ lưu một cờ `được_thi = true/false` ở hồ sơ sinh viên.

### 2.1. Chuyên cần là một cửa kiểm tra, không nhất thiết là toàn bộ điều kiện

Một người có thể đạt chuyên cần nhưng chưa được xác nhận dự thi vì còn điều kiện khác. Các cửa kiểm tra cần được tách riêng:

| Cửa kiểm tra | Ví dụ dữ liệu quyết định | Không nên suy ra |
|---|---|---|
| Chuyên cần | Nghĩa vụ học, thời lượng vắng, hoạt động bắt buộc | Đã hoàn thành mọi nghĩa vụ học vụ |
| Kết quả quá trình | Đã nộp sản phẩm, đạt mức điểm quá trình theo quy định | Có mặt đủ nên chắc chắn đạt điểm |
| Tình trạng đăng ký | Lần đăng ký còn hiệu lực, chưa rút/hủy | Có bản ghi điểm danh nên đăng ký hợp lệ |
| Điều kiện hành chính khác | Chỉ kiểm tra nghĩa vụ học phí nếu chính sách có quy định và được phép áp dụng | Nợ học phí tự động đồng nghĩa thiếu chuyên cần |
| Tổ chức đánh giá | Đã có ca thi, hình thức đánh giá, phân công | Có tên trong lớp nên tự động có chỗ trong phòng thi |

Kết quả của bài này là **kết luận về điều kiện chuyên cần**. Một quy trình khác có thể tổng hợp nó với các cửa kiểm tra còn lại để lập danh sách dự đánh giá cuối kỳ. Việc hiển thị lý do cần đủ cụ thể: “Chưa xác nhận nghĩa vụ tài chính” khác hoàn toàn “Vượt số phút vắng được phép”.

## 3. Định danh đúng đối tượng trước khi tính

### 3.1. Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong nghiệp vụ chuyên cần |
|---|---|
| Học phần | Đơn vị kiến thức trong danh mục; có mã, số tín chỉ và yêu cầu học tập |
| Phiên bản học phần | Nội dung, cấu trúc lý thuyết/thực hành hoặc cách đánh giá tại một phiên bản cụ thể |
| Chương trình áp dụng cho khóa | Xác định học phần cần học, học phần thay thế, công nhận tín chỉ và các quy tắc áp dụng cho người học của khóa đó |
| Kỳ học | Khoảng tổ chức đào tạo, gắn thời hạn đăng ký, giảng dạy và đánh giá |
| Lớp học phần | Một lần mở dạy học phần trong kỳ, có lịch, giảng viên, danh sách và sức chứa |
| Lần đăng ký | Quan hệ người học tham gia lớp học phần; phân biệt học lần đầu, học lại, đăng ký mới sau khi rút |
| Buổi học | Hoạt động theo lịch của lớp, có trạng thái tổ chức và dữ liệu thực tế |
| Nghĩa vụ tham gia | Phần buổi học hoặc thời lượng mà lần đăng ký cụ thể phải thực hiện |
| Lần đánh giá/lần thi | Một lần tổ chức đánh giá, có thể là lần đầu, thi bù hoặc thi lại theo quy định |
| Quyết định đủ điều kiện | Kết luận có phiên bản, liên kết lần đăng ký, thành phần đánh giá, chính sách và bộ dữ liệu đã dùng |

Một học phần được mở thành nhiều lớp học phần không có nghĩa mỗi lớp dùng dữ liệu điểm danh chung. Một sinh viên học lại cùng học phần cũng không có nghĩa được kế thừa chuyên cần từ lần trước.

### 3.2. Khóa đối chiếu của một quyết định

Tối thiểu cần truy ngược được:

```text
Cơ sở đào tạo
+ Người học
+ Chương trình và khóa áp dụng
+ Học phần, phiên bản học phần
+ Lớp học phần, kỳ học
+ Lần đăng ký
+ Thành phần đánh giá dự kiến
+ Phiên bản chính sách chuyên cần
+ Phiên bản dữ liệu điểm danh và lịch học
= Một kết luận chuyên cần có thể giải thích
```

Nếu một người học đồng thời hai chương trình, không lấy khóa hoặc chương trình mặc định của hồ sơ cá nhân để thay cho chương trình mà lần đăng ký đang phục vụ.

### 3.3. Quan hệ với đăng ký học phần

Kiểm tra điều kiện tiên quyết, xử lý trùng lịch và tranh suất cuối thuộc nghiệp vụ đăng ký. Chuyên cần sử dụng kết quả đăng ký đã được xác nhận, nhưng vẫn cần phản ánh các tình huống phát sinh:

- Người trong danh sách chờ chưa tự động có nghĩa vụ điểm danh như người đã đăng ký thành công.
- Khi được nhận từ danh sách chờ giữa kỳ, phải có quyết định về nghĩa vụ những buổi đã diễn ra.
- Một suất cuối chỉ được xác nhận cho một lần đăng ký hợp lệ; không dùng bản ghi điểm danh để “hợp thức hóa” một đăng ký chưa được nhận.
- Trùng lịch học bù không tự động được đổi thành vắng có phép. Cần xử lý xung đột và quyết định phương án thực hiện nghĩa vụ.
- Nếu được công nhận tín chỉ cho học phần, phải xác định có còn nghĩa vụ tham gia lớp này hay không. Không vừa miễn học toàn bộ vừa tiếp tục tính vắng toàn bộ.

## 4. Hợp đồng chính sách: cần chốt điều gì?

Một quy định như “vắng quá 20% thì không được thi” chưa đủ để vận hành. BA nghiệp vụ đào tạo cần làm rõ những câu hỏi dưới đây với đơn vị có thẩm quyền.

| Nhóm quy tắc | Nội dung cần xác nhận |
|---|---|
| Phạm vi | Cơ sở/cơ sở thành viên, hệ đào tạo, chương trình, khóa, loại học phần |
| Hiệu lực | Mã phiên bản, ngày áp dụng, đối tượng chuyển tiếp, văn bản phê duyệt |
| Đơn vị đo | Buổi, tiết, phút học hay hoạt động; một tiết được quy đổi thế nào |
| Mẫu số | Thời lượng kế hoạch, thời lượng thực tổ chức hay nghĩa vụ cá nhân đã phê duyệt |
| Ngưỡng | Vắng tối đa hay tham gia tối thiểu; bằng ngưỡng có được chấp nhận không |
| Phân nhóm | Tính chung hay kiểm tra riêng lý thuyết, thực hành, thực tập |
| Vắng có phép | Chỉ ghi nhận lý do, được giảm số vắng, được miễn nghĩa vụ hay phải học bù |
| Đi muộn/về sớm | Tính theo phút, theo khoảng hay quy đổi thành số lần vắng |
| Nghĩa vụ đặc biệt | Buổi bắt buộc, sản phẩm thay thế, buổi an toàn hoặc hoạt động không được miễn |
| Dữ liệu thiếu | Khi nào yêu cầu bổ sung, ai được kết luận và có được chốt tạm không |
| Mốc thời gian | Hạn ghi nhận, hạn đề nghị sửa, thời điểm chốt, hạn thông báo trước đánh giá |
| Thẩm quyền | Ai ghi điểm danh, sửa dữ liệu, duyệt miễn trừ, chốt và mở lại quyết định |
| Hệ quả | Chưa đủ điều kiện thì học bù, hoãn, không được dự thành phần nào hoặc đăng ký học lại |
| Khiếu nại | Kênh tiếp nhận, bằng chứng, người xử lý, thời hạn và cách cập nhật danh sách |
| Bảo lưu | Có cho dùng kết quả chuyên cần cũ khi thi bù/thi lại không, trong thời hạn nào |

Không được tự đặt một ngưỡng dự phòng khi thiếu chính sách. Cách xử lý an toàn về nghiệp vụ là chuyển kết quả sang **chờ xác định chính sách**, nêu rõ phần còn thiếu và người chịu trách nhiệm xử lý.

### 4.1. Chọn phiên bản chính sách

Chính sách có thể gắn với khóa tuyển sinh thay vì năm hiện tại. Ví dụ, sinh viên khóa K25 học một lớp mở trong kỳ của năm sau vẫn có thể thuộc quy định chuyển tiếp dành cho K25.

Cần phân biệt:

- **Ngày áp dụng:** phiên bản quy định dùng cho đối tượng hoặc kỳ nào.
- **Thời điểm ghi nhận:** lúc hệ thống nhận được dữ liệu hay quyết định.
- **Thời điểm chốt:** mốc dữ liệu dùng để lập danh sách.
- **Ngày sửa sai:** không nhất thiết thay đổi ngày áp dụng của dữ liệu đã sửa.

Một lớp có người học thuộc nhiều khóa có thể cần nhiều kết luận theo chính sách khác nhau. Nếu cơ sở quy định dùng một chính sách chung theo lớp thay vì theo khóa, phải lưu rõ căn cứ đó. Không mặc định quy tắc ưu tiên khi các văn bản mâu thuẫn; cần đơn vị học vụ xác nhận trước khi chốt.

## 5. Mô hình dữ liệu nghiệp vụ tối thiểu

Không cần đưa toàn bộ lịch sử đào tạo vào một bảng điểm danh. Có thể tổ chức các nhóm dữ liệu sau:

| Nhóm | Trường nghiệp vụ quan trọng |
|---|---|
| Lần đăng ký | Mã đăng ký, người học, lớp, trạng thái, thời điểm hiệu lực, học lần đầu/học lại |
| Buổi học | Mã buổi, loại hoạt động, thời gian, thời lượng học, trạng thái thực hiện |
| Nghĩa vụ cá nhân | Lần đăng ký, buổi hoặc hoạt động, thời lượng phải tham gia, căn cứ miễn/đổi/học bù |
| Điểm danh | Trạng thái có mặt, khoảng hiện diện/vắng, người ghi, nguồn bằng chứng, mức xác nhận |
| Điều chỉnh | Giá trị cũ/mới, lý do, bằng chứng tham chiếu, người đề nghị/duyệt, thời điểm hiệu lực |
| Chính sách | Mã phiên bản, phạm vi, đơn vị đo, ngưỡng, cách tính và ngoại lệ |
| Kết luận | Đủ/không đủ/chờ xử lý/không áp dụng, số liệu, lý do, mốc chốt, phiên bản |
| Sử dụng kết luận | Danh sách dự đánh giá, lần đánh giá liên quan, phiên bản đã tiếp nhận |

Dữ liệu thiết bị chỉ là nguồn ghi nhận. Quẹt thẻ, mã QR hoặc đăng nhập lớp trực tuyến chưa chắc là bằng chứng đủ về tham gia trọn buổi. Cần chính sách xác nhận dữ liệu, xử lý điểm danh hộ và phương án thay thế khi thiết bị lỗi.

**Không có bản ghi không đồng nghĩa với vắng.** Khi giảng viên chưa xác nhận dữ liệu của một buổi, đó là dữ liệu chưa hoàn tất. Khi đã xác nhận người học vắng, mới là một kết quả nghiệp vụ có căn cứ.

## 6. Cách tính: mẫu số phải rõ trước khi bàn tỷ lệ

### 6.1. Chọn cùng một đơn vị

Nếu buổi học dài ngắn khác nhau, tỷ lệ theo số buổi có thể khác đáng kể với tỷ lệ theo phút. Chọn cách nào là quyết định chính sách, không phải lựa chọn thuận tiện của phần mềm.

Với chính sách tính theo thời lượng:

- `D`: tổng thời lượng nghĩa vụ tham gia đã được phê duyệt và đủ điều kiện dùng để chốt.
- `A`: tổng thời lượng vắng được tính vào ngưỡng theo chính sách.
- `P`: tỷ lệ vắng tối đa cho phép.
- `M`: tập nghĩa vụ bắt buộc độc lập với tỷ lệ.

```text
Tỷ lệ vắng = A / D, khi D > 0

Đạt ngưỡng tỷ lệ:
    A / D ≤ P           nếu chính sách cho phép bằng ngưỡng
hoặc
    A / D < P           nếu chính sách yêu cầu thấp hơn ngưỡng

Đủ điều kiện chuyên cần:
    dữ liệu và chính sách đã hoàn tất
    VÀ đạt mọi ngưỡng áp dụng
    VÀ hoàn thành các nghĩa vụ bắt buộc M
    VÀ không có vấn đề đang chặn việc kết luận
```

Không chỉ dùng một công thức tổng nếu chính sách có nhiều cửa kiểm tra. Chẳng hạn, đạt tỷ lệ tổng không bù được việc thiếu một buổi thực hành bắt buộc.

Nếu `D = 0`, không chia cho 0 và không tự cho đạt 100%. Cần phân biệt không có nghĩa vụ được phê duyệt, học phần không kiểm soát chuyên cần, hay kế hoạch/dữ liệu chưa được thiết lập.

### 6.2. So sánh chính xác, làm tròn chỉ để hiển thị

Giả sử giới hạn là vắng không quá 20%:

```text
A × 100 ≤ D × 20
```

Đây là một cách so sánh ở đơn vị nguyên, tránh dùng tỷ lệ đã làm tròn để quyết định. Với `D = 2.250 phút`:

- `A = 450 phút`: đúng 20%, đạt nếu cho phép bằng ngưỡng.
- `A = 451 phút`: khoảng 20,0444%, không đạt.
- Màn hình hiển thị một chữ số thập phân có thể cùng hiện “20,0%”; hai kết quả vẫn phải khác nhau.

Nếu chính sách làm tròn thời lượng, chẳng hạn quy đổi đi muộn thành nửa tiết, cần quy định rõ làm tròn ở từng lần ghi nhận hay ở tổng cuối cùng. Hai cách có thể cho kết quả khác nhau.

### 6.3. Chuẩn hóa từng loại buổi và ngoại lệ

| Tình huống | Cách phân tích cần có |
|---|---|
| Buổi bị hủy | Không ghi người học vắng một buổi chưa tổ chức; xác định học bù hoặc điều chỉnh kế hoạch |
| Buổi học bù | Liên kết buổi gốc, tránh tính hai lần cùng nghĩa vụ |
| Đổi lịch/đổi phòng | Dùng phiên bản lịch được thông báo và phê duyệt; đánh giá ảnh hưởng nếu thông báo sai |
| Đi muộn và về sớm | Tính đúng các khoảng vắng; không cộng trùng phần giao nhau |
| Nghỉ giữa giờ | Không đưa vào phút học nếu định nghĩa đơn vị đo đã loại giờ nghỉ |
| Vắng có phép | Áp dụng đúng cách tính của chính sách; không mặc định được xóa số vắng |
| Nghĩa vụ được miễn | Lưu quyết định và phạm vi; nếu loại khỏi mẫu số thì không tiếp tục cộng vắng phần đó |
| Tham gia lớp khác để bù | Cần phê duyệt, hoạt động tương đương và ánh xạ về nghĩa vụ gốc |
| Học trực tuyến | Phải có tiêu chuẩn hiện diện hoặc hoàn thành; không mặc định bật camera là tham gia |
| Đăng ký muộn/chuyển lớp | Có quyết định nghĩa vụ cá nhân; không mặc định hồi tố tất cả thành vắng |
| Buổi thực hành bắt buộc | Có thể phải hoàn thành dù tỷ lệ tổng vẫn đạt |
| Lỗi thiết bị điểm danh | Bổ sung nguồn xác minh; chưa đủ bằng chứng thì để chờ xác nhận |

Một buổi bị hủy chưa học bù còn tạo ra vấn đề hoàn thành kế hoạch giảng dạy. Không được giảm mẫu số một cách âm thầm chỉ để kịp chốt danh sách. Đơn vị có thẩm quyền phải quyết định học bù hoặc phê duyệt điều chỉnh nghĩa vụ; sau đó mới có mẫu số có thể kiểm chứng.

### 6.4. Tránh đếm trùng thời lượng

Giả sử buổi học từ 08:00 đến 10:40, có 10 phút nghỉ đã được loại khỏi thời lượng học. Người học đến muộn, rồi rời lớp một khoảng, sau đó về sớm. Cần tính trên các khoảng học thực tế, không lấy toàn bộ thời gian đồng hồ làm nghĩa vụ.

Nếu hai nguồn cùng ghi vắng từ 08:00–08:15 và 08:10–08:20, phần vắng hợp nhất là 20 phút, không phải 25 phút. Tương tự, hai lần quét thành công trong cùng buổi không tạo thành hai lần tham gia.

Phải duy trì `0 ≤ A ≤ D` cho phạm vi đang tính. Nếu vi phạm, cần tìm bản ghi trùng, ánh xạ học bù sai hoặc điều chỉnh mẫu số chưa đồng bộ; không tự cắt số vắng xuống bằng mẫu số để che lỗi.

## 7. Quy trình từ buổi học đến danh sách cuối kỳ

```mermaid
flowchart TD
    A[Xác định lần đăng ký và chính sách] --> B[Đối chiếu lịch và nghĩa vụ tham gia]
    B --> C[Ghi nhận, xác nhận điểm danh]
    C --> D[Xử lý buổi hủy, học bù và điều chỉnh]
    D --> E{Dữ liệu đủ để kết luận?}
    E -- Chưa --> F[Chờ xử lý, giao người phụ trách]
    F --> C
    E -- Rồi --> G[Kiểm tra tỷ lệ và nghĩa vụ bắt buộc]
    G --> H[Thông báo kết quả dự kiến và căn cứ]
    H --> I[Giải quyết đề nghị sửa trong thời hạn]
    I --> J[Chốt kết luận có phiên bản]
    J --> K[Chuyển kết luận cho tổ chức đánh giá]
    J --> L{Có sửa sai được phê duyệt sau chốt?}
    L -- Có --> M[Mở phiên bản mới và đánh giá ảnh hưởng]
    M --> K
```

### 7.1. Ghi nhận và cảnh báo sớm

Sau mỗi buổi, giảng viên hoặc người được phân công xác nhận điểm danh. Hệ thống có thể cảnh báo người học đang gần ngưỡng, nhưng cần thể hiện đây là số liệu hiện tại hoặc dự báo theo kế hoạch, chưa phải quyết định cuối cùng.

Ví dụ, không nên thông báo “Bạn đã bị cấm thi” chỉ vì tỷ lệ tạm thời của hai buổi đầu vượt ngưỡng. Cảnh báo hữu ích hơn là: “Đã ghi nhận 150 phút vắng; giới hạn dự kiến 450 phút nếu nghĩa vụ cả lớp được chốt ở 2.250 phút.”

Dự báo cũng không phải lời bảo đảm rằng người học được quyền nghỉ tiếp. Các nghĩa vụ bắt buộc và điều chỉnh lịch có thể thay đổi điều kiện còn lại.

### 7.2. Đối soát trước khi chốt

Người phụ trách cần đối chiếu:

1. Danh sách đăng ký có hiệu lực, rút học, chuyển lớp và nhận từ danh sách chờ.
2. Buổi kế hoạch, buổi thực tổ chức và buổi học bù đã liên kết.
3. Những buổi chưa xác nhận dữ liệu.
4. Đề nghị miễn, sửa và học bù đang xử lý.
5. Chính sách của từng nhóm người học.
6. Các nghĩa vụ bắt buộc ngoài tỷ lệ.
7. Số liệu sát ngưỡng hoặc bất thường cần kiểm tra.

Có thể công bố kết quả dự kiến để người học yêu cầu sửa sai trước thời điểm chốt, theo thời hạn của cơ sở đào tạo.

### 7.3. Chốt không đồng nghĩa xóa quyền sửa sai

Khi chốt, lưu một ảnh chụp dữ liệu quyết định: phiên bản lịch, điểm danh, chính sách, phép tính, người phê duyệt và thời điểm. Bản này giúp tái hiện vì sao quyết định được đưa ra.

Nếu sau đó phát hiện sai:

- Không ghi đè làm mất kết luận cũ.
- Lưu yêu cầu sửa và bằng chứng.
- Phê duyệt theo đúng thẩm quyền.
- Tạo kết luận phiên bản mới, đánh dấu kết luận cũ đã được thay thế.
- Xác định danh sách thi, ca thi hoặc giấy báo nào đã dùng bản cũ.
- Thông báo thay đổi tới những bộ phận và người học bị ảnh hưởng.

Nếu kỳ đánh giá đã diễn ra, sửa chuyên cần không tự tạo ra một bài thi đã làm hoặc một điểm thi. Cần quy trình tiếp theo về bố trí đánh giá hoặc xử lý quyền lợi theo chính sách.

## 8. Trạng thái kết luận và lý do

Một mô hình trạng thái nghiệp vụ dễ giải thích:

| Trạng thái | Ý nghĩa |
|---|---|
| CHƯA_ĐẾN_MỐC_CHỐT | Đang theo dõi, có thể có cảnh báo nhưng chưa kết luận cuối kỳ |
| CHỜ_XỬ_LÝ | Thiếu chính sách, dữ liệu hoặc quyết định cần thiết |
| ĐỦ_ĐIỀU_KIỆN | Hoàn tất kiểm tra và đạt tất cả điều kiện chuyên cần áp dụng |
| KHÔNG_ĐỦ_ĐIỀU_KIỆN | Có đủ căn cứ xác định ít nhất một điều kiện chuyên cần không đạt |
| KHÔNG_ÁP_DỤNG | Không thuộc phạm vi kiểm tra này theo căn cứ hợp lệ |
| ĐÃ_THAY_THẾ | Bản kết luận cũ, có phiên bản mới đang có hiệu lực |

Nên phân biệt trạng thái kết luận với vòng đời duyệt: dự kiến, đã công bố, đã chốt. Một kết quả dự kiến “không đủ điều kiện” chưa phải danh sách cuối cùng đã duyệt.

Mỗi kết luận cần mã lý do và lời giải thích nghiệp vụ, ví dụ:

- `ABSENCE_LIMIT_EXCEEDED`: 451/2.250 phút, vượt giới hạn 450 phút.
- `MANDATORY_ACTIVITY_INCOMPLETE`: chưa hoàn thành thực hành bắt buộc TH-03.
- `ATTENDANCE_UNCONFIRMED`: buổi B12 chưa được giảng viên xác nhận.
- `POLICY_UNRESOLVED`: chưa xác định quy định chuyển tiếp cho khóa.
- `NO_ATTENDANCE_OBLIGATION`: không có nghĩa vụ do quyết định công nhận tín chỉ được viện dẫn.

Nếu có nhiều lý do, lưu đầy đủ để người học không sửa một điều rồi mới phát hiện còn một điều khác. Không dùng cùng một trạng thái “không đạt” cho cả vượt ngưỡng và thiếu dữ liệu.

## 9. Sản phẩm mẫu: chốt lớp HP-DL101-01

### 9.1. Dữ kiện giả định

Cơ sở đào tạo **A** mở học phần **DL101 phiên bản 2** trong kỳ **HK1-2026**:

| Nội dung | Dữ kiện |
|---|---|
| Chương trình áp dụng | CT-CNTT-K26 phiên bản 1, dành cho khóa K26 |
| Lớp học phần | HP-DL101-01 |
| Chính sách chuyên cần | ATT-A-2026.1, áp dụng cho lần đăng ký thuộc phạm vi K26 của tình huống |
| Thành phần được kiểm soát | Đánh giá cuối kỳ DL101 |
| Nghĩa vụ chuẩn | 15 buổi × 150 phút học = 2.250 phút |
| Đơn vị | Phút học; mỗi tiết của tình huống tương ứng 50 phút, thời gian nghỉ không tính |
| Ngưỡng | Vắng không quá 20% nghĩa vụ đã chốt; bằng ngưỡng được chấp nhận |
| Vắng có phép | Vẫn tính vào số phút vắng; chỉ quyết định học bù được duyệt mới xử lý phần nghĩa vụ tương ứng |
| Hoạt động bắt buộc | TH-03 phải hoàn thành; tỷ lệ tổng không thay thế yêu cầu này |
| Dữ liệu thiếu | Không được tự quy thành có mặt hoặc vắng; kết luận chờ xử lý |
| Kế hoạch chưa hoàn tất | Phải xử lý học bù hoặc phê duyệt điều chỉnh trước khi chốt mẫu số |

Buổi B08 bị hủy và được thay bằng B16, cùng 150 phút học. B08 không phát sinh vắng; B16 thực hiện đúng nghĩa vụ thay thế B08. Sau khi các buổi còn lại hoàn tất, mẫu số vẫn là 2.250 phút, không phải 2.400 phút.

Năm người học dưới đây đều có lần đăng ký còn hiệu lực, không có miễn trừ và đã được xác định đúng chính sách. Các điều kiện ngoài chuyên cần không nằm trong bài tính.

### 9.2. Kết quả đối chiếu

| Người học | Phút vắng được tính | TH-03 | Chất lượng dữ liệu | Kết luận chuyên cần |
|---|---:|---|---|---|
| An | 300 | Hoàn thành | Đã xác nhận đủ | Đủ điều kiện |
| Bình | 450 | Hoàn thành | Đã xác nhận đủ | Đủ điều kiện, đúng ngưỡng |
| Chi | 451 | Hoàn thành | Đã xác nhận đủ | Không đủ điều kiện |
| Dũng | 300, gồm 150 phút vắng có phép | Hoàn thành | Đã xác nhận đủ | Đủ điều kiện |
| Hà | 150 | Chưa hoàn thành | Đã xác nhận đủ | Không đủ điều kiện do thiếu nghĩa vụ bắt buộc |

Giải thích:

- An: `300 / 2.250 = 13,333…%`, đạt.
- Bình: `450 / 2.250 = 20%`, đạt vì quy tắc cho phép bằng ngưỡng.
- Chi: `451 > 450`, không đạt, dù màn hình có thể hiển thị tỷ lệ làm tròn gần giống Bình.
- Dũng: toàn bộ 300 phút vẫn được tính; giấy phép không tự giảm còn 150 phút. Kết quả đạt vì tổng số vắng chưa vượt ngưỡng.
- Hà: tỷ lệ chỉ khoảng 6,667% nhưng thiếu TH-03. Cần thực hiện phương án hoàn thành được duyệt, không sửa điểm danh thành có mặt.

### 9.3. Khi học bù chưa được xác nhận

Giả sử tại thời điểm dự kiến chốt, B16 đã tổ chức nhưng chưa có dữ liệu điểm danh được xác nhận. Không thể lấy 2.100 phút của các buổi còn lại rồi kết luận cả lớp như đã hoàn thành mọi nghĩa vụ.

Trong chính sách giả định này:

1. Kế hoạch cuối cùng vẫn là 2.250 phút.
2. Nghĩa vụ 150 phút thay thế B08 chưa đủ bằng chứng để đưa vào quyết định.
3. Các kết luận phụ thuộc phần dữ liệu này phải ở trạng thái chờ xử lý.
4. Giảng viên xác nhận B16, xử lý yêu cầu liên quan, rồi tính lại trước khi chốt.

Không được hiểu việc chờ xác nhận là cho phép mọi người tự động dự đánh giá. Quyền tham gia khi chưa kịp chốt, nếu có, cần một quyết định riêng đúng thẩm quyền và đúng chính sách.

### 9.4. Sửa dữ liệu sát ngưỡng

Chi cung cấp bằng chứng rằng một phút bị ghi vắng thực tế là thời gian nghỉ, đã được quy định loại khỏi thời lượng học. Người có thẩm quyền xác minh và chấp nhận:

- Số vắng từ 451 giảm còn 450 phút.
- Mẫu số vẫn là 2.250 phút vì từ đầu đã loại thời gian nghỉ.
- Kết luận mới là đủ điều kiện.
- Kết luận cũ được giữ để truy vết, đánh dấu đã thay thế.
- Nếu danh sách dự đánh giá đã chuyển sang bộ phận khảo thí, phải gửi phiên bản thay đổi và kiểm tra việc tiếp nhận.

Đây là sửa dữ liệu điểm danh, không phải phúc khảo điểm thi.

### 9.5. Bộ quy tắc và hồ sơ bàn giao hoàn chỉnh

Bảng quyết định dưới đây cụ thể hóa ATT-A-2026.1 của tình huống, không phải quy định chung của ngành. Duyệt từ trên xuống; với chính sách giả định này, chỉ chốt đạt/không đạt sau khi hoàn tất căn cứ tính.

| Ưu tiên | Điều kiện đầu vào | Kết luận và hành động |
|---|---|---|
| 1 | Có quyết định miễn toàn bộ nghĩa vụ, đăng ký đã xử lý đúng thủ tục | Không áp dụng; dẫn quyết định miễn, không hiển thị tham gia 100% |
| 2 | Chưa xác định chính sách, còn nghĩa vụ chưa xử lý hoặc dữ liệu chưa xác nhận | Chờ xử lý; ghi rõ phần thiếu, người phụ trách; chưa chuyển thành danh sách đã chốt |
| 3 | Dữ liệu hoàn tất nhưng D bằng 0 mà không có căn cứ miễn | Chờ xử lý bất thường nghĩa vụ; không chia cho 0 |
| 4 | D > 0, dữ liệu hoàn tất, A > D × 20% hoặc thiếu TH-03 | Không đủ điều kiện; liệt kê mọi lý do không đạt |
| 5 | D > 0, dữ liệu hoàn tất, A ≤ D × 20% và đã hoàn thành TH-03 | Đủ điều kiện chuyên cần; không suy ra đã đạt các cửa kiểm tra khác |

Sản phẩm bàn giao gồm bảng kết quả năm người học ở mục 9.2, bảng quyết định trên và hồ sơ phiên bản. Minh họa đầy đủ hồ sơ của Chi sau nhánh sửa sai ở mục 9.4, với các mã bổ sung đều là giả định:

| Thuộc tính | Bản chốt ban đầu | Bản hiện hành sau sửa sai |
|---|---|---|
| Mã kết luận/phiên bản | KQ-CHI / 1 | KQ-CHI / 2, thay thế phiên bản 1 |
| Lần đăng ký/người học | DK-CHI-01 / Chi | Giữ nguyên DK-CHI-01 / Chi |
| Cơ sở/chương trình/khóa | A / CT-CNTT-K26 v1 / K26 | Giữ nguyên |
| Học phần/lớp/kỳ | DL101 v2 / HP-DL101-01 / HK1-2026 | Giữ nguyên |
| Thành phần/chính sách | Đánh giá cuối kỳ DL101 / ATT-A-2026.1 | Giữ nguyên |
| Căn cứ lịch và điểm danh | Lịch L1 đã ánh xạ B08 sang B16; điểm danh CC1 đã xác nhận đủ | Lịch L1; điểm danh CC2 sau yêu cầu sửa SC-CHI-01 được học vụ duyệt |
| Nghĩa vụ/số vắng/TH-03 | 2.250 phút / 451 phút / hoàn thành | 2.250 phút / 450 phút / hoàn thành |
| Phép đối chiếu | 451 × 100 > 2.250 × 20 | 450 × 100 = 2.250 × 20 |
| Kết luận và lý do | Không đủ; ABSENCE_LIMIT_EXCEEDED | Đủ; SATISFIES_ATTENDANCE_RULES; điều chỉnh loại 1 phút nghỉ bị ghi nhầm |
| Vòng đời và trách nhiệm | Đã chốt bởi đơn vị học vụ; lưu mốc chốt ban đầu | Đã chốt bản mới bởi đơn vị học vụ; lưu mốc duyệt SC-CHI-01, không ghi đè mốc cũ |
| Đồng bộ khảo thí | Danh sách DS1 dùng KQ-CHI/1 | DS2 dùng KQ-CHI/2; chỉ đánh dấu đã đồng bộ khi khảo thí xác nhận tiếp nhận DS2 |

Các mốc chốt/duyệt thực tế phải được ghi bằng thời gian phát sinh trong hồ sơ vận hành. Bảng học tập dùng tham chiếu sự kiện để không tạo ra thời hạn có vẻ như quy định thật.

**Ba lựa chọn thiết kế và lý do:**

1. Gắn kết luận với DK-CHI-01 và thành phần đánh giá để không áp nhầm cho lần học lại hoặc lần thi khác; cơ sở, chương trình theo khóa và chính sách vẫn truy được khi lớp có nhiều nhóm người học.
2. Giữ mẫu số 2.250 và so sánh phút chính xác để B08/B16 không nhân đôi nghĩa vụ, đồng thời phân biệt 450 với 451 dù tỷ lệ hiển thị giống nhau.
3. Giữ hai phiên bản và tách “đã chốt” khỏi “khảo thí đã nhận” để sửa sai có hiệu lực nghiệp vụ mà không làm mất căn cứ của danh sách đã gửi.

**Tiêu chí chấp nhận đầu-cuối:** Với DK-CHI-01 có đủ dữ liệu và SC-CHI-01 đã được duyệt, khi học vụ chốt bản thay thế thì KQ-CHI/2 phải nêu 450/2.250 phút, TH-03 hoàn thành và kết luận đủ chuyên cần; KQ-CHI/1 vẫn tra cứu được nhưng không còn hiện hành. Nếu khảo thí chưa xác nhận DS2, hồ sơ phải hiện “chờ tiếp nhận thay đổi”, không báo quy trình đã hoàn tất. Khi khảo thí xác nhận đúng phiên bản và Chi nhận được thông báo cá nhân, nhánh sửa sai mới kết thúc; các điều kiện khác để dự đánh giá vẫn do quy trình tổng hợp kiểm tra.

## 10. Các trường hợp biên thường làm sai quyết định

### 10.1. Chuyển lớp và nhận từ danh sách chờ

Một sinh viên được chuyển sang HP-DL101-01 sau buổi thứ ba. Cần xác định:

- Những buổi đã học ở lớp cũ có tương đương nghĩa vụ lớp mới không?
- Có bằng chứng và quyết định công nhận hoạt động đã tham gia không?
- Phần chưa học cần học bù hay được miễn theo chính sách?
- Tại thời điểm nào đăng ký mới có hiệu lực?
- Mẫu số và số vắng được phân bổ thế nào để không cộng hai lần?

Không lấy ngày xuất hiện trong danh sách mới làm căn cứ duy nhất. Cũng không tự cho phép điểm danh ở lớp cũ lẫn lớp mới làm tăng tổng chuyên cần.

### 10.2. Học lại

Khi đăng ký học lại, tạo quan hệ với lần học trước để tra cứu nhưng mặc định nghiệp vụ phải được xác minh theo chính sách của lần đăng ký mới.

Nếu cơ sở cho bảo lưu một phần quá trình:

- Xác định rõ bảo lưu điểm, chuyên cần hay chỉ một hoạt động.
- Kiểm tra học phần và chương trình có tương đương không.
- Xác định thời hạn hiệu lực và phiên bản chính sách cho phép.
- Lưu quyết định công nhận; không sao chép dữ liệu cũ như thể người học vừa tham gia buổi mới.

Bảo lưu điểm quá trình không tự kéo theo bảo lưu chuyên cần, và ngược lại.

### 10.3. Thi bù, thi lại và lần đánh giá mới

Thi bù do vắng có lý do và thi lại do kết quả không đạt là hai tình huống khác nhau. Một lần thi mới không tự tạo ra một lần đăng ký học mới.

Cần hỏi chính sách:

- Kết luận chuyên cần của lần đăng ký trước còn dùng được không?
- Nó áp dụng cho thành phần và lần đánh giá nào?
- Có thời hạn hay điều kiện bổ sung không?
- Nếu học phần đổi cấu trúc, có cần học bổ sung trước lần đánh giá mới không?

Nếu được dùng lại, liên kết quyết định chuyên cần còn hiệu lực với lần đánh giá mới. Không tính lại từ danh sách lớp hiện tại của người học khác, cũng không tự ghi thêm các buổi mà người học không có nghĩa vụ tham gia.

### 10.4. Công nhận tín chỉ

Công nhận tín chỉ theo chương trình của khóa có thể làm thay đổi nhu cầu đăng ký hoặc nghĩa vụ học tập. Cần xử lý cùng hiệu lực của quyết định:

- Công nhận toàn bộ học phần: có thể không áp dụng kiểm tra chuyên cần cho lớp đã được miễn/rút theo thủ tục.
- Công nhận một phần: cần chỉ rõ hoạt động còn phải học, mẫu số và phần bắt buộc.
- Quyết định đến sau khi đã chốt: đánh giá ảnh hưởng lên đăng ký và kết luận, không chỉ xóa những lần vắng.

Không suy ra rằng hai học phần có tên giống nhau thì chuyên cần được chuyển đổi trực tiếp.

### 10.5. Khiếu nại điểm danh và phúc khảo

Người học có thể yêu cầu sửa bằng chứng tham gia trước hoặc sau chốt. Quy trình cần nhận diện đây là **khiếu nại dữ liệu chuyên cần**. Phúc khảo thường xử lý kết quả đánh giá; không nên dùng kết quả phúc khảo để âm thầm sửa điểm danh.

Một yêu cầu có thể liên quan cả hai luồng, nhưng cần tách:

1. Dữ liệu nào đang bị phản đối?
2. Thẩm quyền nào xác minh?
3. Quyết định chuyên cần hay điểm đánh giá nào bị ảnh hưởng?
4. Nếu thay đổi quyền tham gia đánh giá, đơn vị tổ chức cần thực hiện việc gì tiếp theo?

## 11. Trách nhiệm, quyền truy cập và thông báo

| Vai trò | Trách nhiệm điển hình cần được cơ sở xác nhận |
|---|---|
| Giảng viên/người điểm danh | Ghi nhận và xác nhận bằng chứng của các buổi được phân công |
| Điều phối lớp | Đối chiếu lịch, buổi học bù và danh sách có hiệu lực |
| Đơn vị học vụ | Xác định chính sách, duyệt ngoại lệ theo thẩm quyền, chốt kết luận |
| Bộ phận khảo thí | Tiếp nhận đúng phiên bản kết luận để tổ chức đánh giá |
| Người học | Xem dữ liệu của mình, gửi đề nghị sửa và theo dõi kết quả |
| Người xử lý khiếu nại | Xác minh căn cứ và quyết định thay đổi theo phân quyền |

Điểm danh là dữ liệu cá nhân. Người học cần xem được bằng chứng và phép tính của mình, không cần xem lý do nghỉ bệnh hoặc hồ sơ của cả lớp. Bộ phận khảo thí thường chỉ cần trạng thái, mã lý do cần thiết và phiên bản quyết định; không mặc định cần toàn bộ giấy tờ chứng minh vắng.

Thông báo cá nhân nên có:

- Học phần, lớp, kỳ và lần đăng ký liên quan.
- Trạng thái là dự kiến hay đã chốt.
- Chính sách áp dụng và mốc dữ liệu.
- Số vắng, mẫu số, ngưỡng và nghĩa vụ chưa hoàn thành.
- Việc người học có thể thực hiện, kênh và thời hạn phản hồi.
- Chỉ dẫn nếu kết luận đã được thay thế bằng phiên bản mới.

Không công khai danh sách kèm lý do nhạy cảm chỉ để nhắc cả lớp bổ sung dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu cờ được thi ở hồ sơ sinh viên | Bỏ mất lần đăng ký và phạm vi đánh giá; kết luận học cũ có thể cấp quyền nhầm cho lần học lại | Sai: Chi luôn được thi. Đúng: KQ-CHI/2 chỉ kết luận chuyên cần cho DK-CHI-01 và thành phần cuối kỳ DL101 đã chỉ định |
| Lấy tỷ lệ hiển thị 20,0% làm căn cứ đạt | Làm tròn che khác biệt 450 và 451 phút; cấp quyền sai sát ngưỡng | So sánh A × 100 với D × 20 trên số liệu chưa làm tròn; dùng tỷ lệ làm tròn chỉ để hiển thị |
| Cộng cả B08 bị hủy và B16 học bù vào mẫu số | Nhầm buổi lịch với nghĩa vụ; mẫu số thành 2.400 phút và có thể làm người vượt ngưỡng thành đạt | Ánh xạ B16 thay B08, không ghi vắng B08; đối soát để D vẫn bằng 2.250 phút |
| Không có dữ liệu thì ghi vắng, hoặc cho qua kiểm tra | Nhầm chưa xác nhận với kết quả tham gia; gây mất quyền hoặc cấp quyền thiếu căn cứ | Đánh dấu ATTENDANCE_UNCONFIRMED, giao giảng viên xác minh; chỉ tính khi đã có bằng chứng xác nhận |
| Tự trừ mọi phút có phép khỏi số vắng | Đồng nhất chấp thuận lý do với miễn nghĩa vụ; làm sai ngưỡng theo ATT-A-2026.1 | Giữ số vắng theo chính sách; chỉ thay nghĩa vụ hoặc ghi nhận học bù khi có quyết định đúng thẩm quyền và phạm vi |
| Sửa kết luận tại chỗ rồi coi danh sách khảo thí đã cập nhật | Mất lịch sử và bỏ sót bên đang dùng bản cũ; người đủ điều kiện vẫn có thể bị từ chối dự đánh giá | Tạo bản thay thế, nêu chênh lệch, chuyển danh sách mới và theo dõi xác nhận tiếp nhận đúng phiên bản |
| Sao chép chuyên cần cũ hoặc dùng chính sách mới nhất cho mọi người | Bỏ qua hiệu lực theo khóa, chương trình, cơ sở và lần đăng ký; bảo lưu hoặc loại người học sai | Đối chiếu phạm vi chính sách và quyết định bảo lưu cho từng lần đăng ký; chưa rõ chuyển tiếp thì chờ xử lý, không tự chọn |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập. Mọi mã và quy tắc bổ sung đều là giả định; không cộng dồn số liệu giữa các bài.

1. **Đối chiếu ngưỡng:** Ba lần đăng ký P1, P2, P3 tại A, thuộc CT-CNTT-K26 v1, lớp HP-DL101-01, HK1-2026, áp dụng ATT-A-2026.1. Mỗi người có D = 2.250 phút, TH-03 hoàn thành, dữ liệu đã xác nhận đủ; A lần lượt là 300, 450, 451 phút. Lập bảng cho từng lần đăng ký gồm giới hạn phút, phép so sánh chính xác, kết luận và lý do. Nêu rõ kết luận này chưa bảo đảm điều gì ngoài chuyên cần.
2. **Đối soát học bù và nguồn trùng:** Tuấn thuộc cùng phạm vi chính sách như bài 1. Kế hoạch gồm 15 nghĩa vụ, mỗi nghĩa vụ 150 phút; B08 hủy và B16 thay thế đúng một nghĩa vụ. Toàn bộ buổi đã hoàn tất và xác nhận, TH-03 đạt. Tổng vắng hợp nhất từ nguồn chính là 440 phút; nguồn phụ gửi thêm 10 phút trùng hoàn toàn với một khoảng đã nằm trong 440 phút. Xuất bảng xử lý B08, B16, nguồn phụ, rồi xác định D, A và kết luận. Giải thích vì sao không được dùng D = 2.400 hoặc A = 450.
3. **Hai chính sách trong một lớp:** Lớp tại A có Mai thuộc CT-CNTT-K25 v1 và Ngọc thuộc CT-CNTT-K26 v1. Phạm vi đã được học vụ xác nhận: ATT-A-K25 yêu cầu vắng **dưới 20%**, ATT-A-2026.1 cho K26 cho phép **không quá 20%**. Cả hai có D = 2.250, A = 450 phút, TH-03 hoàn thành và đủ dữ liệu. Lập hai dòng quyết định có chính sách và dấu so sánh. Sau đó nêu cách xử lý riêng cho Mai nếu phát hiện văn bản chuyển tiếp mâu thuẫn và chưa có xác nhận chính sách nào được ưu tiên.
4. **Sửa sau chốt và yêu cầu giao nhau:** Huy có DK-HUY-01 theo ATT-A-2026.1, D = 2.250, A = 480 phút, TH-03 hoàn thành, dữ liệu đủ. Kết luận bản 1 không đủ đã được gửi qua DS-HUY/1 và khảo thí đã nhận. R1 được duyệt, loại 40 phút ghi nhầm ngoài thời lượng học; R2 mới tiếp nhận đề nghị loại thêm 10 phút nhưng toàn bộ 10 phút nằm trong phần R1 đã sửa. Thiết kế đầu ra gồm số vắng đúng, kết luận bản 2, cách xử lý R2, dấu vết phiên bản và trạng thái bàn giao khi DS-HUY/2 chưa được khảo thí xác nhận. Nêu thông tin tối thiểu gửi khảo thí, không kèm hồ sơ lý do nghỉ cá nhân.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Giới hạn là 450 phút. P1: 300 × 100 < 2.250 × 20, đủ; P2: 450 × 100 = 2.250 × 20, đủ vì cho phép bằng; P3: 451 × 100 > 2.250 × 20, không đủ do ABSENCE_LIMIT_EXCEEDED. Gắn từng dòng với lần đăng ký và chính sách; chưa thể khẳng định quyền dự thi tổng thể vì còn các cửa kiểm tra khác.
2. B08: hủy, không tính vắng và không tạo thêm nghĩa vụ đã thực hiện; B16: thực hiện 150 phút thay B08; nguồn phụ: liên kết bằng chứng trùng, không cộng thêm thời lượng. D vẫn 15 × 150 = 2.250, A = 440; 440 < 450 và TH-03 đạt nên đủ chuyên cần. D = 2.400 đếm hai lần cùng nghĩa vụ, A = 450 đếm hai lần cùng khoảng vắng.
3. Mai: ATT-A-K25, 450 × 100 < 2.250 × 20 là sai nên không đủ. Ngọc: ATT-A-2026.1, dấu ≤ đúng nên đủ. Khi căn cứ chuyển tiếp của Mai chưa được xác định, kết quả tính theo K25 chỉ là đối chiếu có điều kiện; chưa chốt theo một chính sách tùy chọn. Ghi POLICY_UNRESOLVED, giao học vụ xác nhận phạm vi và hiệu lực, giữ lịch sử nếu đã công bố bản trước, rồi tính và chốt lại theo căn cứ được duyệt.
4. A mới = 480 − 40 = 440 phút; đủ chuyên cần vì không vượt 450 và TH-03 hoàn thành. R2 phải được đối chiếu R1, ghi nhận phần đã xử lý chứ không trừ thêm thành 430; lưu kết quả xử lý R2 và căn cứ, không tự coi đề nghị mới là một phê duyệt mới. Bản 2 liên kết bản 1 đã thay thế, R1, dữ liệu trước/sau và người duyệt. DS-HUY/2 ở trạng thái chờ tiếp nhận; bản 1 vẫn là bản khảo thí đã nhận cho tới khi xác nhận thay đổi. Gửi mã người học cần thiết cho định danh, DK-HUY-01, lớp/kỳ/thành phần đánh giá, kết luận hiện hành, phiên bản thay thế và hướng dẫn cập nhật; không gửi bằng chứng cá nhân không cần cho tổ chức đánh giá.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng chính sách ATT-A-2026.1 ở mục 9. Mỗi ca dưới đây **độc lập**, không cộng dồn thay đổi giữa các ca.

1. Lan có 449 phút vắng, đã hoàn thành TH-03, còn một buổi 150 phút đã tổ chức nhưng chưa xác nhận điểm danh. Có được chốt đủ điều kiện không?
2. Minh có 460 phút vắng, trong đó 20 phút có phép. Không có quyết định học bù hoặc miễn nghĩa vụ. TH-03 đã hoàn thành, dữ liệu đầy đủ. Kết luận là gì?
3. Nam có 300 phút vắng ở lớp cũ. Sau chuyển lớp, hệ thống nhập lại cùng dữ liệu thành một bản ghi mới, khiến tổng thành 600 phút. Có nên chốt không đủ điều kiện ngay không?
4. Oanh đạt chuyên cần và được chốt đủ điều kiện. Sau đó có một lần thi lại. Có thể tạo một bộ điểm danh mới với toàn bộ buổi là “có mặt” để cho qua kiểm tra không?
5. Phúc có 0 phút vắng. Toàn bộ nghĩa vụ đã được miễn theo quyết định công nhận tín chỉ và đăng ký lớp đã được xử lý theo thủ tục. Có nên hiển thị “tham gia 100%” không?
6. Quỳnh có 450 phút vắng, TH-03 đã hoàn thành. Một nguồn dữ liệu mới ghi thêm 10 phút vắng trùng hoàn toàn với khoảng vắng đã có. Kết luận có đổi không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Chờ xử lý.** Chưa đủ dữ liệu để chốt mẫu số và số vắng cuối cùng; 449 phút không phải kết luận cuối cùng khi nghĩa vụ còn thiếu xác nhận.
2. **Không đủ điều kiện.** 460 phút vượt 450 phút; “có phép” không loại 20 phút theo chính sách giả định.
3. **Xử lý trùng và ánh xạ chuyển lớp trước.** Không dùng dữ liệu đã biết có lỗi để đưa ra quyết định. Cần xác minh nghĩa vụ tương đương, dữ liệu gốc và căn cứ chuyển lớp.
4. **Không.** Kiểm tra việc dùng lại kết luận theo chính sách thi lại, liên kết quyết định hợp lệ nếu được phép. Không tạo bằng chứng tham gia giả.
5. **Không áp dụng theo căn cứ miễn.** Không có nghĩa vụ khác với tham gia đủ mọi nghĩa vụ. Giữ tham chiếu quyết định công nhận tín chỉ và thủ tục đăng ký.
6. **Không đổi số vắng sau hợp nhất đúng.** Khoảng vắng trùng không được cộng thêm; vẫn 450 phút, đủ điều kiện nếu không có thay đổi khác.

</details>

## 13. Tiêu chí kiểm chứng nghiệp vụ

Các tình huống kiểm chứng sau giúp phát hiện sai lệch trước khi sử dụng danh sách:

| Điều kiện | Kết quả mong đợi |
|---|---|
| 450/2.250 phút, cho phép bằng 20%, đủ TH-03 | Đủ điều kiện |
| 451/2.250 phút, dù hiển thị làm tròn 20,0% | Không đủ điều kiện |
| Chưa xác nhận một buổi có nghĩa vụ | Chờ xử lý, không tự mặc định vắng/có mặt |
| Buổi gốc hủy và buổi học bù thay thế cùng nghĩa vụ | Mẫu số không tăng gấp đôi |
| Tổng tỷ lệ đạt nhưng chưa hoàn thành TH-03 | Không đủ điều kiện, nêu lý do hoạt động bắt buộc |
| Vắng có phép nhưng không có quy tắc loại trừ | Vẫn tính vắng theo chính sách |
| Hai nguồn ghi trùng một khoảng vắng | Chỉ tính khoảng vắng hợp nhất một lần |
| Hai khóa cùng lớp có chính sách khác nhau | Chọn đúng phiên bản cho từng lần đăng ký |
| Không xác định được chính sách chuyển tiếp | Chờ xác định, không lấy phiên bản mới nhất tùy ý |
| Thay đổi chính sách sau khi chốt | Không âm thầm tính lại; cần căn cứ hiệu lực và phiên bản quyết định mới |
| Hai người cùng mở yêu cầu sửa một buổi | Không làm mất điều chỉnh đã duyệt; giữ lịch sử và giải quyết xung đột |
| Sửa số vắng làm đổi kết luận sau khi gửi danh sách | Tạo bản mới, chuyển thay đổi và xác nhận tiếp nhận |
| Danh sách dự đánh giá đang giữ bản cũ | Cảnh báo không đồng bộ, không coi cập nhật đã hoàn tất |
| Nghĩa vụ bằng 0 do miễn được duyệt | Không chia cho 0; xử lý không áp dụng theo căn cứ |
| Một lần thi lại không phát sinh lần học mới | Không tạo điểm danh giả; đối chiếu quyền dùng lại kết luận |

### Các bất biến cần bảo vệ

- Mỗi quyết định truy được về đúng lần đăng ký, không chỉ về mã sinh viên.
- Chỉ tính buổi và thời lượng thuộc nghĩa vụ đã được xác định.
- Cùng một nghĩa vụ không được nhân đôi vì học bù, chuyển lớp hoặc nhập từ nhiều nguồn.
- Thiếu dữ liệu không bị biến thành một lỗi chuyên cần của người học.
- Quyết định cũ vẫn giải thích được dù chính sách hoặc dữ liệu hiện tại đã thay đổi.
- Sửa một điều kiện chuyên cần không tự bỏ qua các cửa kiểm tra khác.
- Một kết luận đã thay thế không được tiếp tục coi là bản hiện hành trong danh sách tổ chức đánh giá.

## Checklist nghiệm thu

- [ ] Mỗi kết luận truy được về người học, lần đăng ký, học phần/phiên bản, lớp, kỳ và thành phần đánh giá cụ thể.
- [ ] Phạm vi chính sách đã được xác nhận theo cơ sở, chương trình, khóa và quy định chuyển tiếp; trường hợp chưa rõ không tự chốt.
- [ ] Đơn vị tính, mẫu số, ngưỡng và quy tắc bằng ngưỡng được ghi rõ; thử đúng hai ca 450 và 451 trên 2.250 phút.
- [ ] Buổi hủy và học bù có ánh xạ nghĩa vụ, không nhân đôi mẫu số; mọi kế hoạch chưa hoàn tất có hướng xử lý được duyệt.
- [ ] Dữ liệu chưa xác nhận được nhận diện riêng, có người phụ trách và không tự chuyển thành vắng hoặc có mặt.
- [ ] Các khoảng vắng từ nhiều nguồn đã hợp nhất; kiểm tra được 0 ≤ A ≤ D mà không cắt số liệu để che lỗi.
- [ ] Đã kiểm tra TH-03 và các hoạt động bắt buộc độc lập với tỷ lệ tổng; mọi lý do không đạt được thông báo đủ.
- [ ] Vắng có phép, chuyển lớp, học lại, thi lại và công nhận tín chỉ có căn cứ riêng; không tạo hoặc sao chép bằng chứng tham gia giả.
- [ ] Đáp ứng ca D = 0: phân biệt miễn có quyết định với thiếu kế hoạch, không chia cho 0 hoặc hiển thị tham gia 100% tùy ý.
- [ ] Sửa sau chốt tạo phiên bản thay thế có người duyệt và căn cứ; danh sách khảo thí chỉ báo đồng bộ khi đã xác nhận đúng phiên bản.
- [ ] Người học thấy phép tính và kênh yêu cầu sửa của mình; khảo thí không nhận giấy tờ nhạy cảm vượt nhu cầu tổ chức đánh giá.
- [ ] Kết luận chuyên cần được tách khỏi quyền dự đánh giá tổng thể; xử lý khiếu nại điểm danh không âm thầm thay thế quy trình phúc khảo điểm.

## 14. Tổng kết

Phân tích điều kiện chuyên cần cần bảo đảm ba lớp nhất quán:

1. **Đúng nghĩa vụ:** ai phải học gì, trong lần đăng ký nào, theo chương trình của khóa nào.
2. **Đúng căn cứ:** lịch đã tổ chức, dữ liệu đã xác nhận, ngoại lệ được duyệt và phiên bản chính sách phù hợp.
3. **Đúng hệ quả:** kết luận có thể giải thích, thay đổi được kiểm soát và đến đúng bộ phận tổ chức đánh giá.

Tỷ lệ chỉ là một phần của quyết định. Một quy trình tốt không “đủ điểm danh thì cho thi” một cách máy móc, mà phân biệt rõ đạt ngưỡng, thiếu dữ liệu, thiếu hoạt động bắt buộc, không còn nghĩa vụ và quyền dùng lại kết luận cho lần đánh giá tiếp theo.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khung đào tạo, đánh giá và công nhận kết quả. Ngưỡng 20%, TH-03 và ATT-A-2026.1 trong bài vẫn là giả định; khi vận hành phải tra văn bản hiện hành và quy chế cụ thể của cơ sở, không suy ra ngưỡng chuyên cần từ các chuẩn trao đổi dữ liệu.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu khung đánh giá kết quả học tập, công nhận kết quả/chuyển đổi tín chỉ và trách nhiệm cụ thể hóa quy chế tại cơ sở để xác định căn cứ của điều kiện dự đánh giá. [Hồ sơ văn bản và tài liệu đính kèm trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160); đối chiếu cả văn bản đính chính và hiệu lực tại thời điểm vận hành.
2. **European Commission, ECTS Users’ Guide (2015).** Tra phần 3.5 về học, dạy và đánh giá cùng các phần công nhận tín chỉ để phân biệt hoàn thành hoạt động học và đạt chuẩn đầu ra với chỉ hiện diện tại lớp. [Bản hướng dẫn chính thức](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf); tài liệu không đặt ngưỡng chuyên cần chung cho cơ sở Việt Nam.
3. **Quality Assurance Agency for Higher Education, UK Quality Code for Higher Education (2024), Principles 11 và 12.** Tra khung dạy, học, đánh giá và yêu cầu minh bạch, dễ tiếp cận của quy trình phản ánh/khiếu nại để rà soát cách xử lý yêu cầu sửa và giải thích kết luận cho người học. [Bản nguyên tắc chính thức của QAA](https://www.qaa.ac.uk/docs/qaa/quality-code/uk-quality-code-for-higher-education-2024-sector-agreed-principles.pdf); đây là khung bảo đảm chất lượng tham khảo, không thay quy chế áp dụng tại cơ sở.

