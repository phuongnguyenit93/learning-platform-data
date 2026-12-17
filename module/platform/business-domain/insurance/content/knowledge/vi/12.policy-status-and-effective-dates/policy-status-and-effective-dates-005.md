# Trạng thái đang hiệu lực nhưng quyền lợi chưa qua thời gian chờ

> Hợp đồng đang hiệu lực không có nghĩa mọi quyền lợi đều đã vượt qua điều kiện thời gian chờ. Khi đánh giá một yêu cầu, phải xét đúng người được bảo hiểm, đúng quyền lợi và đúng mốc sự kiện theo phiên bản hợp đồng áp dụng, thay vì lấy trạng thái hôm nay hoặc ngày nhận đủ giấy tờ làm căn cứ thay thế.

## Mục tiêu học tập

- Phân biệt hiệu lực bảo hiểm, thời gian chờ của quyền lợi, tiến độ hồ sơ và kết quả thanh toán.
- Xác định mốc bắt đầu, cách tính, mốc kết thúc và sự kiện được đem so sánh theo từng điều khoản.
- Mô hình hóa thời gian chờ theo người, quyền lợi và phần tăng thêm mà không đổi sai trạng thái toàn hợp đồng.
- Truy nguyên kết luận từ phiên bản hợp đồng, lịch sử thay đổi và chứng cứ sự kiện.
- Xử lý bổ sung, gửi trùng, khôi phục, tái tục và thay đổi chương trình theo đúng phạm vi.
- Phối hợp kiểm tra thời gian chờ với khấu trừ, giới hạn và sổ sử dụng hạn mức.
- Viết đầu ra nghiệp vụ, nhánh ngoại lệ và tiêu chí nghiệm thu có thể kiểm chứng.

## 1. Phạm vi: có hiệu lực là một điều kiện, không phải toàn bộ kết luận

Bài này tập trung vào phân tích nghiệp vụ bảo hiểm khi một hợp đồng hoặc một phần tham gia đã có hiệu lực, nhưng điều kiện thời gian chờ của quyền lợi liên quan chưa được đáp ứng.

Câu hỏi cần trả lời không phải chỉ là “hợp đồng còn hiệu lực không?”, mà là:

1. Người và quyền lợi đang được yêu cầu có thuộc phạm vi bảo hiểm ở mốc liên quan không?
2. Điều khoản nào quy định thời gian chờ cho phạm vi đó?
3. Mốc nào của sự kiện phải nằm ngoài khoảng chờ?
4. Dữ kiện và bằng chứng đã đủ để kết luận chưa?
5. Nếu vượt qua cổng thời gian chờ, còn những điều kiện nào trước khi xác định số tiền được trả?

