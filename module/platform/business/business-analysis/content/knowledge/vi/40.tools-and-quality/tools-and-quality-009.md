# Duy trì khả năng truy cập, tìm kiếm và tái sử dụng tri thức

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tổ chức tri thức BA để người có quyền tìm được đúng nội dung đang có hiệu lực.
- Phân biệt tài liệu gốc, bản sao, phiên bản lịch sử và mẫu có thể tái sử dụng.
- Thiết kế siêu dữ liệu, nhãn, liên kết và trách nhiệm bảo trì vừa đủ cho một kho tri thức.
- Đặt điều kiện kiểm tra trước khi mang quy tắc, mô hình hoặc tiêu chí nghiệm thu sang bối cảnh khác.
- Đo khả năng tìm thấy và tái sử dụng bằng nhiệm vụ thực tế thay vì chỉ đếm số tài liệu.

Trong phân tích nghiệp vụ, tri thức gồm cả điều đã được thống nhất và lý do dẫn tới điều đó: nhu cầu, thuật ngữ, quy trình BPMN, quy tắc DMN, yêu cầu, tiêu chí nghiệm thu, câu truy vấn đối soát, quyết định phân định hệ thống và kết quả sau thay đổi. Giữ được tệp chưa đủ. Người đến sau còn phải biết tệp nào đáng tin, áp dụng ở đâu và cần hỏi ai khi có thay đổi.

## 1. Ba câu hỏi khác nhau của một kho tri thức

| Khả năng | Câu hỏi cần trả lời | Ví dụ thất bại |
|---|---|---|
| Truy cập | Người có quyền có mở, đọc và sử dụng được nội dung không? | Liên kết trỏ vào tài khoản cá nhân đã ngừng hoạt động; sơ đồ chỉ có ảnh mờ |
| Tìm kiếm | Người đó có tìm ra đúng nội dung trong thời gian chấp nhận được không? | Có sáu tài liệu tên “Quy trình cuối”, kết quả không hiển thị trạng thái |
| Tái sử dụng | Người đó có dùng lại đúng phần, đúng điều kiện và còn kiểm chứng được nguồn không? | Sao chép bảng quyết định sang dự án khác nhưng bỏ mất điều kiện đầu vào |

Ba khả năng này liên quan nhưng không thay thế nhau. Một thư mục mở cho toàn công ty vẫn có thể khó tìm. Một kết quả đứng đầu vẫn có thể là bản nháp. Một mẫu đẹp vẫn có thể chứa quy tắc không còn phù hợp.

**Truy cập không đồng nghĩa với công khai.** Mục tiêu là đúng người truy cập đúng mức. Một tài liệu bị giới hạn hợp lý vì có thông tin nhạy cảm không phải là lỗi chất lượng của kho.

Ngoài quyền mở tệp, cần kiểm tra khả năng đọc: văn bản có thể chọn và tìm kiếm, tiêu đề rõ, bảng có tên cột, đường liên kết có nhãn có nghĩa, sơ đồ có phần diễn giải tương đương. Không dùng màu sắc làm dấu hiệu duy nhất cho trạng thái “đã duyệt” hay “hết hiệu lực”.

## 2. Chọn đơn vị tri thức đủ nhỏ để dùng lại

Một hồ sơ dự án có thể chứa hàng trăm trang. Khi mọi thứ bị gói trong một tệp lớn, người đọc khó dẫn chiếu chính xác và khó biết phần nào đã đổi. Ngược lại, tách mỗi câu thành một trang cũng làm mất bối cảnh.

Đơn vị tri thức nên tương ứng với một câu hỏi hoặc một quyết định có thể quản lý độc lập, chẳng hạn:

- Một thuật ngữ và phạm vi nghĩa của nó.
- Một quy tắc nghiệp vụ có mã riêng.
- Một mô hình quy trình cùng mục tiêu, điểm bắt đầu và điểm kết thúc.
- Một quyết định kiến trúc nghiệp vụ: hệ thống nào chịu trách nhiệm cho dữ liệu nào và vì sao.
- Một mẫu tiêu chí nghiệm thu hoặc một truy vấn đối soát có hợp đồng dữ liệu rõ ràng.
- Một bài học sau thay đổi, kèm bằng chứng và giới hạn của kết luận.

Một gói tái sử dụng tốt thường có ba lớp:

1. **Nội dung:** quy tắc, mô hình, mẫu hoặc cách làm.
2. **Điều kiện áp dụng:** đơn vị, đối tượng, thời điểm, dữ liệu đầu vào và ngoại lệ.
3. **Bằng chứng:** nguồn thống nhất, người duyệt, ví dụ kiểm thử, kết quả đo hoặc liên kết tới hồ sơ quyết định.