Điều 17–18 Luật Kinh doanh bảo hiểm, theo bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, đặt phạm vi quyền lợi, quy tắc điều khoản, thời hạn và thời điểm hiệu lực trong nội dung hợp đồng; bằng chứng giao kết cũng có quy định riêng. Đây là căn cứ để không dùng một nhãn trên màn hình thay cho toàn bộ nội dung đã giao kết. [Nguồn luật chính thức](https://vanban.chinhphu.vn/?docid=217203&pageid=27160).

### 1.1 Không lấy một thời gian chờ chung cho mọi sản phẩm

Trong phạm vi hợp đồng bảo hiểm sức khỏe, khoản 2 Điều 12 của văn bản được hợp nhất tại 44/2026/VBHN-TT-BTC quy định các yêu cầu đối với thời gian chờ, gồm mốc tính, trường hợp tai nạn và các mức tối đa theo nhóm quyền lợi. Mức tối đa theo quy định không tự trở thành thời gian chờ cụ thể của từng hợp đồng. Người phân tích phải kiểm tra phạm vi văn bản, điều khoản sản phẩm và quy định chuyển tiếp có liên quan. [Nguồn Bộ Tài chính trên Cổng Chính phủ](https://chinhphu.vn/?docid=219708&pageid=27160).

Một ví dụ sản phẩm là Quy tắc Bảo hiểm Sức khỏe Bùng Gia Lực của AIA, bản V102025: Chương III Điều 6 phân nhóm thời gian chờ, không áp dụng thời gian chờ cho tai nạn, và có quy định mốc tính liên quan khôi phục hoặc thay đổi đối với phần tăng thêm. Chỉ dùng ví dụ này để thấy cần quản lý phạm vi và phiên bản; không áp dụng nguyên xi cho hãng hoặc sản phẩm khác. [Điều khoản AIA, trang in 10](https://www.aia.com.vn/content/dam/vn-wise/san-pham/suc-khoe/cham-soc-suc-khoe/bung-gia-luc/file-pdf/021025-Quy-tac-va-dieu-khoan-Bao-hiem-Suc-khoe-Bung-Gia-Luc.pdf#page=11).

### 1.2 Quy ước cho toàn bộ ví dụ

Trừ phần dẫn nguồn nêu rõ tên văn bản hoặc sản phẩm, **mọi mã hợp đồng, con người, thời gian chờ, cách tính ngày, hạn mức, khấu trừ, quy trình và quyền thao tác dưới đây đều là dữ liệu giả lập để học phân tích nghiệp vụ**. Chúng không phải điều khoản của AIA, quy trình của một doanh nghiệp thực hay kết luận y khoa.

Các bài thực hành cuối bài độc lập với ví dụ chính và độc lập với nhau. Không cộng dồn phí, hồ sơ, hạn mức hoặc sự kiện giữa các bài.

## 2. Bốn lớp trạng thái phải được lưu riêng

Một ô “đang hiệu lực” thường trả lời quá ít câu hỏi nhưng lại bị dùng cho quá nhiều quyết định.

| Lớp | Câu hỏi nghiệp vụ | Ví dụ trạng thái | Không được suy ra |
|---|---|---|---|
| Hiệu lực của hợp đồng hoặc phần bảo hiểm | Phạm vi đó có hiệu lực ở thời điểm cần xét không? | Chưa bắt đầu, đang hiệu lực, gián đoạn, đã chấm dứt | Mọi sự kiện đều được trả |
| Điều kiện thời gian chờ của một phạm vi | Đã vượt qua khoảng chờ áp dụng cho quyền lợi/phần tăng thêm chưa? | Đang trong chờ, đã qua, không áp dụng, chưa đủ căn cứ | Hồ sơ đã đầy đủ hoặc đã được duyệt trả |
| Xử lý yêu cầu quyền lợi | Hồ sơ đã đến bước nào? | Đã tiếp nhận, cần bổ sung, đang đánh giá, đã có quyết định | Bảo hiểm có hoặc không có hiệu lực |
| Thanh toán | Nghĩa vụ tiền đã được thực hiện đến đâu? | Chưa lập lệnh, đang đối soát, đã trả, trả thất bại | Thời điểm bắt đầu hoặc kết thúc thời gian chờ |

Một hợp đồng có thể đồng thời:

- Đang hiệu lực tại ngày 15/01.
- Quyền lợi bệnh thông thường đang trong chờ.
- Quyền lợi tai nạn không áp dụng chờ.
- Yêu cầu bệnh đã tiếp nhận nhưng đang chờ tài liệu làm rõ mốc điều trị.
- Chưa có quyết định hoặc khoản thanh toán nào.

Không có mâu thuẫn trong tổ hợp này. Sai lầm xuất hiện khi hệ thống ép cả năm thông tin vào một trạng thái duy nhất.

### 2.1 Trạng thái hiện tại khác kết luận cho một sự kiện quá khứ

Ngày 10/02, khoảng chờ có thể đã kết thúc. Tuy nhiên, một sự kiện ngày 20/01 vẫn phải được đánh giá bằng mốc sự kiện mà điều khoản yêu cầu.

Vì vậy cần hai loại truy vấn:

- **Tra cứu hiện tại:** tại ngày tra cứu, quyền lợi nào đang qua cổng thời gian chờ?
- **Đánh giá yêu cầu cụ thể:** đối với sự kiện đã xác định, điều kiện thời gian chờ có được đáp ứng không?

Kết quả “đã qua chờ hôm nay” không tự sửa kết quả “sự kiện xảy ra trong chờ”. Ngược lại, sự kiện đủ điều kiện trong quá khứ không tự mất quyền xem xét chỉ vì hợp đồng hiện nay đã hết hạn; còn phải áp dụng các điều kiện và thời hạn yêu cầu theo hợp đồng.

### 2.2 “Không áp dụng” khác “chưa biết”

Không nên dùng một cờ đúng/sai cho tất cả tình huống:

- **Không áp dụng:** đã có căn cứ rằng phạm vi này không chịu thời gian chờ.
- **Đã qua:** có quy tắc và đủ dữ kiện để xác nhận vượt cổng.
- **Trong thời gian chờ:** có đủ dữ kiện cho kết luận chưa vượt cổng ở mốc xét.
- **Chưa đủ căn cứ:** thiếu phiên bản, mốc hoặc phân loại cần thiết.

“Chưa đủ căn cứ” không phải một lý do từ chối trá hình. Nó phải đi kèm điểm thiếu, nguồn cần bổ sung, người có quyền đánh giá và bước xử lý tiếp theo.

## 3. Đúng chủ thể trước khi đếm ngày

Thời gian chờ cần gắn với người hoặc đơn vị bảo hiểm chịu điều kiện đó, không gắn tùy tiện với tài khoản đăng nhập hoặc người chuyển tiền.

| Vai trò | Điều cần xác định | Lỗi dễ mắc |
|---|---|---|
| Bên mua bảo hiểm | Là chủ thể giao kết, thực hiện quyền và nghĩa vụ theo hợp đồng | Dùng ngày bên mua tham gia cho mọi người phụ thuộc |
| Người được bảo hiểm | Người có sự kiện, phần tham gia và quyền lợi được đánh giá | Dùng lịch sử chờ của người cùng gia đình |
| Người thụ hưởng | Có quyền nhận theo phạm vi chỉ định và căn cứ áp dụng | Cho rằng luôn được xem toàn bộ hồ sơ sức khỏe |
| Người yêu cầu hoặc đại diện | Có quyền nộp, bổ sung hoặc nhận kết quả trong phạm vi nào | Nộp hộ bị hiểu thành quyền thay đổi điều khoản |
| Người đánh giá chuyên môn | Được xác định phân loại và mốc y khoa khi cần | Để bộ phận tiếp nhận tự suy đoán ngày khởi phát bệnh |

Ví dụ giả lập: chị Mai là bên mua, chị Linh là người được bảo hiểm sức khỏe, anh Nam là người thụ hưởng của quyền lợi tử vong. Khi Linh có yêu cầu chi phí điều trị, hệ thống dùng lịch sử tham gia của Linh. Không lấy ngày Mai mua một hợp đồng khác, cũng không mặc định Nam là người được xem mọi chứng từ y tế.

Trong hợp đồng nhóm, mỗi người có thể có ngày bắt đầu tham gia khác ngày hiệu lực hợp đồng gốc. Tệp danh sách được tải lên cùng ngày không chứng minh mọi thành viên có chung mốc chờ. Nếu điều khoản cho phép cơ chế miễn hoặc công nhận thời gian đã tham gia ở nơi khác, phải có căn cứ áp dụng cho đúng người và phạm vi, không chỉ có tên cột “miễn chờ”.

## 4. Biến điều khoản thời gian chờ thành bộ quy tắc có thể kiểm chứng

Không chỉ lưu “chờ 30 ngày”. Con số đó chưa đủ để kiểm thử hoặc giải thích một quyết định.

| Thành phần quy tắc | Câu hỏi cần làm rõ | Ví dụ dữ liệu cần giữ |
|---|---|---|
| Nguồn và phiên bản | Nội dung nào thực sự áp dụng cho hợp đồng này? | Tài liệu điều khoản, phụ lục, mã quy tắc và phạm vi chuyển tiếp |
| Đơn vị áp dụng | Cả sản phẩm, một quyền lợi hay chỉ phần tăng thêm? | Người, quyền lợi, lớp cơ bản/tăng thêm |
| Nhóm sự kiện | Nhóm nào chịu khoảng chờ nào? | Bệnh thông thường, nhóm được định nghĩa riêng, tai nạn |
| Mốc khởi tính | Bắt đầu từ sự kiện nghiệp vụ nào? | Bắt đầu bảo hiểm, khôi phục đã chấp thuận, tăng quyền lợi có hiệu lực |
| Đơn vị thời gian | Ngày lịch, tháng hay cách quy định khác? | Số lượng, đơn vị và lịch áp dụng |
| Biên thời gian | Có tính ngày đầu không, tại đúng mốc cuối ra sao? | Mốc bắt đầu, mốc đủ điều kiện, bao gồm/không bao gồm biên |
| Mốc sự kiện để so | Điều khoản nhìn vào ngày nào? | Ngày tai nạn, ngày điều trị hoặc mốc được định nghĩa riêng |
| Ngoại lệ hợp lệ | Trường hợp nào không áp dụng hoặc được công nhận liên tục? | Điều kiện, phạm vi và bằng chứng |
| Thay đổi trong vòng đời | Khi khôi phục, tái tục hoặc tăng quyền lợi thì tính thế nào? | Giữ nguyên, tính lại, tách phần tăng, cần đánh giá |
| Thẩm quyền và giải thích | Ai được phê duyệt cách hiểu, ai xử lý thiếu dữ kiện? | Vai trò, điểm chuyển chuyên viên và nội dung giải thích |

### 4.1 Không đồng nhất các điều kiện thời gian

Các khái niệm sau có thể cùng xuất hiện nhưng không được dùng thay nhau:

- Thời gian chờ để xác định sự kiện có đi qua một cổng quyền lợi hay không.
- Thời gian sống còn sau một chẩn đoán, nếu quyền lợi có quy định.
- Khoảng theo dõi hoặc tiêu chí chẩn đoán theo định nghĩa quyền lợi.
- Khoảng tối thiểu giữa hai lần chi trả.
- Thời hạn thông báo hoặc nộp yêu cầu.
- Thời hạn giải quyết sau khi đủ hồ sơ.
- Thời gian cân nhắc hợp đồng.
- Thời gian gia hạn đóng phí.

Một hồ sơ có thể đã qua chờ nhưng chưa đáp ứng một điều kiện khác. Cũng có thể nộp đúng hạn nhưng sự kiện vẫn rơi vào chờ. Không đặt mọi lý do vào mã “WAITING”.

### 4.2 Không tự chọn mốc y khoa thuận tiện nhất

Ngày nhập viện, ngày triệu chứng được ghi nhận, ngày chẩn đoán, ngày thực hiện thủ thuật và ngày thanh toán viện phí có thể khác nhau. Quyền lợi nào dùng mốc nào phải xuất phát từ nội dung áp dụng.

Nếu có mâu thuẫn:

1. Giữ nguyên các ngày và nguồn tương ứng.
2. Xác định câu hỏi điều khoản cần trả lời.
3. Gửi đúng tuyến chuyên môn để làm rõ.
4. Ghi kết quả, người kết luận, bằng chứng và phạm vi sử dụng.
5. Đánh giá lại khi đủ căn cứ.

Không để người phân tích nghiệp vụ hoặc hệ thống suy ra chẩn đoán chỉ từ một mã dịch vụ. Không thay ngày sự kiện bằng ngày khách hàng gửi ảnh vì ảnh dễ lấy hơn.

## 5. Tính ngày: cần mốc đủ điều kiện rõ ràng

Trong ví dụ giả lập của bài, quy tắc W-DATE/2 dùng ngày lịch theo múi giờ Asia/Ho_Chi_Minh:

- Mốc bắt đầu ở 00:00 ngày hiệu lực của phạm vi tương ứng.
- Khoảng chờ N ngày là khoảng từ mốc bắt đầu, có bao gồm mốc đầu, đến mốc bắt đầu cộng N ngày, không bao gồm mốc cuối.
- Một sự kiện tại đúng mốc cuối đã vượt cổng chờ.
- Các kỳ tham gia trong ví dụ không bị gián đoạn, trừ khi tình huống nói khác.

Đây là quy ước học tập, không phải công thức mặc định được gán cho mọi điều khoản thực tế.

| Bắt đầu | Khoảng chờ | Khoảng chưa vượt cổng trong ví dụ | Mốc đầu tiên đã vượt cổng |
|---|---:|---|---|
| 01/01/2027, 00:00 | 30 ngày | Từ 01/01 đến trước 31/01 | 31/01/2027, 00:00 |
| 01/01/2027, 00:00 | 90 ngày | Từ 01/01 đến trước 01/04 | 01/04/2027, 00:00 |
| 01/05/2027, 00:00 | 30 ngày | Từ 01/05 đến trước 31/05 | 31/05/2027, 00:00 |

Hai kiểm tra biên bắt buộc:

- Sự kiện 30/01/2027, 23:59 vẫn trước mốc 31/01.
- Sự kiện 31/01/2027, 00:00 đạt cổng 30 ngày trong quy tắc giả lập này.

Nếu chứng cứ chỉ xác nhận “ngày 31/01” và quy tắc dùng độ chính xác ngày, không yêu cầu giờ phút vô ích. Nếu hai phía của một biên trong ngày dẫn đến hai kết luận khác nhau, thiếu giờ có thể là điểm cần làm rõ. Đặc tả phải nêu độ chính xác cần thiết, không tự thêm 00:00 cho mọi dữ liệu thiếu giờ.

Không tính 30 ngày thành một tháng bằng mọi giá. Không lấy ngày chạy tác vụ đêm làm ngày hết chờ. Tác vụ cập nhật hiển thị chạy muộn không được kéo dài khoảng chờ thực sự đã được xác định.

## 6. Quyền lợi và phần tăng thêm có thể có các đồng hồ khác nhau

Sản phẩm giả lập SK-MH/2 có:

| Phạm vi | Quy tắc chờ trong dữ liệu học tập | Mốc sự kiện để so |
|---|---|---|
| NTR do bệnh thông thường | 30 ngày từ mốc bắt đầu phạm vi | Ngày bắt đầu điều trị của đợt độc lập theo định nghĩa giả lập |
| DTR-X thuộc nhóm X đã được chuyên môn xác nhận | 90 ngày từ mốc bắt đầu phạm vi | Mốc chẩn đoán theo định nghĩa giả lập của nhóm X |
| NTR do tai nạn đáp ứng định nghĩa | Không áp dụng chờ | Vẫn phải xác định tai nạn và phạm vi bảo hiểm |
| Phần tăng hạn mức NTR cho bệnh thông thường | 30 ngày từ ngày phần tăng có hiệu lực | Cùng mốc sự kiện với NTR của đợt đó |

Nhóm X là nhãn học tập, không phải tên bệnh và không hướng dẫn tự phân loại bệnh.

### 6.1 “Một hợp đồng đã qua chờ” là cách nói thiếu phạm vi

Ngày 15/02 trong ví dụ:

- NTR bệnh thông thường của phạm vi bắt đầu 01/01 đã qua cổng 30 ngày.
- DTR-X có cùng mốc bắt đầu chưa qua cổng 90 ngày.
- Tai nạn vẫn đi theo nhánh không áp dụng chờ.
- Người phụ thuộc bắt đầu tham gia 01/02 có thể có đồng hồ riêng.
- Phần tăng mới có thể đang chờ dù phần cơ bản đã trưởng thành.

Vì vậy, một mốc “waitingEndDate” duy nhất ở cấp hợp đồng dễ làm mất thông tin. Có thể cung cấp một tóm tắt ở màn hình, nhưng dữ liệu nền phải phân biệt được các phạm vi dẫn đến kết luận khác nhau.

### 6.2 Phần tăng thêm không được kéo lùi quyền lợi cũ

Giả sử hạn mức cơ bản 200 triệu đã qua chờ. Phần tăng 100 triệu có hiệu lực 01/05, chờ 30 ngày đối với bệnh thông thường.

Sự kiện 20/05 không làm toàn bộ 300 triệu trở thành “đang chờ”. Với dữ kiện này:

- Phần cơ bản được đi tiếp qua các cổng khác.
- Phần tăng chưa vượt cổng chờ ở ngày sự kiện.
- Số tiền có thể trả còn tùy chi phí hợp lệ, khấu trừ, giới hạn phụ và số dư chung.

Ngược lại, khi qua 31/05, phần tăng không tự dùng để trả cho sự kiện 20/05. Không chuyển một sự kiện cũ thành mới bằng cách chờ đủ ngày rồi gửi lại.

Tách lớp để xác định điều kiện không có nghĩa tạo hai sổ hạn mức độc lập rồi cộng sai. Cần giữ quan hệ lớp quyền lợi với cùng nhóm giới hạn mà hợp đồng quy định.

## 7. Luồng đánh giá từ yêu cầu đến kết quả có căn cứ

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và nhận diện lần gửi"] --> B["Xác định người, quyền lợi và sự kiện"]
    B --> C["Lấy lịch sử hiệu lực và phiên bản áp dụng"]
    C --> D["Tách phần cơ bản, tăng thêm và quy tắc chờ"]
    D --> E{"Đủ mốc và phân loại?"}
    E -->|"Chưa"| F["Bổ sung có mục tiêu, giữ nguyên lịch sử"]
    F --> B
    E -->|"Đủ"| G["So từng phạm vi với mốc sự kiện"]
    G --> H{"Kết quả cổng thời gian"}
    H -->|"Không đạt"| I["Lập kết luận đúng phạm vi và lý do"]
    H -->|"Đạt hoặc không áp dụng"| J["Xét phạm vi, khấu trừ, giới hạn và sổ dùng chung"]
    I --> K["Kiểm tra bộ căn cứ và quyền trước chốt"]
    J --> K
    K --> L["Ghi quyết định và bàn giao được xác nhận"]
    L --> M["Theo dõi thanh toán, bổ sung hoặc khiếu nại"]
```

Các bước là luồng nghiệp vụ đề xuất cho bài học, không buộc dự án dùng một công nghệ cụ thể.

### 7.1 Thứ tự kiểm tra cần giữ ý nghĩa

Có thể tối ưu cách lấy dữ liệu, nhưng kết quả phải phản ánh đủ căn cứ:

- Sai người thì chưa được dùng đồng hồ chờ của người khác.
- Chưa xác định quyền lợi thì chưa được chọn một thời gian chờ cho tiện.
- Chưa đủ chứng cứ mốc thì không được coi “trong chờ” là kết luận chắc chắn.
- Đã qua chờ thì đi tiếp đánh giá, không tự sinh lệnh chi.
- Một dòng không đạt không làm các dòng quyền lợi độc lập khác tự động không đạt.

Nếu vận hành cho phép xử lý từng phần, phải chỉ rõ phần nào đã chốt và phần nào còn mở. Không gửi thông báo “hồ sơ hoàn tất” khi chỉ mới xong kiểm tra thời gian chờ.

## 8. Dữ liệu tối thiểu để người khác tái dựng được kết luận

| Nhóm dữ liệu | Nội dung tối thiểu | Giá trị kiểm chứng |
|---|---|---|
| Phạm vi hợp đồng | Hợp đồng, phần tham gia, người, quyền lợi, lớp quyền lợi | Không dùng nhầm phạm vi |
| Hiệu lực | Từ/đến, gián đoạn, khôi phục, thay đổi có hiệu lực | Tái dựng trạng thái tại mốc cần xét |
| Quy tắc | Phiên bản điều khoản, điều khoản chờ, ngoại lệ, cách tính | Giải thích tại sao có mốc đó |
| Mốc khởi tính | Loại sự kiện, ngày giờ hoặc ngày, nguồn, quyết định | Không lấy ngày nhập dữ liệu thay ngày nghiệp vụ |
| Sự kiện quyền lợi | Mã đợt/sự kiện, mốc theo định nghĩa, phân loại và bằng chứng | Không dịch mốc vì bổ sung hoặc gửi lại |
| Kết quả chờ | Áp dụng không, khoảng chờ, mốc so, kết luận, lý do | Truy vấn được cả hiện tại và quá khứ |
| Các cổng khác | Phạm vi, loại trừ, chi phí hợp lệ, khấu trừ, giới hạn | Không nhầm qua chờ với được trả |
| Sổ hạn mức | Đơn vị giới hạn, kỳ, đã trả, đang giữ, bản điều chỉnh | Chống dùng vượt số dư |
| Quyết định | Người có quyền, thời điểm, bộ căn cứ, phần còn mở | Phân biệt dự thảo và đã chốt |
| Gửi và tiếp nhận | Bản thông báo, người nhận, phạm vi nội dung, biên nhận | Không suy gửi thành đã nhận |

### 8.1 Cần hai trục thời gian

Một bản điều chỉnh có thể được ghi nhận ngày 10/06 nhưng sửa một mốc hiệu lực hoặc chứng cứ của sự kiện tháng 05.

Nên phân biệt:

- Thời điểm nghiệp vụ mà nội dung có tác dụng.
- Thời điểm hệ thống nhận và ghi nhận nội dung đó.

Việc lưu lịch sử không tự cho phép hồi tố quyền lợi. Một kết quả xem xét lại phải có thẩm quyền, nguồn và phạm vi, không phải sửa trực tiếp dòng cũ cho khớp kết luận mới.

### 8.2 Không lưu dữ liệu y tế vượt nhu cầu

Bộ phận thu phí không cần thấy toàn văn bệnh án để biết một khoản chi đã được duyệt. Bên mua hợp đồng nhóm không đương nhiên được xem chẩn đoán của từng thành viên.

Đặc tả nên chỉ rõ:

- Ai được xem chứng cứ gốc và ai chỉ xem kết luận đã phân quyền.
- Nguồn được phép dùng cho quyết định nào.
- Nhật ký truy cập và thay đổi kết luận.
- Mẫu thông báo không lộ dữ liệu của người khác.
- Cách yêu cầu bổ sung không lặp đi lặp lại cùng một tài liệu đã có và còn dùng được.

## 9. Ví dụ hoàn chỉnh: hợp đồng hiệu lực, phần tăng đang chờ, hồ sơ nộp sau khi hết chờ

### 9.1 Dữ kiện và quy tắc giả lập

Hợp đồng POL-W120 bảo hiểm sức khỏe cho Linh, bên mua là Mai. Nam chỉ là người thụ hưởng của quyền lợi tử vong; không phải người có quyền mặc định xem bệnh án.

Bộ quy tắc SK-MH/2 và W-DATE/2 được chấp thuận áp dụng cho ví dụ:

| Nội dung | Dữ kiện |
|---|---|
| Phạm vi cơ bản | Có hiệu lực từ 01/01/2027, 00:00, liên tục trong năm 2027 |
| NTR bệnh thông thường | Chờ 30 ngày, xét ngày bắt đầu điều trị của đợt độc lập |
| DTR-X | Chờ 90 ngày, xét mốc chẩn đoán nhóm X đã được chuyên môn xác nhận |
| NTR tai nạn | Không áp dụng chờ, vẫn phải kiểm tra định nghĩa và các điều kiện khác |
| Hạn mức năm cơ bản của nhóm MED | 200 triệu đồng |
| Phần tăng của cùng nhóm MED | Thêm tối đa 100 triệu từ 01/05/2027; NTR bệnh thông thường của phần tăng chờ 30 ngày |
| Khấu trừ NTR trong tình huống tính tiền | 10 triệu mỗi đợt; áp dụng một lần trước khi so với số dư |
| Quan hệ giới hạn | Phần tăng không tạo khoản chi thứ hai cho cùng chi phí; tổng thuộc cùng nhóm MED |
| Thẩm quyền | MED-12 xác nhận phân loại/mốc; CLM-12 duyệt quyền lợi; OPS-12 chuyển kết quả; PAY-12 xử lý tiền theo phạm vi được giao |

Không có loại trừ hoặc giới hạn phụ nào khác làm giảm con số trong phần tính tiền sau đây; đây là dữ kiện của case, không phải giả định ngầm cho sản phẩm thực.

### 9.2 Các sự kiện minh họa không có cùng kết quả

| Mã | Sự kiện đã xác nhận | Ngày nộp | Kết quả riêng ở cổng chờ |
|---|---|---|---|
| E01 | Tai nạn ngày 12/01; đúng định nghĩa giả lập | 15/01 | Không áp dụng chờ |
| E02 | Bệnh thông thường, bắt đầu điều trị ngày 20/01 | 10/02 | Trong chờ cơ bản, vì trước 31/01 |
| E03 | Mốc chẩn đoán nhóm X ngày 15/03 | 10/04 | Trong chờ 90 ngày, vì trước 01/04 |
| E04 | Bệnh thông thường, đợt độc lập bắt đầu 20/05 | 05/06 | Cơ bản đã qua; phần tăng chưa qua ở ngày sự kiện |

Việc nộp E02 sau 31/01 hoặc E03 sau 01/04 không làm các sự kiện vượt cổng. E04 nộp sau 31/05 cũng không làm phần tăng đủ điều kiện cho ngày 20/05.

E01 được duyệt và đã trả 20 triệu trong dữ kiện case. E02 và E03 không được chi ở các phạm vi đang xét, có quyết định riêng nêu căn cứ; chúng không tạo khoản tiêu hạn mức MED trong ví dụ. Không suy ra các kết luận đó cho mọi quyền lợi khác nếu chưa có yêu cầu và căn cứ tương ứng.

### 9.3 Tính E04 sau khi đi qua cổng chờ

Bộ chứng cứ E04/r3 xác nhận:

- Người được bảo hiểm là Linh, không phải Mai.
- Đợt điều trị độc lập bắt đầu 20/05/2027.
- MED-12 đã phân loại bệnh thông thường; không phải hồ sơ gửi lại của E02.
- Chi phí hợp lệ đã đánh giá là 180 triệu.
- Khấu trừ mỗi đợt là 10 triệu, chưa từng áp dụng cho E04.
- Sổ MED-2027/r8 có đã trả 20 triệu và giữ 30 triệu cho một yêu cầu khác Q-HOLD đã hợp lệ.
- Chưa có khoản giữ hoặc trả nào cho E04; không có giữ hoàn hoặc điều chỉnh khác.

Các bước:

1. Chọn POL-W120/v2 có hiệu lực tại 20/05, gồm phần cơ bản và phần tăng có điều kiện riêng.
2. Cơ bản: mốc đủ chờ là 31/01; E04 vượt cổng.
3. Phần tăng: mốc đủ chờ là 31/05; E04 chưa vượt cổng.
4. Chi phí sau khấu trừ: 180 − 10 = 170 triệu.
5. Cơ bản còn khả dụng: 200 − 20 − 30 = 150 triệu.
6. Phần đủ căn cứ để xét giữ cho E04 trong ảnh chụp này là nhỏ hơn giữa 170 và 150, tức 150 triệu.
7. Phần tăng đóng góp 0 cho E04 do điều kiện chờ của phần đó, không phải do hợp đồng mất hiệu lực.

Phân rã 180 triệu trong case:

| Thành phần | Số tiền, triệu đồng | Ý nghĩa |
|---|---:|---|
| Khấu trừ | 10 | Phần tự chịu theo quy tắc giả lập |
| Phần có thể giữ từ cơ bản trong ảnh chụp | 150 | Đã qua chờ và còn số dư |
| Phần sau khấu trừ chưa được đáp ứng từ số dư cơ bản | 20 | Không được lấy phần tăng đang chờ để lấp tự động |
| Tổng | 180 | Đối chiếu khép kín |

Không gọi toàn bộ 30 triệu ngoài phần giữ là “do thời gian chờ”: 10 triệu là khấu trừ; 20 triệu còn lại liên quan giới hạn khả dụng khi phần tăng không được dùng cho sự kiện này.

Nếu Q-HOLD được giải phóng hợp lệ trước chốt, số dư thay đổi và phải tính lại. Khi đó không được tiếp tục dùng 150 như con số cố định. Việc giải phóng phải có bằng chứng, không được tự giả định để trả nhiều hơn.

### 9.4 Ba quyết định thiết kế và lý do

**Quyết định 1: tách kết quả theo lớp quyền lợi.** E04 có kết quả cơ bản đạt, phần tăng chưa đạt. Cách này bảo toàn phần quyền lợi đã trưởng thành; không hạ toàn hợp đồng về “chờ”.

**Quyết định 2: khóa mốc sự kiện, không khóa ngày gửi lần cuối.** E04 được nộp 05/06 nhưng xét 20/05. Cách này ngăn việc gửi lại hoặc bổ sung làm dịch mốc để vượt cổng.

**Quyết định 3: kết luận chờ và sổ hạn mức có liên kết nhưng không dùng chung một nhãn.** Không đạt phần tăng không đồng nghĩa số dư cơ bản bằng 0; đã qua chờ cũng không đồng nghĩa sổ còn đủ. Cách này giải thích được tại sao ảnh chụp hiện tại xét giữ 150 thay vì 170 hoặc 270 triệu.

### 9.5 Bản bàn giao đã điền từ dữ kiện case

Ngày 08/06/2027, trước khi ghi, CLM-12 kiểm tra từng thành phần của bộ nguồn còn được chấp nhận cho đúng người, sự kiện và lớp quyền lợi; quyền duyệt và giữ của CLM-12 vẫn hợp lệ. Không chỉ so ngày hiển thị: phiên bản quy tắc, chứng cứ, kết luận chuyên môn, chi phí và sổ có thể đổi độc lập dù ngày sự kiện không đổi. Trước bước chuyển tiếp, OPS-12 kiểm tra lại quyền chuyển đúng phạm vi và quyền tiếp nhận nội dung tiền tương ứng của PAY-12.

| Thành phần HANDOFF-W120/01 | Giá trị và kết quả đã xác định |
|---|---|
| Đối tượng | POL-W120, người Linh, E04, yêu cầu CLM-E04/01 |
| Phiên bản hợp đồng | POL-W120/v2, phạm vi hiệu lực tại 20/05/2027 |
| Quy tắc | SK-MH/2, W-DATE/2 và bảng nhóm MED |
| Bằng chứng | E04/r3, kết luận MED-12/04 xác nhận người, nhóm và mốc 20/05 |
| Kết quả chờ | Cơ bản đạt; phần tăng chưa đạt cho E04, mốc 31/05 không hồi tố |
| Căn cứ tiền | COST-E04/1: 180; khấu trừ 10; MED-2027/r8: đã trả 20, đang giữ Q-HOLD 30 |
| Bộ nguồn trước ghi | POL-W120/v2; SK-MH/2; W-DATE/2; E04/r3; MED-12/04; COST-E04/1; MED-2027/r8, đều khớp với lần tính này |
| Kết quả tính | Đề nghị giữ E04 150 triệu; không có phần giữ cho lớp tăng |
| Quyết định | CLM-12 ghi DEC-E04/01 đúng phạm vi và bộ nguồn |
| Kết quả sổ | Ghi giữ RES-E04/01 thành công; sau ghi đã trả 20, tổng giữ 180, khả dụng cơ bản 0 |
| Bàn giao | OPS-12 gửi đúng HANDOFF-W120/01; PAY-12 xác nhận tiếp nhận bằng ACK-PAY/01 |
| Việc đã xong | Quyết định phạm vi và giữ 150 trong ảnh chụp đã được ghi, trách nhiệm xử lý tiền đã chuyển |
| Việc còn mở | Chưa có xác nhận tiền thực sự đến người có quyền nhận; không ghi “đã trả 150” |
| Giải thích | Thông báo tách 10 khấu trừ, 150 giữ, 20 chưa được đáp ứng; không nói toàn hợp đồng chưa hiệu lực |

Các mã quyết định, giữ và biên nhận là dữ kiện giả lập đã có của case. Với hồ sơ thực, không được tự điền mã để làm cho bản bàn giao trông hoàn chỉnh.

Đọc nguồn thành công chỉ chứng minh đã lấy được căn cứ; DEC-E04/01 chứng minh quyết định, RES-E04/01 chứng minh ghi giữ, còn ACK-PAY/01 chỉ chứng minh tiếp nhận bàn giao. Không biên nhận nào trong ba loại sau thay cho bằng chứng đã thanh toán. Mỗi hành động gây tác động phải kiểm tra lại bộ căn cứ liên quan và quyền tại chính điểm thực hiện; nếu một nguồn bị thay thế hoặc thu hồi trước ghi, giữ bản tính cũ để truy nguyên và đánh giá tác động trước khi thử chốt lại.

### 9.6 Các nhánh ngoại lệ phải được đặc tả

1. **Thiếu căn cứ ngày điều trị:** giữ kết quả “chưa đủ căn cứ”, yêu cầu đúng phần tài liệu; không tạm kết luận E04 trong chờ.
2. **Có bản sửa E04/r4 trước chốt:** không dùng r3 như vẫn mới nhất; đánh giá tác động của bản sửa theo thẩm quyền.
3. **Có người khác dùng số dư trước chốt:** đọc lại sổ, không giữ 150 từ r8 nếu nền đã đổi.
4. **Giữ tiền đã ghi nhưng mất phản hồi:** đối soát theo ý định E04 và mã giao dịch; không tạo thêm giữ 150 lần hai.
5. **Xác minh ghi thất bại trước khi tồn tại giữ:** giữ trạng thái chưa hoàn thành, chỉ thử lại sau kiểm tra nền và quyền; không tự coi đã có RES-E04/01.
6. **Bổ sung cho E02 vào tháng 06:** vẫn liên kết E02; chỉ thay kết luận nếu có căn cứ xem xét lại hợp lệ, không đổi thành sự kiện tháng 06.
7. **Khiếu nại về mốc hoặc cách hiểu:** bảo toàn bản quyết định cũ, nguồn và thông báo; chuyển tuyến xem xét, không tự sửa điều khoản.
8. **Quyền giữ của CLM-12 bị thu hồi sau khi tính:** không tạo giữ mới từ quyền cũ dù số dư và ngày sự kiện không đổi; chuyển đúng tuyến còn thẩm quyền, không thông báo bàn giao đã hoàn tất.

## 10. Bổ sung, gửi trùng và đợt điều trị mới là ba việc khác nhau

| Tình huống | Cách nhận diện | Xử lý thời gian chờ | Xử lý hạn mức |
|---|---|---|---|
| Bổ sung giấy ra viện cho yêu cầu đã có | Cùng người, cùng đợt, tài liệu mới | Giữ mốc cũ trừ khi chứng cứ làm thay đổi kết luận hợp lệ | Không tạo giữ mới chỉ vì thêm tệp |
| Gửi lại cùng bộ hồ sơ do chưa thấy phản hồi | Cùng ý định yêu cầu và cùng sự kiện | Trả kết quả hoặc trạng thái đã có | Không trừ/giữ lần hai |
| Tài liệu sửa một ngày đã ghi | Cùng đợt nhưng có bản chứng cứ thay thế | Đánh giá tác động, lưu cũ–mới và người kết luận | Chỉ điều chỉnh theo quyết định hợp lệ |
| Đợt điều trị độc lập mới | Có căn cứ phân biệt đợt theo điều khoản | Dùng mốc của đợt mới | Kiểm tra sổ dùng chung và quy tắc mỗi đợt |
| Tái phát hoặc điều trị nối tiếp | Cần đánh giá theo định nghĩa đợt và quyền lợi | Không tự mặc định mốc mới hoặc cũ | Không tự tách đợt để áp lại khấu trừ hay hạn mức |

Ngày hóa đơn mới không tự chứng minh đợt mới. Cùng chẩn đoán cũng không tự chứng minh cùng đợt. Phân loại này cần căn cứ đúng sản phẩm và chuyên môn được phân quyền.

Nếu một tài liệu đã được tiếp nhận ở hồ sơ A nhưng thực tế thuộc người B, không sao chép kết luận của A sang B. Việc sửa liên kết phải giữ dấu vết và thực hiện đúng quyền, nhất là với dữ liệu sức khỏe.

## 11. Khôi phục, tái tục và thay đổi không phải lúc nào cũng khởi động lại mọi đồng hồ

### 11.1 Khôi phục sau gián đoạn

Cần đọc quy định của đúng quyền lợi:

- Khoảng gián đoạn có được bảo hiểm không?
- Khôi phục được chấp thuận từ thời điểm nào?
- Điều kiện chờ nào tính lại và cho phạm vi nào?
- Các sự kiện trước, trong và sau khoảng gián đoạn được đánh giá ra sao?
- Có quy định công nhận liên tục hoặc ngoại lệ nào không?

Ngày khách hàng nộp tiền khôi phục không tự là ngày quyết định khôi phục có hiệu lực. Trạng thái “đang xét khôi phục” không đủ để đánh dấu mọi quyền lợi đã hoạt động.

### 11.2 Tái tục liên tục

Không tự chạy lại thời gian chờ chỉ vì sang năm hợp đồng hoặc có số chứng nhận mới. Cũng không tự miễn chờ chỉ vì có từ “tái tục”.

Cần xác định liệu có liên tục, thay sản phẩm, thay người, tăng mức, thay nhóm quyền lợi hoặc có điều kiện riêng không. Phần giữ nguyên có thể khác phần bổ sung. Sổ hạn mức sang kỳ mới và đồng hồ chờ là hai cơ chế khác nhau.

### 11.3 Thay đổi chương trình hoặc tăng quyền lợi

Lưu phần không đổi, phần tăng, mốc hiệu lực và điều kiện riêng. Không dùng một trường “ngày thay đổi gần nhất” để khởi động lại mọi điều kiện, kể cả thay địa chỉ không ảnh hưởng quyền lợi.

Nếu nhà sản phẩm cho phép miễn hoặc giảm chờ theo điều kiện cụ thể, đặc tả cần nêu phạm vi, nguồn công nhận, người phê duyệt và cách ghi nhận. Người vận hành không được bấm “miễn chờ” để giải quyết một khiếu nại mà thiếu căn cứ.

## 12. Màn hình và thông báo phải nói đúng điều đã biết

### 12.1 Hiển thị hiện tại

Một tóm tắt phù hợp cho sản phẩm giả lập có thể là:

> Hợp đồng đang hiệu lực. Một số quyền lợi hoặc phần tăng thêm có điều kiện thời gian chờ riêng. Xem chi tiết theo người và quyền lợi; thông tin này không phải quyết định chi trả cho một sự kiện cụ thể.

Chi tiết nên thể hiện:

- Người được bảo hiểm và phạm vi được phép xem.
- Tên quyền lợi/phần tăng.
- Mốc bắt đầu, mốc vượt chờ và nguồn điều khoản.
- Trạng thái tại ngày tra cứu.
- Cảnh báo “chưa đủ dữ liệu” nếu nền chưa được xác nhận.
- Liên kết đến giải thích quyền lợi và kênh yêu cầu xem xét.

### 12.2 Hiển thị cho yêu cầu cụ thể

Không chỉ ghi “không đủ thời gian chờ”. Cần có ít nhất:

- Quyền lợi và phần nào bị ảnh hưởng.
- Mốc sự kiện đã dùng và nguồn đã được chấp nhận.
- Mốc bắt đầu và khoảng chờ tương ứng.
- Nội dung kết luận, người có quyền quyết định.
- Phần khác đã hoặc còn đang được xem xét.
- Cách bổ sung hoặc đề nghị xem xét lại nếu có bất nhất.

Không đưa dữ liệu chẩn đoán nhạy cảm vào thông báo cho người chỉ có quyền xem trạng thái chung. Không mô tả “bạn chưa được bảo hiểm” khi thực tế chỉ một quyền lợi cho một sự kiện chưa đạt cổng.

### 12.3 Bảo lãnh viện phí không được gộp với quyết định cuối

Yêu cầu bảo lãnh, tài liệu tại điểm tiếp nhận và hồ sơ hoàn trả có thể ở các giai đoạn thông tin khác nhau. Cần nêu rõ kết quả là tạm tính, chấp thuận trong phạm vi nào hay quyết định cuối, thay vì lấy một nhãn bảo lãnh để sửa ngày hiệu lực hoặc bỏ qua điều kiện.

Không hướng dẫn người được bảo hiểm trì hoãn điều trị để “đủ chờ”. Quyết định chăm sóc y tế thuộc người bệnh và người có chuyên môn; hệ thống phải xử lý trung thực mốc thực tế.

## 13. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây áp dụng bộ giả lập SK-MH/2 và W-DATE/2, không phải quy tắc pháp lý chung.

| Mã | Given — dữ kiện | When — hành động | Then — kết quả quan sát |
|---|---|---|---|
| AC01 | POL-W120 hiệu lực 01/01, NTR bệnh chờ 30 ngày | Tra cứu ngày 15/01 | Hiệu lực vẫn đang có; NTR bệnh còn chờ, không đổi toàn hợp đồng sang chưa hiệu lực |
| AC02 | Mốc NTR là 31/01, sự kiện 30/01 lúc 23:59 | Đánh giá cổng chờ | Kết luận chưa vượt cổng cho sự kiện đó, lưu mốc và quy tắc |
| AC03 | Cùng quy tắc, sự kiện đúng 31/01 lúc 00:00 | Đánh giá cổng chờ | Vượt cổng chờ, không tự duyệt các điều kiện khác |
| AC04 | E02 bắt đầu điều trị 20/01, nhận đủ tài liệu 10/02 | Đánh giá hoặc gửi lại | Không lấy 10/02 làm mốc sự kiện để vượt chờ |
| AC05 | Tai nạn đã được xác nhận thuộc nhánh không áp dụng chờ | Đánh giá | Ghi không áp dụng chờ và tiếp tục các cổng khác, không ghi đã trả |
| AC06 | E04 ngày 20/05, cơ bản trưởng thành, phần tăng đủ chờ 31/05 | Đánh giá từng lớp | Cơ bản đạt, phần tăng chưa đạt, không chặn toàn bộ 300 triệu theo một nhãn |
| AC07 | Chỉ biết ngày gửi, thiếu mốc theo điều khoản | Chạy kiểm tra | Chưa đủ căn cứ, nêu đúng tài liệu cần làm rõ, không tự từ chối do chờ |
| AC08 | Cùng E04 gửi lại sau khi đã giữ 150 | Tiếp nhận lần gửi mới | Liên kết yêu cầu hiện hữu, không giữ thêm 150 |
| AC09 | Chứng cứ r4 đến trước khi ghi kết luận dựa r3 | Chốt | Không dùng kết quả r3 như đã đánh giá r4; giữ lịch sử và đánh giá tác động |
| AC10 | Sổ hạn mức đã đổi sau bước tính tiền | Ghi giữ | Kiểm tra lại số dư và quyền, không ghi vượt số còn khả dụng |
| AC11 | Có kết quả cổng chờ nhưng chưa duyệt chi phí và loại trừ | Mở bước thanh toán | Không tự tạo nghĩa vụ chi từ riêng kết quả cổng chờ |
| AC12 | Nguồn đã ghi giữ, phản hồi bị mất | Thử lại | Đối soát cùng ý định, dùng kết quả đã tồn tại, không tạo giữ trùng |
| AC13 | Quyền chuyển bị thu hồi trước khi bàn giao | Gửi kết quả | Không dùng quyền cũ để chuyển; bảo toàn kết luận và chuyển đúng tuyến có quyền |
| AC14 | Bộ nguồn dùng để tính đã có thành phần bị thay thế, hoặc quyền giữ đã bị thu hồi, dù ngày hiển thị và số dư không đổi | Ghi giữ E04 | Không ghi từ bản tính hoặc quyền cũ; lưu căn cứ đã dùng, đánh giá tác động hoặc chuyển đúng người có quyền trước lần chốt tiếp theo |

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Một cờ đang hiệu lực mở mọi quyền lợi | Bỏ qua chờ của quyền lợi mới | Tách hiệu lực, chờ và kết quả sự kiện |
| Dùng ngày nộp đủ hồ sơ làm ngày sự kiện | Làm sai kết luận khi bổ sung sau hạn chờ | Khóa mốc theo điều khoản và nguồn |
| Hết chờ hôm nay thì trả mọi hồ sơ cũ | Hồi tố quyền lợi không có căn cứ | Đánh giá theo sự kiện và phiên bản áp dụng |
| Một khoảng chờ cho cả gia đình | Người mới dùng lịch sử của người cũ | Gắn theo người và phần tham gia |
| Tăng hạn mức làm toàn bộ mức cũ chờ lại | Tước phần quyền lợi cũ trong ví dụ | Tách phần giữ nguyên và tăng thêm |
| Phần tăng đang chờ nhưng cứ dùng tổng mới | Chi vượt phần đủ điều kiện | Tính giới hạn từ phạm vi thực sự đủ điều kiện |
| Chưa rõ bệnh hay tai nạn thì chọn nhánh có lợi cho hệ thống | Kết luận thiếu căn cứ chuyên môn | Giữ chưa đủ dữ kiện, chuyển đúng tuyến |
| Không áp dụng chờ bị coi là không bảo hiểm | Chặn sai quyền lợi tai nạn | Phân biệt không áp dụng với không đạt |
| Qua chờ bị coi là chắc chắn được trả | Bỏ loại trừ, chi phí hợp lệ và giới hạn | Giữ các cổng đánh giá riêng |
| Tệp bổ sung tạo hồ sơ và giữ mới | Dùng hạn mức hai lần | Phân biệt lần gửi, sự kiện và ý định |
| Cùng số chứng nhận mới thì chờ lại | Làm sai liên tục hoặc cấp lại | Tách phiên bản tài liệu khỏi phạm vi bảo hiểm |
| Chờ kết thúc bị coi như tự xóa bệnh có sẵn hoặc loại trừ | Hứa quyền lợi sai nội dung | Đánh giá từng điều kiện theo nguồn riêng |
| Sửa kết luận bằng cách xóa ngày cũ | Không tái dựng được quyết định trước | Ghi bản sửa, tác động và thẩm quyền |
| Chốt bằng số dư hoặc quyền cũ | Vượt giới hạn hoặc chuyển trái phạm vi | Kiểm tra bộ căn cứ tại hành động cuối |
| Ngày hiển thị không đổi nên coi mọi nguồn không đổi | Dùng kết luận từ chứng cứ hoặc quy tắc đã bị thay thế | So từng phiên bản trong bộ nguồn; đánh giá tác động trước ghi |

## 15. Bài thực hành

Mỗi bài có đủ dữ kiện riêng. Đơn vị tiền là triệu đồng, ngày thuộc năm 2027 và không có thay đổi nào khác ngoài dữ kiện đã nêu.

### Bài 1 — Biên ngày và hai kiểu tra cứu

Hợp đồng A có hiệu lực 01/04/2027, 00:00. NTR bệnh có thời gian chờ 30 ngày theo quy ước khoảng đầu đóng, cuối mở, ngày lịch Asia/Ho_Chi_Minh. Mốc sự kiện là ngày giờ bắt đầu điều trị đã xác nhận.

- A1 bắt đầu điều trị 30/04, 23:59.
- A2 bắt đầu điều trị 01/05, 00:00.
- Cả hai được nộp ngày 10/05.
- Hợp đồng hiệu lực liên tục; chưa xét các cổng khác.

**Đầu ra:** xác định mốc vượt chờ; kết quả từng sự kiện; thông tin nào khác giữa màn hình tra cứu ngày 10/05 và quyết định cho A1.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Mốc vượt chờ là 01/05/2027, 00:00. Từ 01/04 đến mốc đó có 30 ngày lịch.

- A1 trước mốc nên chưa vượt cổng chờ.
- A2 đúng mốc nên vượt cổng, chưa đồng nghĩa được trả.
- Tra cứu ngày 10/05 có thể ghi quyền lợi đã qua chờ ở hiện tại; kết luận cho A1 vẫn căn cứ 30/04, không căn cứ ngày nộp 10/05.
- Không thay trạng thái hiệu lực của hợp đồng vì A1 chưa đạt.

</details>

### Bài 2 — Đủ tên người nhưng thiếu phân loại sự kiện

Hợp đồng B bảo hiểm cho Lan từ 01/07, hiệu lực liên tục. Quyền lợi X chờ 30 ngày nếu do bệnh; không áp dụng chờ nếu do tai nạn đúng định nghĩa. Quy ước riêng của bài: ngày lịch theo Asia/Ho_Chi_Minh, bắt đầu 01/07 lúc 00:00; khoảng chờ bao gồm mốc đầu và không bao gồm mốc bắt đầu cộng 30 ngày, nên đủ chờ từ 31/07 lúc 00:00.

Ngày 15/07, người đại diện hợp lệ nộp tài liệu cho một đợt điều trị ngày 12/07. Tài liệu ghi một tổn thương và có hai mô tả nguyên nhân chưa thống nhất. Chưa có người có quyền chuyên môn xác nhận thuộc bệnh hay tai nạn. Nguồn hiện có chỉ đủ xác nhận người, quyền lợi và ngày điều trị. Không có quyết định chi trả.

**Đầu ra:** ghi trạng thái hiệu lực, kết quả cổng chờ hiện có, yêu cầu làm rõ tối thiểu và một thông báo phù hợp. Không tự chẩn đoán hoặc gắn nhãn khai báo gian dối.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Hợp đồng và phần bảo hiểm cho Lan vẫn hiệu lực. Cổng chờ của sự kiện chưa đủ căn cứ vì phân loại có thể dẫn đến hai nhánh:

- Nếu được xác nhận thuộc bệnh theo định nghĩa áp dụng, 12/07 trước mốc 31/07 nên chưa vượt chờ.
- Nếu được xác nhận là tai nạn thuộc phạm vi không áp dụng chờ, đi tiếp các cổng khác.

Yêu cầu làm rõ nên nêu hai mô tả bất nhất, đúng đợt, nguồn bổ sung cần thiết và tuyến chuyên môn có quyền kết luận. Không đòi lại toàn bộ hồ sơ đã có chỉ để bắt đầu lại.

Thông báo mẫu: “Đã tiếp nhận hồ sơ của Lan. Cần làm rõ căn cứ phân loại nguyên nhân của đợt điều trị ngày 12/07 để áp dụng đúng điều kiện quyền lợi X; hiện chưa có quyết định chi trả.”

Không nói “hợp đồng chưa hiệu lực” hoặc “chắc chắn bị loại do chờ”.

</details>

### Bài 3 — Mức cơ bản đủ chờ, phần tăng chưa đủ

Hợp đồng C có:

- NTR bệnh cơ bản 100, bắt đầu 01/01, đã qua chờ.
- Phần tăng 50 có hiệu lực 01/05, chờ 30 ngày, đủ chờ từ 31/05.
- Hai phần thuộc cùng nhóm giới hạn; không trả hai lần cho cùng chi phí.
- Đợt E-C bắt đầu 12/05, được chuyên môn xác nhận độc lập và thuộc bệnh thông thường.
- Chi phí hợp lệ 90, khấu trừ 5 một lần cho đợt.
- Cơ bản đã trả 20, đang giữ 10 cho hồ sơ khác, không có điều chỉnh khác.
- E-C nộp 10/06, chưa có giữ hoặc trả cho E-C.
- Các cổng ngoài chờ và giới hạn đã đạt.

**Đầu ra:** tính số khả dụng, mức tối đa có thể đề nghị giữ trong ảnh chụp, giải thích phần chưa được đáp ứng và tác động của ngày nộp 10/06.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Chi phí sau khấu trừ là 90 − 5 = 85. Cơ bản còn 100 − 20 − 10 = 70.

E-C vượt cổng chờ cơ bản nhưng chưa vượt cổng phần tăng tại ngày 12/05. Mức tối đa đề nghị giữ từ ảnh chụp là min(85, 70) = 70. Phần tăng đóng góp 0 cho sự kiện này.

Đối chiếu 90 gồm khấu trừ 5, phần đề nghị giữ 70 và phần sau khấu trừ chưa được đáp ứng 15. Không nói cả 20 ngoài khoản giữ đều do chờ.

Nộp 10/06 không đổi mốc 12/05. Phần tăng đủ chờ 31/05 không tự hồi tố cho E-C. Khoản giữ 70 mới chỉ là đề nghị cho đến khi được duyệt và nguồn ghi nhận thành công; chưa có căn cứ ghi đã trả.

</details>

### Bài 4 — Khôi phục và bốn sự kiện ở ba khoảng

Hợp đồng D có dữ kiện giả lập riêng:

- Hiệu lực ban đầu 01/01; NTR bệnh đã qua chờ trước tháng 06.
- Có khoảng gián đoạn từ 01/07, 00:00 đến trước 01/08, 00:00.
- Quyết định khôi phục đã chấp thuận có hiệu lực 01/08, 00:00.
- Quy tắc D/3 quy định NTR bệnh chờ lại 30 ngày từ khôi phục, đủ chờ 31/08; tai nạn không áp dụng chờ khi phạm vi đang hiệu lực.
- D1 là bệnh, đợt bắt đầu 15/06.
- D2 là tai nạn ngày 15/07.
- D3 là bệnh, đợt bắt đầu 15/08.
- D4 là tai nạn ngày 10/08.
- Tất cả nộp 10/09, đúng thời hạn yêu cầu; mốc và phân loại đã được xác nhận. Chưa xét loại trừ hoặc số tiền.

**Đầu ra:** lập bảng bốn sự kiện, phân biệt lỗi hiệu lực với điều kiện chờ; nêu hai dữ kiện không được thay bằng ngày nộp 10/09.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

| Sự kiện | Hiệu lực tại mốc sự kiện | Cổng chờ và bước tiếp |
|---|---|---|
| D1, 15/06 | Có hiệu lực trước gián đoạn | Đã qua chờ cũ; đi tiếp đánh giá, không dùng chờ sau khôi phục để chặn |
| D2, 15/07 | Nằm trong khoảng gián đoạn đã cho | Không có căn cứ đi qua cổng hiệu lực của phạm vi này; “tai nạn không chờ” không bù hiệu lực thiếu |
| D3, 15/08 | Có hiệu lực sau khôi phục | Trong chờ NTR bệnh theo D/3, trước 31/08 |
| D4, 10/08 | Có hiệu lực sau khôi phục | Không áp dụng chờ tai nạn, đi tiếp các cổng khác |

Hai dữ kiện không được thay bằng ngày nộp là mốc sự kiện và mốc khôi phục được chấp thuận có hiệu lực. Lịch sử 01/07–01/08 cũng phải được giữ. Đây là quy tắc D/3 của bài, không suy ra mọi sản phẩm đều chờ lại giống vậy.

</details>

### Bài 5 — Thiết kế bàn giao khi hai hồ sơ cùng dùng hạn mức

Hợp đồng R bảo hiểm sức khỏe cho Hạnh, bên mua là Thu. CS-R chỉ được tiếp nhận; MED-R xác nhận nhóm/mốc; CLM-R được duyệt và giữ quyền lợi; PAY-R xử lý tiền sau bàn giao hợp lệ.

Dữ kiện giả lập:

- Cơ bản 200 có hiệu lực 01/04, chờ 30 ngày cho bệnh, đủ chờ 01/05.
- Phần tăng 100 cùng nhóm có hiệu lực 01/06, chờ 30 ngày, đủ chờ 01/07.
- R-B và R-C là hai đợt bệnh độc lập, đều bắt đầu 20/06, nhận hồ sơ 05/07.
- MED-R đã xác nhận người, nhóm và mốc; các cổng ngoài chờ và số dư đã đạt.
- Mức sau khấu trừ đã duyệt để xét số dư của R-B là 80, R-C là 70.
- Sổ MED-R/9 có đã trả 70 và đang giữ 40 cho hồ sơ A; chưa có giữ cho B hoặc C, không có điều chỉnh khác.
- Quy tắc hàng đợi giả lập ưu tiên B rồi C; mỗi lần ghi phải kiểm tra số dư và quyền còn hợp lệ.
- Hai hồ sơ đến gần nhau; không được coi mỗi bên đều sở hữu toàn bộ số dư tại cùng một ảnh chụp.

Bốn biến thể dưới đây độc lập, không cộng dồn:
- V1: B gửi lại sau khi nguồn xác nhận đã giữ B 80; chưa có giữ cho C.
- V2: trước khi chốt B, nguồn chứng cứ đổi từ E/2 sang E/3; chưa có đánh giá tác động, dù ngày hiển thị vẫn 20/06.
- V3: nguồn đã ghi giữ B 80 nhưng phản hồi đầu tiên bị mất; chưa rõ kết quả ở màn hình phía gửi.
- V4: quyền giữ của CLM-R bị thu hồi trước khi ghi B; bộ nguồn và số dư vẫn như ban đầu, chưa có giữ cho B hoặc C.

**Đầu ra:**

1. Tính cổng chờ từng lớp và số dư ban đầu.
2. Đề xuất phân bổ giữ B/C theo thứ tự đã cho, không gọi là đã thanh toán.
3. Lập bản bàn giao điền từ dữ kiện, đánh dấu rõ điều gì chưa có bằng chứng.
4. Lập bảng xử lý V1–V4 và bốn tiêu chí Given–When–Then, bao phủ gửi trùng, đổi căn cứ, mất phản hồi và thu hồi quyền.
5. Nêu vì sao không dùng ngày 05/07 để mở phần tăng cho sự kiện 20/06.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Cả B và C vượt chờ cơ bản nhưng chưa vượt chờ phần tăng tại 20/06. Việc nộp 05/07 sau mốc 01/07 không đổi kết luận đó.

Số khả dụng cơ bản: 200 − 70 − 40 = 90. Theo thứ tự giả lập:

- B có thể đề nghị giữ 80.
- C chỉ còn tối đa 10 từ cơ bản.
- Tổng phần đề nghị giữ thêm là 90, không phải 150.
- Kiểm tra: đã trả 70 + giữ A 40 + giữ B 80 + giữ C 10 = 200.
- C còn 60 chưa được đáp ứng từ phần cơ bản ở ảnh chụp sau B; không tự lấy phần tăng đang chờ để bù.

Bản bàn giao dự kiến có thể điền:

| Trường | Nội dung từ dữ kiện |
|---|---|
| Hợp đồng/người | R, Hạnh; Thu là bên mua |
| Sự kiện | B và C, hai đợt độc lập ngày 20/06 |
| Hiệu lực/chờ | Cơ bản đủ chờ từ 01/05; phần tăng đủ từ 01/07 nhưng chưa đạt cho hai sự kiện này |
| Căn cứ chuyên môn | MED-R đã xác nhận người, nhóm và mốc; mã bản kết luận chi tiết chưa được đề cho |
| Sổ đầu | MED-R/9: đã trả 70, giữ A 40 |
| Đề nghị | B 80 trước, C tối đa 10 sau kiểm tra và ghi B |
| Trạng thái | Đề nghị theo dữ kiện; bài chưa cho đủ xác nhận ghi của luồng cơ sở |
| Người chốt | CLM-R; CS-R không được tự ghi giữ |
| Bàn giao tiền | Chỉ sau ghi và chuyển đúng quyền; chưa có biên nhận PAY-R trong đề |
| Thanh toán | Chưa có bằng chứng đã trả B hoặc C |

Không tự tạo mã quyết định, mã giao dịch hoặc ACK rồi ghi như sự kiện đã xảy ra.

| Biến thể | Cách xử lý |
|---|---|
| V1 | Liên kết lần gửi với B đã có giữ 80; không giữ thêm. C vẫn được xét tối đa 10 nếu sổ không đổi |
| V2 | Không chốt từ E/2 như đã xét E/3. Giữ lịch sử, chuyển đánh giá tác động và tính lại nếu cần |
| V3 | Đối soát ý định B tại nguồn. Dùng kết quả giữ 80 đã tồn tại khi được xác nhận; không tạo giữ thứ hai vì thiếu phản hồi |
| V4 | Không ghi B bằng quyền CLM-R đã bị thu hồi; giữ bản đề nghị, chuyển đúng tuyến còn quyền. Chưa coi B đã giữ hoặc tự bỏ ưu tiên B để ghi C |

Bốn GWT mẫu:

1. **Given** B đã được nguồn ghi giữ 80 và lần gửi mới cùng ý định; **When** xử lý gửi lại; **Then** trả trạng thái liên quan B hiện hữu, không ghi thêm 80.
2. **Given** kết quả dựa E/2 nhưng E/3 chưa đánh giá đã đến trước chốt; **When** CLM-R yêu cầu ghi; **Then** không công bố đã chốt theo căn cứ mới, lưu nguyên kết quả cũ và mở đúng bước đánh giá tác động.
3. **Given** phản hồi ghi B bị mất; **When** xử lý thử lại; **Then** đối soát kết quả nguồn theo cùng ý định trước, không coi chưa thấy ACK là thất bại chắc chắn và không tạo giữ trùng.
4. **Given** quyền giữ của CLM-R đã bị thu hồi và chưa có giữ B/C; **When** CLM-R yêu cầu ghi B; **Then** không tạo giữ mới, lưu đề nghị và chuyển đúng người có quyền; không báo đã giữ hoặc đã thanh toán.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao một hợp đồng có hiệu lực vẫn có thể không chi cho một sự kiện thuộc khoảng chờ?
2. Ngày hồ sơ được bổ sung đầy đủ có thay ngày sự kiện dùng để xét chờ không?
3. “Không áp dụng chờ” khác “đã qua chờ” và “chưa đủ căn cứ” như thế nào?
4. Vì sao phần cơ bản và phần tăng thêm cần có kết quả riêng?
5. Có thể dùng một trường ngày kết thúc chờ cho mọi người và mọi quyền lợi không?
6. Qua chờ còn phải kiểm tra những gì trước khi trả tiền?
7. Một bản sửa chứng cứ đến trước chốt ảnh hưởng kết quả đã tính như thế nào?
8. Vì sao nhận lại cùng hồ sơ sau ngày hết chờ không được tự tạo yêu cầu mới và tiêu hạn mức lần hai?

<details>
<summary>Gợi ý tự đối chiếu câu hỏi</summary>

1. Hiệu lực xác định phạm vi tồn tại ở mốc liên quan; thời gian chờ là điều kiện riêng của quyền lợi hoặc lớp. Kết luận phải theo điều khoản, không theo nhãn chung.
2. Không tự thay. Bổ sung có thể cung cấp chứng cứ làm rõ hoặc sửa kết luận hợp lệ, nhưng ngày nhận tài liệu không tự là ngày sự kiện.
3. Không áp dụng có căn cứ cho nhánh miễn điều kiện đó; đã qua là vượt khoảng chờ áp dụng; chưa đủ căn cứ là còn thiếu quy tắc hoặc dữ kiện để kết luận.
4. Để không tước phần trưởng thành và không trả bằng phần tăng chưa đạt; vẫn giữ quan hệ với giới hạn chung.
5. Không khi người, thời điểm tham gia, quyền lợi hoặc lớp có quy tắc khác nhau. Tóm tắt màn hình không thay mô hình chi tiết.
6. Ít nhất cần kiểm tra hiệu lực đúng phạm vi, định nghĩa sự kiện, loại trừ, điều kiện khác, chi phí/số tiền đủ căn cứ, khấu trừ, giới hạn và số dư; rồi quyết định, đúng người nhận và thực hiện thanh toán.
7. Phải xem tác động theo thẩm quyền, không coi kết quả trên căn cứ cũ đã bao gồm bản mới. Giữ dấu vết và kiểm tra lại tại chốt.
8. Vì lần gửi không đồng nghĩa sự kiện hoặc ý định mới. Cần liên kết, đối soát giữ/trả đã có và giữ đúng mốc sự kiện.

</details>

## 17. Checklist nghiệm thu đặc tả

- [ ] Tách trạng thái xử lý, hiệu lực, thời gian chờ và thanh toán.
- [ ] Nhận diện đúng người được bảo hiểm và phần tham gia.
- [ ] Không lấy vai trò bên mua hoặc người thụ hưởng thay phạm vi được đánh giá.
- [ ] Có đúng phiên bản điều khoản và quy định chuyển tiếp.
- [ ] Mỗi quy tắc chờ có phạm vi quyền lợi và lớp áp dụng.
- [ ] Mốc khởi tính có loại sự kiện và nguồn xác nhận.
- [ ] Đơn vị thời gian, múi giờ, độ chính xác và biên được nêu rõ.
- [ ] Mốc sự kiện để so được xác định theo điều khoản.
- [ ] Không tự suy luận chẩn đoán hoặc phân loại y khoa.
- [ ] Phân biệt không áp dụng, đã qua, đang chờ và chưa đủ căn cứ.
- [ ] Tra cứu hiện tại không thay kết luận cho sự kiện quá khứ.
- [ ] Phần cơ bản và tăng thêm được xử lý riêng đúng phạm vi.
- [ ] Khôi phục, tái tục và đổi chương trình không dùng một mặc định chung.
- [ ] Bổ sung, gửi trùng, bản sửa và đợt mới có cách xử lý rõ.
- [ ] Đã qua chờ không tự vượt các điều kiện khác.
- [ ] Khấu trừ, giới hạn phụ và sổ dùng chung không bị cộng hoặc trừ trùng.
- [ ] Kiểm tra từng phiên bản nguồn, số dư và quyền tại mỗi hành động ghi hoặc chuyển; không chỉ so ngày hiển thị.
- [ ] Phân biệt ghi thất bại với mất phản hồi chưa rõ kết quả.
- [ ] Thông báo và quyền xem không làm lộ dữ liệu sức khỏe ngoài phạm vi.
- [ ] Bàn giao nêu đúng việc đã ghi, bên đã nhận và nghĩa vụ còn mở.

## 18. Tài liệu tham khảo và giới hạn sử dụng

1. [Luật Kinh doanh bảo hiểm — Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=217203&pageid=27160). Đã đối chiếu Điều 17–20 trong bản PDF chính thức: nội dung hợp đồng, bằng chứng giao kết, loại trừ, quyền và nghĩa vụ. Không dùng nguồn này để gán một thời gian chờ duy nhất cho mọi sản phẩm.
2. [Văn bản hợp nhất 44/2026/VBHN-TT-BTC ngày 29/09/2026, Bộ Tài chính — Cổng Chính phủ](https://chinhphu.vn/?docid=219708&pageid=27160). Đã đối chiếu trực quan khoản 2 Điều 12 ở các trang PDF 9–10 của tài liệu đính kèm. Dùng để xác định ràng buộc trong phạm vi quy định về hợp đồng bảo hiểm sức khỏe; triển khai thực tế cần kiểm tra hiệu lực văn bản và điều kiện chuyển tiếp.
3. [AIA Việt Nam — Quy tắc và Điều khoản Bảo hiểm Sức khỏe Bùng Gia Lực, V102025](https://www.aia.com.vn/content/dam/vn-wise/san-pham/suc-khoe/cham-soc-suc-khoe/bung-gia-luc/file-pdf/021025-Quy-tac-va-dieu-khoan-Bao-hiem-Suc-khoe-Bung-Gia-Luc.pdf#page=11). Đã đối chiếu Chương III Điều 6 tại trang in 10, trang PDF thứ 11, gồm các nhóm chờ và mốc tính theo phạm vi. Đây là ví dụ điều khoản có phiên bản của một sản phẩm, không phải bộ quy tắc SK-MH/2 trong bài.

Các nguồn được kiểm tra ngày 17/12/2026. Các ví dụ, phép tính, mã và luồng nghiệp vụ trong bài là nội dung học tập giả lập; khi xử lý hợp đồng thật phải đối chiếu đúng hồ sơ và điều khoản áp dụng, cùng kết luận của người có thẩm quyền.