Ví dụ, chỉ lưu câu “Giám đốc duyệt từ 20 triệu đồng” sẽ mất điều kiện phiếu phải hợp lệ và đủ chứng từ. Đơn vị tri thức phù hợp hơn là toàn bộ quyết định xử lý đề nghị chi, gồm thứ tự kiểm tra và các đầu ra của từng nhánh.

## 3. Tạo một điểm tham chiếu chính thức

### 3.1. Bản chính và bản chụp phục vụ hai mục đích

**Bản chính thức** là điểm tham chiếu để biết nội dung đang được quản lý và trạng thái hiện tại. Nó có mã ổn định, người chịu trách nhiệm và địa chỉ dễ tìm.

**Bản chụp phiên bản** là nội dung cố định tại một mốc, dùng cho kiểm toán, nghiệm thu hoặc tái hiện một quyết định cũ. Bản chụp cần giữ được, nhưng không được khiến người đọc nhầm nó là quy tắc hiện hành.

Có thể đặt liên kết “bản hiện hành” và liên kết “phiên bản 1.0” riêng biệt. Khi lập biên bản nghiệm thu, dẫn phiên bản đã dùng. Khi hướng dẫn vận hành hiện tại, dẫn điểm tham chiếu hiện hành và ghi rõ ngày kiểm tra.

Đừng để một tệp có thể thay đổi âm thầm trở thành bằng chứng duy nhất cho một quyết định đã chốt.

### 3.2. Tránh nhiều nơi cùng có quyền tuyên bố là bản chính

Mỗi đơn vị tri thức cần một nơi được chỉ định là nguồn quản lý chính. Nơi đó có thể là wiki, kho tài liệu hoặc kho mã, tùy tổ chức. Điều quan trọng là thỏa thuận rõ, không phải tên công cụ.

Các nơi khác nên dẫn liên kết hoặc hiển thị nội dung đồng bộ có dấu nguồn. Nếu bắt buộc xuất PDF hay gửi bản sao, thêm:

- Mã nội dung và phiên bản.
- Ngày xuất.
- Liên kết về nguồn quản lý chính.
- Cảnh báo bản xuất có thể không còn là bản hiện hành.

Không giải quyết trùng lặp bằng cách xóa ngay mọi bản cũ. Trước hết xác định bản nào được duyệt, bản nào đang được tham chiếu và bản nào phải giữ làm bằng chứng lịch sử.

## 4. Siêu dữ liệu tối thiểu để tìm và đánh giá

Siêu dữ liệu là thông tin mô tả nội dung. Nó giúp người đọc đánh giá kết quả trước khi mở tài liệu và giúp người bảo trì lọc nội dung cần xử lý.

| Trường | Tác dụng | Ví dụ |
|---|---|---|
| Mã ổn định | Dẫn chiếu không phụ thuộc tên tệp | RN-CHI-01 |
| Tiêu đề theo câu hỏi nghiệp vụ | Giúp nhận ra nội dung | Xử lý và phân cấp duyệt đề nghị chi |
| Loại nội dung | Phân biệt quy tắc, quy trình, mẫu, quyết định | Quy tắc nghiệp vụ |
| Phạm vi | Tránh áp dụng sai đơn vị hoặc sản phẩm | Đề nghị chi trong tình huống giả lập của bài |
| Chủ sở hữu | Chịu trách nhiệm về tính đúng và việc cập nhật | Đại diện nghiệp vụ tài chính |
| Người bảo trì | Chỉnh tài liệu, liên kết, nhãn theo phân công | BA phụ trách quy trình chi |
| Trạng thái | Phân biệt nháp, hiệu lực và lịch sử | Có hiệu lực |
| Phiên bản, ngày hiệu lực | Xác định nội dung áp dụng tại một mốc | 1.0; ngày hiệu lực theo hồ sơ giả lập |
| Lần rà soát gần nhất, hạn rà soát | Nhận ra tài liệu cần kiểm tra lại | Theo lịch đã thống nhất |
| Từ khóa và tên gọi khác | Hỗ trợ cách hỏi khác nhau | đề nghị chi, phiếu chi, cấp duyệt |
| Liên kết nguồn và quan hệ | Truy ngược lý do, tìm hiện vật liên quan | Quyết định phê duyệt, BPMN, DMN, UAT |
| Phân loại truy cập | Giữ nội dung trong đúng nhóm được phép | Nội bộ; chứng từ ở khu vực hạn chế |

Chủ sở hữu nội dung không nhất thiết là người có quyền quản trị công cụ. BA có thể bảo trì tài liệu, nhưng không tự sửa ngưỡng duyệt chỉ vì sửa được trang.

Đừng tạo hàng chục trường bắt buộc ngay từ đầu. Chọn các trường phục vụ quyết định thực tế: tìm ở đâu, tin bản nào, hỏi ai và dùng được trong phạm vi nào. Trường không ai dùng thường nhanh chóng bị bỏ trống hoặc điền đối phó.

### 4.1. Trạng thái phải có nghĩa rõ

Có thể dùng vòng đời đơn giản:

```text
Nháp → Chờ xác nhận → Có hiệu lực → Được thay thế → Lưu trữ
```

Thêm “Ngừng áp dụng” nếu nội dung bị rút mà không có bản thay thế. Mỗi trạng thái cần quy định ai được chuyển và bằng chứng cần có.

“Đến hạn rà soát” nên là một cờ cảnh báo riêng. Nó không tự động có nghĩa là quy tắc hết hiệu lực, trừ khi tổ chức đã quy định như vậy. Ngược lại, một tài liệu mới được chỉnh lỗi chính tả cũng không mặc nhiên đã được nghiệp vụ rà soát lại.

Khi có bản thay thế, bản cũ cần hiển thị rõ:

> Tài liệu này chỉ dùng cho tham chiếu lịch sử. Bản hiện hành: [mã và liên kết bản thay thế].

Giữ cảnh báo ở nơi dễ thấy, không chỉ ở cuối tài liệu.

## 5. Thiết kế cách tìm phù hợp với cách người dùng hỏi

### 5.1. Kết hợp cây thư mục, nhãn và liên kết

Ba cách này hỗ trợ những hành vi khác nhau:

- **Cây thư mục hoặc danh mục:** dùng khi người đọc biết mình đang làm việc với quy trình nào.
- **Tìm kiếm và bộ lọc:** dùng khi người đọc biết một cụm từ hoặc cần lọc theo loại, trạng thái, phạm vi.
- **Liên kết theo quan hệ:** dùng khi người đọc đang ở một yêu cầu và muốn sang quy tắc, mô hình hoặc kiểm thử liên quan.

Một cấu trúc có thể bắt đầu từ lĩnh vực nghiệp vụ, sau đó tới năng lực hoặc quy trình. Loại hiện vật, hệ thống và trạng thái nên được hỗ trợ bằng siêu dữ liệu để không phải tạo nhiều bản sao ở nhiều thư mục.

Ví dụ, quy tắc duyệt chi có thể được tìm từ danh mục “Tài chính → Đề nghị chi”, từ bộ lọc “Quy tắc nghiệp vụ → Có hiệu lực” và từ mô hình BPMN của quy trình. Cả ba đường đều trỏ về cùng mã RN-CHI-01.

### 5.2. Quản lý thuật ngữ và từ đồng nghĩa

Người dùng có thể hỏi “ai duyệt 20 triệu”, “phân quyền phê duyệt” hoặc “cấp ký phiếu chi”. Nếu tiêu đề chỉ là “RN-CHI-01”, việc tìm kiếm sẽ phụ thuộc vào trí nhớ của người cũ.

Một danh mục thuật ngữ nên ghi:

- Thuật ngữ được dùng chính thức.
- Cách gọi khác trong cùng phạm vi.
- Định nghĩa và ví dụ.
- Các từ gần nghĩa nhưng không được gộp.

Không gộp “đề nghị chi” với “hoàn tiền khách hàng” chỉ vì cùng liên quan đến tiền. Hai nghiệp vụ có thể có vòng đời, kiểm soát và người chịu trách nhiệm khác nhau.

Với nội dung tiếng Việt, kiểm thử các truy vấn thực tế có dấu, không dấu, viết tắt và diễn đạt tự nhiên nếu công cụ hỗ trợ. Không mặc định bộ tìm kiếm đã xử lý tốt mọi biến thể. Có thể ghi tên gọi khác trong siêu dữ liệu thay vì nhồi từ khóa vào nội dung.

### 5.3. Kết quả tìm kiếm cần giúp chọn đúng bản

Một kết quả có ích nên hiển thị được tiêu đề, trạng thái, phạm vi và phiên bản hoặc ngày hiệu lực. Nội dung hiện hành nên dễ nhận ra; bản lịch sử vẫn có thể tìm được khi người dùng chủ động cần lịch sử.

Không dùng “sửa gần nhất” làm tiêu chí duy nhất. Một bản sao vừa tải lên có thể mới hơn bản chính về thời gian tệp nhưng không mới hơn về quyết định nghiệp vụ.

Quyền truy cập phải áp dụng cả ở kết quả tìm kiếm, đoạn trích, bản xem trước và tệp đính kèm. Giấu nút mở tệp nhưng vẫn hiện nội dung chứng từ trong đoạn trích là chưa bảo vệ được thông tin.

## 6. Duy trì khả năng truy cập mà không mở rộng quyền tùy tiện

Những lỗi thường gặp gồm liên kết tới máy cá nhân, tệp do một người duy nhất sở hữu, quyền thừa kế sai, tệp đính kèm thiếu quyền và bản xuất không đọc được.

BA nên phối hợp với người quản trị để xác định:

1. Nhóm vai trò nào cần đọc, sửa hoặc phê duyệt từng loại tri thức.
2. Nội dung nào có thể công bố rộng trong nội bộ.
3. Chứng từ, dữ liệu cá nhân hoặc hồ sơ nhà cung cấp nào phải để ở khu vực hạn chế.
4. Cách bàn giao khi chủ sở hữu đổi vai trò hoặc rời nhóm.
5. Cách xin quyền hợp lệ và nơi báo liên kết hỏng.

Có thể tách quy tắc dùng chung khỏi bằng chứng nhạy cảm. Trang quy tắc giải thích cách xử lý và dẫn tới hồ sơ được kiểm soát quyền; người không có quyền xem hồ sơ vẫn đọc được phần nghiệp vụ cần thiết nếu đã được phép.

Khi tạo ví dụ tái sử dụng, dùng dữ liệu giả lập hoặc bản đã được phép loại bỏ thông tin nhận diện. Đổi tên tệp không đủ để loại bỏ dữ liệu nhạy cảm nằm trong nội dung, bình luận, lịch sử hoặc tệp đính kèm.

Đừng cấp quyền rộng hơn chỉ để cải thiện tỷ lệ “mở được”. Một kết quả tốt có thể là: người dùng thấy thông báo phù hợp, biết cách xin quyền, và nhận được bản tóm tắt an toàn phục vụ công việc.

## 7. Tái sử dụng có kiểm soát

### 7.1. Phân biệt bốn mức dùng lại

| Mức | Ví dụ | Cần kiểm tra |
|---|---|---|
| Dùng lại cấu trúc | Mẫu ghi quyết định, mẫu tiêu chí nghiệm thu | Trường nào không phù hợp, dữ liệu mẫu nào cần bỏ |
| Dùng lại cách tiếp cận | Cách khảo sát, cách phân tích chênh lệch | Bối cảnh, đối tượng và mục tiêu có tương đương không |
| Dùng lại nội dung nghiệp vụ | Quy tắc, thuật ngữ, luồng xử lý | Phạm vi, thẩm quyền, hiệu lực, ngoại lệ |
| Dùng lại hiện vật thực thi hoặc kiểm chứng | Bảng DMN, truy vấn SQL, bộ kiểm thử | Hợp đồng dữ liệu, ngữ nghĩa, phiên bản công cụ, kết quả mong đợi |

Mức càng gần quyết định vận hành thì càng cần xác nhận điều kiện. Sao chép một truy vấn SQL chạy được không chứng minh nó đang đối soát đúng nghiệp vụ. Phải biết mức chi tiết của dòng dữ liệu, khóa, múi giờ, trạng thái được tính và cách xử lý bản ghi trùng.

Bài Fit-Gap so sánh phương án CRM có thể cho mượn cấu trúc phân tích. Nó không tự động cung cấp kết quả lựa chọn nhà cung cấp. Các hồ sơ nhà cung cấp độc lập vẫn phải được kiểm tra đủ điều kiện trước khi chấm điểm.

### 7.2. Cổng kiểm tra trước khi dùng lại

Trước khi đưa một đơn vị tri thức vào sản phẩm hoặc hồ sơ mới, trả lời:

1. **Đúng nguồn?** Có mã, chủ sở hữu, trạng thái và phiên bản kiểm chứng được không?
2. **Đúng phạm vi?** Đơn vị, loại giao dịch, hệ thống và thời gian áp dụng có khớp không?
3. **Đủ ngữ nghĩa?** Có đầu vào, thứ tự kiểm tra, ngoại lệ và đầu ra không?
4. **Được phép?** Có quyền sử dụng nội dung và bằng chứng trong phạm vi đích không?
5. **Đã kiểm chứng tại nơi dùng?** Ví dụ biên, tiêu chí nghiệm thu và người xác nhận đã được xác định chưa?
6. **Có thể bảo trì?** Ai sẽ nhận thông báo thay đổi và hiện vật nào bị ảnh hưởng?

Nếu chỉ dùng lại bố cục, ghi rõ đó là mẫu cấu trúc, không phải chính sách đã được duyệt. Nếu thay đổi ngưỡng, đối tượng hoặc ngoại lệ, cần ghi quyết định mới; không để việc sao chép trở thành cách tự phê duyệt.

## 8. Ví dụ xuyên suốt: tri thức về duyệt đề nghị chi

Toàn bộ dữ liệu trong ví dụ này là giả lập. Đây là quy tắc của tình huống học tập, không phải quy định áp dụng cho mọi tổ chức.

### 8.1. Nội dung cần được giữ nguyên nghĩa

Đơn vị tri thức **RN-CHI-01: Xử lý và phân cấp duyệt đề nghị chi** phải nêu đầy đủ:

1. Kiểm tra số tiền là **số nguyên dương**.
2. Nếu không hợp lệ, trả kết quả lỗi số tiền; chưa chọn cấp duyệt.
3. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung; chưa chọn cấp duyệt.
4. Chỉ khi số tiền hợp lệ và đủ chứng từ mới phân cấp:
   - Dưới 20.000.000 đồng: trưởng bộ phận.
   - Từ 20.000.000 đồng: giám đốc.

Một biểu diễn văn bản có thể dùng kèm BPMN và DMN:

```text
Kiểm tra số tiền
├─ Không phải số nguyên dương → Lỗi số tiền
└─ Là số nguyên dương
   ├─ Thiếu chứng từ → Trả bổ sung
   └─ Đủ chứng từ
      ├─ Số tiền < 20.000.000 → Trưởng bộ phận
      └─ Số tiền ≥ 20.000.000 → Giám đốc
```

Đây là cách tóm tắt logic để người đọc kiểm tra nghĩa, không thay thế việc quản lý phiên bản của mô hình chính thức.

Một trang chỉ chứa hai hàng ngưỡng duyệt sẽ không đủ để tái sử dụng. Người đọc có thể phân cấp một phiếu thiếu chứng từ hoặc bỏ qua bước kiểm tra số tiền.

### 8.2. Những ví dụ biên phải đi cùng quy tắc

| Số tiền đầu vào | Chứng từ | Kết quả mong đợi |
|---:|---|---|
| 0 | Đủ | Lỗi số tiền; không chọn cấp |
| -1 | Thiếu | Lỗi số tiền trước; không chọn cấp |
| 1,5 đồng | Đủ | Lỗi số tiền vì không phải số nguyên |
| 19.999.999 đồng | Thiếu | Trả bổ sung; không chọn cấp |
| 19.999.999 đồng | Đủ | Trưởng bộ phận |
| 20.000.000 đồng | Thiếu | Trả bổ sung; không chọn cấp |
| 20.000.000 đồng | Đủ | Giám đốc |
| 20.000.001 đồng | Đủ | Giám đốc |

Trong bảng, dấu chấm phân cách hàng nghìn; “1,5 đồng” là số một phẩy năm. Nếu hệ thống nhận chuỗi văn bản hoặc nhiều loại tiền tệ, quy tắc phân tích định dạng và tiền tệ phải được đặc tả riêng, không tự suy ra từ bảng này.

### 8.3. Liên kết đủ để đánh giá ảnh hưởng

Có thể quản lý quan hệ bằng một bảng nhỏ:

| Từ | Quan hệ | Đến | Ý nghĩa |
|---|---|---|---|
| BPMN-CHI-01 | Tham chiếu quy tắc | RN-CHI-01 | Luồng phải có nhánh lỗi và trả bổ sung trước phân cấp |
| DMN-CHI-01 | Diễn đạt quyết định | RN-CHI-01 | Bảng quyết định phải giữ thứ tự và điều kiện |
| AC-CHI-01 | Kiểm chứng | RN-CHI-01 phiên bản được chốt | Tiêu chí nghiệm thu bao phủ các ví dụ biên |
| MET-CHI-01 | Đo kết quả vận hành | Luồng giao duyệt chi | Định nghĩa thời gian chờ và tỷ lệ sai cấp |

Khi RN-CHI-01 đổi, danh sách quan hệ giúp xác định mô hình, yêu cầu, kiểm thử và phép đo cần đánh giá lại. Không chỉ sửa trang quy tắc rồi coi mọi nơi đã đồng bộ.

### 8.4. Lưu cả định nghĩa phép đo

Để so sánh sau thay đổi, trang MET-CHI-01 cần định nghĩa rõ, chẳng hạn:

- **Thời gian chờ duyệt:** từ lúc một lần giao duyệt được ghi nhận cho phiếu hợp lệ, đủ chứng từ đến lúc cấp duyệt đó ghi nhận quyết định. Trong định nghĩa này, không tính khoảng bổ sung chứng từ trước khi giao duyệt.
- **Tỷ lệ sai cấp:** số lần giao duyệt cho phiếu hợp lệ, đủ chứng từ có cấp thực tế khác cấp theo RN-CHI-01, chia cho tổng số lần giao duyệt trong cùng phạm vi và kỳ đo.
- Mỗi lần giao có mã riêng. Nếu phiếu bị chuyển lại, phải quy định cách tính từng lần; không trộn số lần giao với số phiếu duy nhất.
- Lần giao chưa có quyết định được báo riêng khi đo thời gian chờ; không coi thời gian của nó bằng 0.
- Phiếu không hợp lệ hoặc thiếu chứng từ mà vẫn bị giao duyệt là lỗi kiểm soát đầu vào, cần báo riêng; không âm thầm loại khỏi mọi báo cáo.

Đây là định nghĩa đo của ví dụ. Một tổ chức có thể cần thêm thời gian từ lần nộp đầu đến kết thúc, nhưng phải đặt tên và cách tính riêng. Dùng cùng tên cho hai khoảng thời gian sẽ khiến việc so sánh mất ý nghĩa.

## 9. Bảo trì theo sự kiện, không chỉ theo lịch

Lịch rà soát giúp tránh bỏ quên, nhưng thay đổi nghiệp vụ có thể xảy ra trước hạn. Những sự kiện cần kích hoạt xem xét gồm:

- Quy định nội bộ, trách nhiệm hoặc quyền phê duyệt thay đổi.
- Một hệ thống thay đổi dữ liệu, trạng thái hoặc điểm tích hợp.
- Nghiệm thu phát hiện điều kiện bị thiếu trong mô hình hay quy tắc.
- Một sự cố cho thấy hướng dẫn hiện tại gây hiểu nhầm.
- Chủ sở hữu chuyển vai trò.
- Kết quả tìm kiếm liên tục dẫn người dùng tới bản sai.

Một quy trình bảo trì gọn:

1. Ghi nhận đề nghị thay đổi và lý do.
2. Xác định nội dung cùng các hiện vật phụ thuộc.
3. Đánh giá ảnh hưởng và xác nhận người có thẩm quyền.
4. Tạo phiên bản mới, cập nhật nội dung và ví dụ kiểm chứng.
5. Ghi thời điểm áp dụng, quan hệ thay thế và thông báo cho nhóm bị ảnh hưởng.
6. Kiểm tra lại đường tìm, liên kết, quyền truy cập và bản hiển thị hiện hành.

Lưu nhật ký thay đổi có ý nghĩa nghiệp vụ: “bổ sung điều kiện chứng từ trước phân cấp” có ích hơn “update lần 4”. Sửa lỗi trình bày có thể ghi riêng để không làm người dùng tưởng có thay đổi chính sách.

## 10. Đo chất lượng bằng công việc người dùng hoàn thành

Không thể kết luận kho tốt chỉ vì có nhiều lượt xem. Lượt xem cao có thể do người dùng phải mở nhiều tệp mà vẫn chưa tìm được câu trả lời.

| Chỉ số | Cách tính hoặc quan sát | Lưu ý |
|---|---|---|
| Tỷ lệ tìm đúng | Nhiệm vụ tìm được nội dung đúng, đúng phiên bản / tổng nhiệm vụ hợp lệ | Xác định đáp án trước, không tính “mở được một tệp” là thành công |
| Thời gian tìm | Từ khi nhận câu hỏi đến khi xác định được nguồn và câu trả lời | Báo cả thất bại hoặc hết giờ |
| Tỷ lệ liên kết lỗi | Liên kết không tới được đích mong đợi / số liên kết được kiểm tra | Tách liên kết hỏng khỏi quyền bị giới hạn đúng |
| Độ phủ chủ sở hữu | Nội dung cần quản trị có chủ sở hữu đang hoạt động / tổng nội dung trong phạm vi | Tên một người đã rời nhóm không đủ |
| Tỷ lệ tái sử dụng phù hợp | Lần dùng lại đáp ứng các điều kiện đã định / tổng lần dùng lại được kiểm tra | Cần xem kết quả, không chỉ đếm lượt sao chép |

Lấy mẫu từ người mới, người vận hành và BA; dùng câu hỏi họ thực sự đặt. Ghi cả cách diễn đạt và nơi họ bắt đầu tìm. Một câu hỏi thất bại có thể do thiếu nội dung, từ khóa chưa hợp, quyền sai hoặc người dùng chọn nhầm phiên bản. Các nguyên nhân đòi hỏi cách sửa khác nhau.

Đặt ngưỡng cải thiện theo mức nền và rủi ro của tổ chức. Không có một tỷ lệ chung bảo đảm kho tri thức tốt cho mọi nhóm.

### Ví dụ đọc số liệu

Một đợt thử gồm 8 nhiệm vụ tìm kiếm mà người tham gia đều có quyền thực hiện:

- 6 nhiệm vụ thành công, thời gian lần lượt: 40, 70, 90, 110, 140 và 170 giây.
- 2 nhiệm vụ không tìm đúng trong giới hạn 180 giây.

Tỷ lệ thành công là 6/8 = 75%. Trung vị thời gian **trong 6 nhiệm vụ thành công** là (90 + 110)/2 = 100 giây. Không được báo đơn lẻ “trung vị 100 giây” rồi giấu hai nhiệm vụ thất bại.

Nếu đợt sau đổi câu hỏi hoặc chỉ chọn người dùng thành thạo, chưa thể quy cải thiện cho thiết kế kho. Nên giữ bộ nhiệm vụ so sánh hoặc công bố rõ thay đổi trong cách đo.

## 11. Bài thực hành: sửa một kho tri thức nhỏ

### 11.1. Đề bài

Bạn là BA mới tiếp quản quy trình đề nghị chi trong tình huống giả lập ở mục 8. Chủ sở hữu nghiệp vụ xác nhận RN-CHI-01 phiên bản 1.0 đang có hiệu lực, với toàn bộ quy tắc đã nêu trong bài.

Kho có sáu mục sau. Không cần công cụ thật để làm bài; có thể lập bảng xử lý.

| Mã mục | Nội dung và tình trạng hiện tại |
|---|---|
| K01 | Trang RN-CHI-01 v1.0 trong kho chung; đã được xác nhận có hiệu lực, có chủ sở hữu; tiêu đề tìm kiếm hiện chỉ là “RN-CHI-01” |
| K02 | Tệp “Quy trình chi final2.docx” trong thư mục cá nhân; chưa rõ người duyệt, ngày hiệu lực và quan hệ với K01 |
| K03 | BPMN-CHI-01 đã được xác nhận dùng cho quy trình hiện tại; người đọc phải tự tìm quy tắc vì chưa có liên kết tới K01 |
| K04 | Bộ tiêu chí nghiệm thu chi; chỉ ghi “theo quy tắc hiện hành”, không ghi phiên bản đã dùng khi nghiệm thu |
| K05 | Bộ chứng từ giả lập dùng cho đào tạo, được đánh dấu hạn chế cho nhóm tài chính; hệ thống tìm kiếm lại hiện toàn bộ nội dung trong đoạn trích cho BA ngoài nhóm |
| K06 | Mẫu ghi quyết định cho mọi dự án; trong phần ví dụ còn câu “trưởng bộ phận duyệt dưới 20 triệu đồng”, không có nhãn dữ liệu minh họa |

Có ba yêu cầu tra cứu:

1. “Phiếu đúng 20 triệu, đủ chứng từ, ai duyệt?”
2. “Số tiền âm và thiếu chứng từ thì xử lý bước nào trước?”
3. “Tôi muốn dùng mẫu ghi quyết định cho một quy trình khác. Có được mang luôn ngưỡng duyệt không?”

Và một yêu cầu truy cập: BA ngoài nhóm tài chính muốn xem K05 để viết hướng dẫn chung. Người này chưa được cấp quyền xem chứng từ.

**Nhiệm vụ:**

- Chỉ định điểm tham chiếu chính thức và cách xử lý từng mục K01–K06.
- Viết tối thiểu sáu trường siêu dữ liệu cho K01, gồm cả phạm vi và chủ sở hữu.
- Trả lời ba câu hỏi, dẫn đúng đơn vị tri thức và nêu điều kiện áp dụng.
- Đề xuất cách hỗ trợ yêu cầu xem K05 mà không tự mở rộng quyền.
- Thiết kế bốn nhiệm vụ kiểm tra lại kho, có kết quả mong đợi; ít nhất một nhiệm vụ về tìm kiếm, một về phiên bản, một về quyền và một về tái sử dụng.

Không sửa nội dung chưa rõ thẩm quyền để làm cho kho “trông nhất quán”. Ghi việc cần xác minh và người cần xác nhận.

### 11.2. Tự đối chiếu

Một phương án đạt yêu cầu cần thể hiện các điểm sau:

- **K01:** giữ làm nguồn quản lý chính; đổi tiêu đề hiển thị thành tên có nghĩa, giữ mã ổn định; bổ sung từ khóa, phạm vi, trạng thái, phiên bản, chủ sở hữu và liên kết liên quan.
- **K02:** đánh dấu chưa xác minh, không giới thiệu là bản hiện hành; đối chiếu với người có trách nhiệm trước khi hợp nhất hay lưu trữ. Không xóa nếu chưa biết nó có phải bằng chứng lịch sử không.
- **K03:** thêm quan hệ tới RN-CHI-01 và kiểm tra cách người dùng đi từ quy trình sang quy tắc.
- **K04:** xác minh phiên bản thực tế đã dùng khi nghiệm thu từ hồ sơ liên quan. Chưa đủ bằng chứng thì ghi rõ chưa xác định, không tự điền v1.0 chỉ vì v1.0 đang hiện hành.
- **K05:** xử lý rò rỉ qua chỉ mục hoặc đoạn trích theo phân quyền; kiểm tra cả bản xem trước và tệp đính kèm. BA có thể đề nghị quyền qua quy trình hợp lệ hoặc dùng một ví dụ tổng hợp đã được phép, không mặc nhiên được xem bản hạn chế.
- **K06:** tách ví dụ khỏi phần cấu trúc mẫu; ghi rõ phạm vi minh họa hoặc thay bằng chỗ trống cần xác nhận. Người dùng có thể mang cấu trúc, không tự mang ngưỡng sang quy trình khác.

Ba câu trả lời nghiệp vụ:

1. Theo RN-CHI-01 v1.0 của tình huống, phiếu 20.000.000 đồng hợp lệ, đủ chứng từ thuộc giám đốc.
2. Kiểm tra số tiền trước. Số tiền âm không hợp lệ nên trả lỗi số tiền; chưa chọn cấp duyệt.
3. Có thể dùng lại cấu trúc mẫu sau khi bỏ dữ liệu không phù hợp. Ngưỡng duyệt của quy trình đích phải được chủ sở hữu có thẩm quyền xác nhận.

Ví dụ bốn nhiệm vụ kiểm tra:

| Loại | Nhiệm vụ | Kết quả mong đợi |
|---|---|---|
| Tìm kiếm | Tìm “ai duyệt 20 triệu” | Nhận ra K01 là bản có hiệu lực và trả lời đúng điều kiện |
| Phiên bản | Từ K04 xác định quy tắc dùng tại lần nghiệm thu | Tới được phiên bản có bằng chứng; nếu chưa xác minh thì thấy cảnh báo rõ |
| Quyền | Tài khoản BA ngoài nhóm tìm K05 | Không thấy nội dung hạn chế trong kết quả, đoạn trích hay xem trước; có đường xin quyền phù hợp |
| Tái sử dụng | Lấy K06 cho quy trình khác | Giữ cấu trúc, không mang ngưỡng duyệt chưa được xác nhận |

Bài làm tốt không chỉ liệt kê thao tác dọn tệp. Nó giải thích tác dụng của từng thao tác đối với việc tìm đúng, tin đúng và dùng đúng.

## 12. Checklist dùng trong công việc

Trước khi bàn giao hoặc kết thúc một thay đổi, kiểm tra:

- Người mới có thể tìm nội dung bằng câu hỏi nghiệp vụ, không cần nhớ mã không?
- Có một điểm tham chiếu chính thức và dấu hiệu rõ cho bản lịch sử không?
- Chủ sở hữu, phạm vi, trạng thái và phiên bản có đủ để đánh giá mức tin cậy không?
- Quyền có được giữ đúng ở kết quả tìm kiếm, bản xem trước và tệp đính kèm không?
- Nội dung có thể đọc được mà không phụ thuộc vào ảnh hoặc màu sắc không?
- Có quan hệ từ nhu cầu, quy tắc, mô hình tới tiêu chí nghiệm thu và phép đo cần thiết không?
- Mẫu tái sử dụng đã tách cấu trúc khỏi dữ kiện riêng của dự án chưa?
- Có lịch hoặc sự kiện kích hoạt rà soát và người xử lý khi nội dung thay đổi không?
- Đã thử bằng nhiệm vụ thực tế, ghi nhận cả thất bại và giới hạn quyền hợp lệ chưa?

Tri thức BA có giá trị khi giúp người tiếp theo ra quyết định đúng mà không phải dựng lại toàn bộ lịch sử dự án. Một kho bền vững cần nội dung có ngữ cảnh, đường tìm rõ ràng và trách nhiệm cập nhật cụ thể.
