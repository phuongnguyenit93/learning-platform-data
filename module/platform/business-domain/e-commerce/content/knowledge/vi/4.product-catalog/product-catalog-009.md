# Xác định dữ liệu còn phải tra cứu sau khi sản phẩm ngừng kinh doanh

> Trọng tâm là giữ đủ căn cứ để tiếp tục thực hiện và giải thích giao dịch đã phát sinh, ngay cả khi sản phẩm không còn được bán. Nguyên tắc cốt lõi: ngừng nhận giao dịch mới không có nghĩa là xóa dấu vết giá, biến thể, cam kết giao, lượng đã nhận hay quyền hậu mãi của từng dòng đơn.

## Mục tiêu học tập

- Phân biệt trạng thái bán của sản phẩm với khả năng tra cứu lịch sử, trạng thái thực hiện đơn và tình trạng của hàng còn trong kho.
- Xác định dữ liệu phải giữ theo từng câu hỏi nghiệp vụ: đã bán gì, theo điều kiện nào, đã giữ hoặc giao bao nhiêu và còn phải hoàn bao nhiêu.
- Thiết kế trải nghiệm tra cứu sản phẩm đã ngừng kinh doanh mà không mở lại khả năng đặt mua hoặc làm lộ dữ liệu của người khác.
- Viết tiêu chí nghiệm thu cho giỏ cũ, đơn chưa giao, trả một phần và yêu cầu gửi lại sau thời điểm ngừng bán.
- Đối soát một hồ sơ hậu mãi bằng dữ liệu đã chốt thay vì lấy giá, mô tả hoặc chính sách hiện tại của danh mục.

## 1. Ngừng kinh doanh là đóng khả năng nào?

Trong bài học, **ngừng kinh doanh** nghĩa là cửa hàng đã quyết định không tiếp nhận giao dịch mua mới cho phạm vi hàng được chỉ định. Phạm vi có thể là cả sản phẩm, một biến thể, một chào bán của một nhà bán hoặc một kênh bán. Đây không phải tên gọi chung cho mọi trường hợp ẩn khỏi tìm kiếm, tạm hết tồn hoặc thu hồi hàng.

Ví dụ, Bình giữ nhiệt P có hai màu. Cửa hàng dừng bán màu xanh nhưng vẫn bán màu trắng. Không thể chỉ lưu một cờ ở sản phẩm cha rồi suy rằng mọi biến thể đều không còn được mua. Tương tự, nhà bán A dừng chào bán của mình trên sàn không có nghĩa nhà bán B phải dừng chào bán cùng mẫu hàng.

### 1.1. Tách các chiều trạng thái

| Chiều cần quyết định | Câu hỏi phải trả lời | Ví dụ kết quả độc lập |
|---|---|---|
| Khả năng nhận mua mới | Chào bán này còn được chốt thành giao dịch mới không? | Không nhận mới từ thời điểm dừng |
| Hiển thị công khai | Khách còn tìm thấy trang hoặc thấy thông tin nào? | Trang cũ hiện thông báo ngừng bán, không có nút mua |
| Thực hiện cam kết cũ | Đơn đã được chấp nhận còn phải giao gì? | Hai chiếc đã cam kết vẫn đang chuẩn bị giao |
| Tài nguyên hàng hóa | Hàng ở đâu, đã giữ cho ai, có được phân bổ không? | Một chiếc dành cho đơn cũ; một chiếc trả về đang cách ly |
| Tra cứu và hậu mãi | Ai được đọc hồ sơ, gửi yêu cầu hay nhận kết quả? | Chủ thể có quyền vẫn xem đơn và theo dõi hoàn |
| Hiệu lực điều kiện lịch sử | Điều kiện nào áp dụng cho đơn đã chốt? | Giá và ưu đãi của lần mua, không phải giá trang hiện tại |

Các chiều này có liên hệ nhưng không thay thế nhau. Số tồn lớn hơn không tự làm chào bán được mở lại. Một dòng đã giao xong không làm nghĩa vụ hoàn đang xử lý biến mất. Một trang sản phẩm vẫn truy cập được không chứng minh khách được đặt thêm hàng.

### 1.2. Không gộp những tình huống khác bản chất

- **Tạm hết hàng:** có thể tiếp tục hiển thị để chờ bổ sung, đặt trước hoặc thông báo có hàng theo chính sách. Không mặc nhiên là ngừng kinh doanh vĩnh viễn.
- **Ẩn khỏi một kênh:** chỉ thay đổi khả năng khám phá hoặc bán tại kênh đó; cần xác định tác động đến kênh khác.
- **Đổi tên hoặc thay mẫu:** có thể tạo sản phẩm mới hoặc cập nhật nội dung, nhưng không được làm đơn cũ trông như đã mua mẫu mới.
- **Ngừng một chào bán:** phải bảo toàn bên bán, giá, cam kết và phạm vi hậu mãi của chào bán đã được khách chấp nhận.
- **Thu hồi hoặc hạn chế vì lý do chất lượng:** có luồng xử lý riêng đối với hàng đã bán và khách liên quan. Không được dùng nhãn “ngừng bán” để bỏ qua công việc đó.

BA cần lấy quyết định cụ thể từ chủ sở hữu nghiệp vụ, không suy từ chữ “archived”, “inactive” hoặc màu xám trên giao diện của một công cụ.

## 2. Bắt đầu bằng câu hỏi tra cứu và người cần câu trả lời

Không nên lập yêu cầu bằng câu “giữ lại mọi dữ liệu sản phẩm để phòng khi cần”. Câu đó vừa khó kiểm chứng, vừa dễ giữ dư thông tin không liên quan. Một yêu cầu tốt nêu rõ **ai cần tra cứu, để quyết định việc gì, trong giao dịch nào và phải thấy bằng chứng nào**.

| Người hoặc bộ phận | Câu hỏi thực tế sau khi ngừng bán | Phạm vi dữ liệu cần thấy |
|---|---|---|
| Khách có quyền xem đơn | Tôi đã mua đúng màu, dung tích và số lượng nào? | Bản mô tả đã chốt của dòng, không lộ đơn khác |
| Nhân viên chăm sóc khách | Khách có được trả chiếc này, còn bao nhiêu chiếc chưa yêu cầu trả? | Điều kiện giao dịch, phần lượng và hồ sơ hậu mãi liên quan |
| Kho thực hiện đơn | Hàng đang giữ thuộc biến thể nào, có phải tiếp tục giao không? | Mã hàng, quy cách, nguồn phân bổ và cam kết của đơn được giao xử lý |
| Người duyệt trả hàng | Hàng nhận lại có trùng mặt hàng đã bán không? | Thuộc tính nhận diện, bằng chứng giao và phần lượng được phép xét |
| Bộ phận thanh toán | Hoàn khoản nào, qua giao dịch nào, còn hạn mức nghiệp vụ bao nhiêu? | Phân bổ tiền của dòng, nghĩa vụ hoàn, giao dịch thu và kết quả hoàn |
| Quản trị danh mục | Việc dừng có đúng phạm vi, thời điểm và kênh đã phê duyệt không? | Quyết định dừng, phạm vi áp dụng và lịch sử thay đổi |
| Người đối soát | Tổng hàng, tiền và hồ sơ đang mở còn khớp không? | Liên kết định danh giữa các lớp, không chỉ một bảng danh mục hiện tại |

Quyền đọc công khai và quyền đọc giao dịch phải tách biệt. Một người có liên kết trang sản phẩm cũ có thể được xem thông số chung; người đó không vì thế được thấy tên người mua, địa chỉ giao hoặc số tiền của mọi đơn từng chứa sản phẩm.

### 2.1. Tách câu hỏi đã xảy ra và câu hỏi hiện tại

“Khách đã mua hàng gì?” là câu hỏi lịch sử. “Cửa hàng còn có thể bán gì?” là câu hỏi hiện tại. “Có thể dùng mẫu mới thay mẫu cũ không?” là một quyết định thay thế cam kết, không phải phép tra cứu tự động.

Ví dụ, mã P-XANH từng chỉ bình 500 ml nhưng nội dung hiện tại đã được chuyển sang bình 600 ml. Đơn cũ không được đổi sang 600 ml chỉ vì màn hình lấy mô tả trực tiếp theo mã hiện tại. Nếu hai mẫu khác nhau về bản chất bán, phải có định danh và dấu hiệu phiên bản đủ rõ để không nhập nhằng lịch sử.

## 3. Bộ dữ liệu tối thiểu để một dòng đơn vẫn giải thích được

Dữ liệu danh mục hiện tại hỗ trợ quản trị sản phẩm đang tồn tại. Dữ liệu giao dịch đã chốt giải thích điều khách đã đồng ý mua. Hai lớp có thể tham chiếu nhau nhưng không nên phụ thuộc hoàn toàn vào việc trang danh mục còn hoạt động.

### 3.1. Lớp nhận diện hàng đã bán

| Dữ liệu | Vì sao cần sau khi ngừng bán? | Cách hiểu sai cần tránh |
|---|---|---|
| ID sản phẩm, biến thể và chào bán đã chọn | Nối đúng hàng và bên bán trong lịch sử | Dùng tên hiển thị làm khóa duy nhất |
| Tên và thuộc tính nhận diện tại lúc chốt | Khách, kho và hậu mãi hiểu đúng hàng đã mua | Lấy mô tả mới rồi coi đó là nội dung đơn cũ |
| Mã hàng nội bộ và mã của nhà bán khi cần đối chiếu | Nhận diện nguồn thực hiện, tránh trả nhầm hàng | Dùng cùng một mã cho hai mặt hàng khác nhau qua thời gian mà không có dấu phân biệt |
| Đơn vị bán, quy cách và hệ số thành phần | Tính đúng lượng giao, lượng trả của chiếc, hộp hoặc bộ | Một hộp hai chiếc bị coi là một chiếc khi hoàn |
| Hình hoặc tài liệu nhận diện phù hợp | Giúp đối chiếu mẫu, màu, cấu hình khi tên gần giống | Một ảnh quảng cáo mới thay toàn bộ bằng chứng của mẫu cũ |
| Thành phần của gói tại thời điểm bán, nếu có | Biết phần nào thuộc gói và căn cứ xét hậu mãi | Gói hiện tại đổi thành phần làm đơn cũ đổi theo |

Không nhất thiết sao chép toàn bộ hệ thống danh mục vào từng dòng đơn. BA cần chỉ ra những trường nào phải là bản chốt độc lập, trường nào có thể tham chiếu đến phiên bản bất biến và khi tham chiếu không còn truy cập được thì hành vi phải ra sao. Yêu cầu nghiệp vụ là **khả năng khôi phục đúng ý nghĩa đã chốt**, không phải bắt mọi hệ thống dùng cùng một kỹ thuật lưu trữ.

### 3.2. Lớp giá và quyền lợi đã hình thành

Cần đủ căn cứ tính và giải thích:

1. Số lượng, đơn vị và đơn giá đã được khách chấp nhận.
2. Khoản giảm riêng, khoản giảm toàn giỏ phân bổ, quy tắc làm tròn và tiền thực trả theo dòng hoặc phần lượng cần hậu mãi.
3. Phí giao, phí dịch vụ hay thành phần tiền khác có phạm vi riêng; khoản nào được hoàn trong từng nhánh chính sách.
4. Điều kiện ưu đãi đã thỏa mãn tại điểm chốt: phạm vi sản phẩm, chủ thể đủ điều kiện, nguồn tài trợ nếu cần đối soát và chính sách khi trả một phần.
5. Quy tắc trả, đổi, bảo hành hoặc hỗ trợ mà giao dịch đã chấp nhận, cùng các thay đổi hợp lệ sau đó có căn cứ và lịch sử.
6. Kết quả chấp thuận ngoại lệ cho đúng hồ sơ, không dùng ngoại lệ của một khách làm chính sách cho mọi đơn.

Sản phẩm ra khỏi bộ sưu tập ưu đãi hôm nay không tự xóa khoản giảm khách đã được hưởng hôm trước. Ngược lại, một sản phẩm từng được giảm không khiến giao dịch mới ở trang cũ vẫn được áp ưu đãi khi cửa hàng đã ngừng nhận bán.

### 3.3. Lớp hàng, tiền và việc còn mở

Để không chỉ biết “đã bán”, cần truy ra được:

- Lượng đã đặt, đã được chấp nhận, đang giữ, đã giao, đã hủy, đã yêu cầu trả, đã chấp nhận trả và đã nhận hàng trả. Mỗi lượng có ý nghĩa riêng, không sửa lượng đặt gốc để che các phát sinh.
- Phần giữ hoặc phân bổ theo nguồn hàng và phạm vi đơn. Khi cùng SKU ở nhiều kho, phải nối được đúng phần thực hiện, không chỉ tổng số lượng toàn hệ thống.
- Mã giao dịch thu, khoản đã thu thành công, khoản đang xác minh và các nghĩa vụ hoàn liên quan.
- Phần tiền đã hoàn thành, đang được dành cho yêu cầu hoàn đã chấp nhận và còn có thể xét mới theo căn cứ của dòng.
- Mã yêu cầu nghiệp vụ và liên kết chống xử lý lặp để nhận ra lần gửi lại của một giao dịch cũ.
- Hồ sơ tranh chấp, giao thiếu, sửa cam kết hoặc hậu mãi chưa kết thúc; chủ sở hữu xử lý, trạng thái và điều kiện đóng.

Không cần biến bài này thành thiết kế sổ kế toán hay cổng thanh toán. Trọng tâm là đặt ra khả năng tra cứu đủ để người xử lý không khởi tạo khoản hoàn thứ hai chỉ vì dòng danh mục đã ngừng kinh doanh hoặc khách gửi yêu cầu qua một kênh khác.

## 4. Tổ chức liên kết và thời điểm để tra cứu không bị sai

### 4.1. Định danh phải sống lâu hơn nút mua

Một chuỗi tra cứu tối thiểu có dạng:

```mermaid
flowchart TD
    A["Yêu cầu tra cứu được xác thực quyền"] --> B["Dòng đơn và phần lượng liên quan"]
    B --> C["Bản chốt mặt hàng và chào bán"]
    C --> D["Phiên bản thông tin hàng đã mua"]
    B --> E["Giá, ưu đãi phân bổ và điều kiện đã chốt"]
    B --> F["Lượng giữ, giao, hủy và trả"]
    B --> G["Giao dịch thu và nghĩa vụ hoàn"]
    F --> H["Hồ sơ hậu mãi đang mở"]
    G --> H
    D --> I["Giải thích đúng hàng dù đã ngừng bán"]
    E --> J["Đối soát quyền lợi của đúng phần lượng"]
    H --> J
    I --> K["Hiển thị kết quả theo quyền và mục đích"]
    J --> K
```

Chuỗi trên không yêu cầu một khách phải thấy toàn bộ cấu trúc nội bộ. Người dùng cần kết quả rõ; người vận hành cần đủ liên kết theo trách nhiệm. Một định danh không tồn tại ở giao diện công khai vẫn có thể cần thiết để giải quyết đơn cũ.

**Không tái sử dụng định danh** của mặt hàng cũ cho mặt hàng khác chỉ để tận dụng trang, mã kho hoặc lượng truy cập. Nếu cửa hàng có quy trình tái dùng mã hiển thị, hệ thống vẫn phải có định danh bất biến và thời điểm đủ để phân biệt hai đối tượng. Nếu không, dữ liệu “cùng mã” có thể làm sai cả nhận hàng trả lẫn số tiền được hoàn.

### 4.2. Mỗi mốc có phạm vi hiệu lực

Với một quyết định ngừng bán, cần biết ít nhất:

| Mốc | Điều phải làm rõ |
|---|---|
| Quyết định được phê duyệt | Ai có thẩm quyền và phạm vi nào được dừng? |
| Ngừng tiếp nhận giao dịch mới có hiệu lực | Chặn ở đâu, dùng thời điểm nào, xử lý yêu cầu đang đi qua điểm chốt ra sao? |
| Ẩn hoặc thay nội dung trang | Có thể đến trước hoặc sau mốc dừng nhận mới; không dùng thời điểm trang đổi để suy ngược trạng thái đơn |
| Sự kiện giao, trả hoặc hoàn xảy ra | Gắn với giao dịch gốc, không phụ thuộc ngày ngừng bán |
| Hệ thống nhận thông tin | Có thể muộn hơn thời điểm nghiệp vụ; không tự ghi lùi lịch sử theo thứ tự đến tin |

Ví dụ, trang ngừng bán đã hiện lúc 10:00 nhưng một thông báo thanh toán của đơn được chấp nhận lúc 09:55 đến lúc 10:02. Phải xử lý theo đơn và giao dịch gốc. Không bỏ thông báo vì “sản phẩm không còn hoạt động”, cũng không tạo đơn mới ở 10:02 chỉ để nhận khoản tiền đó.

### 4.3. Quy tắc cho giỏ cũ và yêu cầu gửi lại

Có ba tình huống cần phân biệt:

- **Giỏ chưa được chấp nhận:** khách quay lại sau mốc dừng bán phải nhận kết quả hết khả năng đặt theo chính sách. Không lấy giá cũ và giỏ còn lưu làm bằng chứng được mua.
- **Yêu cầu đang xử lý hoặc chưa rõ kết quả:** tra kết quả theo mã gốc trước khi quyết định. Không gán thất bại chỉ vì khách nhận phản hồi sau mốc dừng.
- **Đơn đã được chấp nhận:** tiếp tục thực hiện hoặc xử lý thay đổi cam kết theo quy trình của đơn, không tự vô hiệu hóa chỉ vì danh mục đã đóng bán.

Thời điểm nào được tính là chấp nhận và các yêu cầu cạnh tranh mốc dừng được xử lý theo thứ tự nào phải được mô tả rõ. Một ca kiểm thử chỉ so giờ trên máy khách không chứng minh điều kiện này; cần căn cứ từ kết quả nghiệp vụ được hệ thống có thẩm quyền xác nhận.

## 5. Thiết kế trải nghiệm tra cứu và quản trị dữ liệu

### 5.1. Trang công khai cũ cần nói đúng, không cần bán tiếp

Một thiết kế có thể giữ trang thông tin với thông báo “Sản phẩm đã ngừng kinh doanh” và bỏ chức năng thêm giỏ. Thiết kế khác có thể không công khai trang cũ nhưng vẫn cho người có quyền xem bản chốt trong đơn. Hai phương án đều cần đáp ứng câu hỏi của giao dịch cũ; không mặc định rằng mọi sản phẩm phải được lưu công khai mãi mãi.

Trên trang đơn, thông tin nên cho thấy rõ:

- Đây là hàng và biến thể của lần mua nào.
- Chào bán hiện không nhận mua mới; điều này không thay thế kết quả xử lý của đơn.
- Tiến độ giao, trả và hoàn của đúng dòng, không chỉ liên kết sang một trang danh mục không còn tồn tại.
- Kênh gửi yêu cầu và trạng thái theo dõi nếu hậu mãi còn áp dụng theo căn cứ của giao dịch.
- Sản phẩm thay thế, nếu hiển thị, là lựa chọn mới chứ không phải hàng khách đã mua. Không tự đổi dòng cũ khi khách chưa chấp nhận.

Không để nút “Mua lại” âm thầm khôi phục chào bán đã dừng. Nếu khách chọn một sản phẩm thay thế, đó là hành vi tạo giỏ hoặc giao dịch mới theo giá và điều kiện hiện tại.

### 5.2. Tra cứu vận hành cần theo câu hỏi, không chỉ theo trạng thái bán

Nhân viên hậu mãi có thể tìm qua mã đơn, mã hồ sơ, mã hàng cũ hoặc thuộc tính nhận diện. Bộ lọc mặc định “chỉ sản phẩm đang bán” không được làm các dòng của đơn cũ biến mất khỏi kết quả xử lý được phân quyền.

Màn hình kho phải thể hiện phần giữ dành cho đơn cũ khác với lượng sẵn để bán mới. Khi khách trả hàng, quyết định nhập vào vị trí nào và có được phân bổ tiếp không là kết quả kiểm nhận và chính sách, không phải hệ quả tự động của việc hoàn tiền.

Một chiếc bình ngừng bán trả về còn tốt có thể cần nằm trong kho chờ quyết định sử dụng. Dù vật lý còn một chiếc, hệ thống không được tự mở nút mua nếu chào bán vẫn đóng. Ngược lại, nếu đã có quyết định mở lại bán, cần quy trình có thẩm quyền và kiểm tra điều kiện mới, không nhờ một sự kiện nhận trả tự bật trạng thái.

### 5.3. Phân loại dữ liệu giữ lại theo mục đích và quyền

BA cần bàn giao một ma trận, không ấn định tùy ý “lưu tất cả trong N năm”. Khoảng thời gian lưu, các nghĩa vụ liên quan và quy trình xử lý yêu cầu dữ liệu phải được người phụ trách phù hợp xác nhận theo bối cảnh cụ thể. Bài học không đưa ra thời hạn pháp lý dùng chung.

| Nhóm dữ liệu | Mục đích còn hiệu lực | Ai cần truy cập? | Điểm cần chốt trong chính sách |
|---|---|---|---|
| Thông tin nhận diện mặt hàng đã mua | Hiểu lịch sử và kiểm nhận hậu mãi | Khách của đơn và nhân sự có trách nhiệm | Bản chốt hoặc phiên bản tham chiếu nào được bảo toàn? |
| Tiền và điều kiện giao dịch | Đối soát và xử lý phần quyền lợi còn lại | Người có quyền tài chính/hậu mãi tương ứng | Căn cứ, thời gian và mức chi tiết cần giữ |
| Dữ liệu cá nhân của người mua/người nhận | Thực hiện việc còn hợp lệ của giao dịch | Đúng phạm vi được phân công | Trường nào còn cần, trường nào có thể hạn chế hoặc xử lý theo chính sách? |
| Nhật ký thay đổi và xử lý lặp | Giải thích quyết định, không thực hiện trùng | Người điều tra/đối soát được cấp quyền | Không lộ dữ liệu nhạy cảm không cần thiết trong log |
| Hình ảnh hoặc tệp hỗ trợ sản phẩm | Nhận diện cấu hình hoặc hướng dẫn đã giao | Theo nhu cầu đọc và quyền của tài liệu | Tệp có còn truy cập được, có chứa nội dung hạn chế hay không? |
| Hồ sơ còn tranh chấp hoặc hậu mãi mở | Không bỏ sót việc đang xử lý | Chủ sở hữu và người tiếp quản được phân quyền | Điều kiện đóng, trách nhiệm và cách tiếp tục khi nội dung đã lưu trữ |

**Lưu trữ** không đồng nghĩa với **cho mọi người đọc**. Một bản sao lưu kỹ thuật cũng không chứng minh nhân viên có thể tra cứu và giải quyết yêu cầu trong công việc thường ngày. Cần kiểm thử đúng luồng tra cứu đã cam kết, không chỉ báo “có backup”.

## 6. Ví dụ hoàn chỉnh: bình ngừng bán nhưng đơn và khoản hoàn vẫn còn sống

Các dữ kiện dưới đây là giả định học tập, dùng để bàn giao quy tắc và kiểm thử. Không cộng dồn các nhánh ngoại lệ với luồng chính.

### 6.1. Bối cảnh và chính sách đã chốt

Cửa hàng Mộc bán:

| Dòng | Mặt hàng | Quy cách | Lượng mua | Đơn giá | Tiền trước giảm |
|---|---|---|---:|---:|---:|
| L1 | Bình P, xanh, 500 ml; chào bán OA-PX | Chiếc | 2 | 300.000 | 600.000 |
| L2 | Túi Q, đen; chào bán OA-QD | Chiếc | 1 | 400.000 | 400.000 |

Chính sách và trạng thái đầu vào:

- L1 được giảm riêng 10% tiền hàng; L2 không có giảm riêng.
- Mã toàn giỏ giảm 94.000 đồng, phân bổ theo tỷ lệ tiền hàng sau giảm riêng. Cả hai dòng đều đủ điều kiện; phí giao không nằm trong nền tính giảm.
- Phí giao toàn đơn là 30.000 đồng. Nhánh trả một bình không hoàn phí giao ban đầu và không tính lại ưu đãi của hàng khách giữ lại.
- Hai bình trong L1 có điều kiện giá giống nhau, nên tiền sau phân bổ được chia đều theo chiếc.
- Đơn O-420 đã được hệ thống chấp nhận trước mốc dừng bán, giữ đủ 2 bình và 1 túi; khoản thu thành công là một giao dịch duy nhất PAY-420.
- Sau khi nhận đủ hàng, khách được chấp nhận trả 1 bình. Chính sách trong ca này cho phép hoàn đúng tiền hàng thực trả của chiếc đó; không có khoản thu hồi hay phí khác.
- Khi hiệu lực ngừng kinh doanh đến, cửa hàng chặn yêu cầu mua mới cho toàn bộ chào bán OA-PX. Các đơn đã chấp nhận vẫn phải được thực hiện. Giỏ chưa được chấp nhận không được chuyển thành đơn mới chứa OA-PX sau mốc dừng.
- Hàng nhận lại được kiểm nhận riêng. Trong ca này, bình trả về được đặt ở khu cách ly, không bổ sung khả dụng cho bán mới.

### 6.2. Bản tính phải còn tra cứu được

| Thành phần | L1: hai bình | L2: một túi | Toàn đơn |
|---|---:|---:|---:|
| Tiền trước giảm | 600.000 | 400.000 | 1.000.000 |
| Giảm riêng | 60.000 | 0 | 60.000 |
| Sau giảm riêng | 540.000 | 400.000 | 940.000 |
| Mã toàn giỏ phân bổ | 54.000 | 40.000 | 94.000 |
| Tiền hàng thực trả | 486.000 | 360.000 | 846.000 |
| Phí giao riêng | Không dùng để chia tiền hàng hoàn | Không dùng để chia tiền hàng hoàn | 30.000 |
| **Tổng đã thu** | | | **876.000** |

Một bình có tiền hàng thực trả là `486.000 / 2 = 243.000 đồng`. Khi trả một bình được chấp nhận, nghĩa vụ hoàn của ca này là **243.000 đồng**, không phải giá niêm yết 300.000 đồng và không phải một nửa tổng tiền của L1 cộng thêm một nửa phí giao toàn đơn.

### 6.3. Nhật ký đầu-cuối cần bàn giao

| Mốc | Kết quả và bằng chứng | Dữ liệu còn phải đọc được |
|---|---|---|
| Khách xác nhận giỏ | Chọn đúng P xanh 500 ml và Q đen, chấp nhận tổng 876.000 | Bản tính, biến thể, đơn vị và chính sách của lần chốt |
| O-420 được chấp nhận | Giữ 2 bình từ nguồn đã định và 1 túi, gắn REQ-420 | Dòng đơn, lượng giữ và mã chống xử lý lặp |
| PAY-420 thành công | Thu đúng 876.000 một lần | Khoản thu liên kết O-420, không suy trạng thái từ trang quay lại |
| OA-PX ngừng nhận mua mới | Trang hiện ngừng kinh doanh; không tạo thêm đơn mới chứa chào bán này | Quyết định dừng, phạm vi và thời điểm hiệu lực; O-420 không bị xóa |
| Kho giao và khách nhận đủ | L1 nhận 2/2 bình, L2 nhận 1/1 túi | Mặt hàng cũ, nguồn giao và bằng chứng phần lượng |
| Khách tạo R-420 cho 1 bình | Xác minh quyền và số lượng đủ điều kiện; chấp nhận 1 bình | Căn cứ đơn cũ, phân bổ giảm và hồ sơ đang mở |
| Kho nhận trả | Nhận 1 bình đúng P xanh 500 ml, đưa khu cách ly | Quy cách đã bán và kết quả kiểm nhận; không dùng mô tả mẫu mới |
| Tạo RF-420 | Dành đúng 243.000 cho nghĩa vụ hoàn đã duyệt; kết quả đang xử lý | PAY-420, R-420, mã hoàn, số tiền đang dành và trạng thái chưa cuối |
| Tin RF-420 thành công đến | Ghi đã hoàn 243.000 một lần | Bằng chứng hoàn và lịch sử xử lý thông báo lặp |
| Khách tra lại sau ngừng bán | Thấy đã mua 2 bình, đã trả 1, đã hoàn 243.000; túi không đổi | Bản chốt dòng và tiến độ hậu mãi, không phụ thuộc nút mua hiện tại |

### 6.4. Đối soát hai thời điểm không được trộn

| Chỉ tiêu | Sau khi RF-420 được gửi, chưa có kết quả cuối | Sau khi RF-420 thành công |
|---|---:|---:|
| Đã thu thành công | 876.000 | 876.000 |
| Đã hoàn thành công | 0 | 243.000 |
| Khoản hoàn đang xử lý | 243.000 | 0 |
| Thu ròng theo tiền đã hoàn thành | 876.000 | 633.000 |
| L1 đã giao trong lịch sử | 2 chiếc | 2 chiếc |
| L1 đã nhận trả | 1 chiếc | 1 chiếc |
| L1 khách còn giữ | 1 chiếc | 1 chiếc |

Đối chiếu cuối luồng: `243.000 tiền bình còn giữ + 360.000 tiền túi + 30.000 phí giao = 633.000 đồng`. Phép đối chiếu này không biến thời điểm “đã duyệt” thành “đã nhận tiền hoàn”.

Nếu khách gửi lại R-420 khi RF-420 đang xử lý, hệ thống trả tiến độ của hồ sơ cũ, không tạo nghĩa vụ hoàn khác cho cùng chiếc. Nếu có yêu cầu mới cho bình còn lại, phải xét phần lượng và quyền còn lại theo chính sách, không chặn mọi yêu cầu mới chỉ vì L1 từng có một khoản hoàn.

### 6.5. Bộ dữ liệu đầu ra và lý do thiết kế

1. **Bản chốt mặt hàng L1:** giữ P xanh 500 ml, đơn vị chiếc và OA-PX. Nếu cửa hàng bán mẫu P xanh 600 ml sau này, mẫu mới không thay đổi hàng đã bán trong O-420.
2. **Bản chốt tiền theo dòng:** giữ 60.000 giảm riêng và 54.000 mã giỏ của L1 để giải thích mức hoàn 243.000 cho từng bình. Chỉ giữ tổng giảm 154.000 toàn đơn là chưa đủ.
3. **Liên kết lượng và hậu mãi:** R-420 gắn đúng 1 trong 2 bình của L1, không phải toàn đơn. Phần lượng đã dành cho yêu cầu đang xử lý phải được tính khi xét yêu cầu mới.
4. **Liên kết nghĩa vụ và kết quả tiền:** RF-420 gắn PAY-420 và R-420, phân biệt tiền được duyệt với tiền đã hoàn. Thông báo lặp không làm tăng số tiền hoàn.
5. **Hai trạng thái độc lập:** OA-PX đóng bán mới nhưng O-420 vẫn tra cứu và tiếp tục hậu mãi được. Chiếc về kho cách ly không làm OA-PX mở lại.

Đây là sản phẩm BA gồm dữ kiện, quy tắc, bảng tiền, nhật ký và bất biến có thể kiểm chứng; không bắt buộc một cấu trúc bảng cơ sở dữ liệu cụ thể.

### 6.6. Các nhánh ngoại lệ độc lập

- **Giỏ G-421 còn 1 bình trước mốc dừng nhưng chưa gửi chốt:** sau hiệu lực dừng, từ chối nhận mới cho bình và cho khách biết dòng nào cần sửa. Không tự thay bằng bình 600 ml hoặc tự thu giá cũ.
- **REQ-420 bị gửi lại sau mốc dừng:** nếu bằng chứng cho thấy chính yêu cầu đó đã tạo O-420 trước mốc dừng, trả O-420 và trạng thái hiện có; không xét như yêu cầu mua mới, không giữ thêm hàng.
- **Có khoản tiền về muộn nhưng không tìm thấy kết quả chấp nhận rõ:** giữ việc xác minh theo mã giao dịch và yêu cầu gốc. Không tự tạo đơn sau mốc dừng để hợp thức hóa và không bỏ qua tiền đã nhận; phải có chủ thể theo dõi đến kết quả xử lý.
- **Tệp hình cũ không còn truy cập được:** vẫn phải xác định được mặt hàng theo bộ trường nhận diện và dấu phiên bản đã bàn giao. Nếu hình là bằng chứng bắt buộc theo nhu cầu nhận diện của ca, thiếu hình là một lỗi khả năng tra cứu cần khôi phục, không phải lý do thay ảnh mẫu mới vào đơn cũ.
- **Khách muốn đổi sang mẫu mới:** nhân viên không sửa tên và SKU trên dòng lịch sử cho tiện. Cần đề xuất và xác nhận thay đổi hợp lệ với giá, lượng, ưu đãi và hậu mãi tương ứng; giữ dấu vết cam kết gốc và thay đổi đã được chấp nhận.

## 7. Tiêu chí nghiệm thu theo rủi ro sau ngừng kinh doanh

Các tiêu chí dưới áp dụng chính sách giả định đã nêu. Với hệ thống thực, cần chốt phạm vi dừng và điểm chấp nhận trước khi dùng chúng.

### AC1 — Đơn cũ không phụ thuộc trạng thái trang bán

**Given** O-420 đã được chấp nhận và người xem có quyền, **When** OA-PX đã ngừng kinh doanh và khách mở lại đơn, **Then** vẫn thấy đúng P xanh 500 ml, lượng đặt 2, giá và ưu đãi đã chốt, tiến độ giao/trả/hoàn. Không chuyển sang nội dung của mẫu mới hoặc báo dòng không tồn tại chỉ vì trang bán bị ẩn.

### AC2 — Chặn đúng giao dịch mới từ giỏ cũ

**Given** G-421 chứa OA-PX nhưng chưa tạo cam kết mua, **When** khách gửi yêu cầu mua sau hiệu lực dừng, **Then** hệ thống không chấp nhận dòng OA-PX theo chính sách của ca; hiển thị kết quả để khách sửa hoặc dừng, không âm thầm thay hàng hay thu tiền theo một giỏ đã thay đổi.

### AC3 — Gửi lại giữ kết quả gốc

**Given** REQ-420 đã tạo O-420 và giữ đủ hàng trước mốc dừng, **When** cùng khách gửi lại cùng mã và nội dung sau mốc dừng, **Then** trả kết quả hoặc tiến độ O-420, không tạo thêm đơn, giữ hàng hoặc khoản thu. Cùng mã nhưng khác nội dung phải được nhận diện là xung đột theo thiết kế.

### AC4 — Chiếc cuối không được cam kết hai lần quanh mốc dừng

**Given** OA-PX chỉ còn một chiếc khả dụng, hai yêu cầu độc lập cạnh tranh trước mốc dừng và không có giữ trước, **When** hệ thống xử lý giữ/chấp nhận và quyết định dừng, **Then** tổng lượng giữ hợp lệ không vượt một chiếc. Yêu cầu được chấp nhận hay bị từ chối phải có bằng chứng theo quy tắc có thẩm quyền; không suy cả hai thành công từ trang còn hiển thị hàng.

### AC5 — Hoàn theo bản chốt của đơn ngừng bán

**Given** R-420 được chấp nhận trả 1 bình của L1 theo dữ kiện ca, **When** tính nghĩa vụ hoàn, **Then** tiền hàng được hoàn là 243.000 đồng, phí giao hoàn 0 đồng. Việc đổi giá niêm yết, xóa mã khuyến mãi khỏi danh mục hay ngừng bán không làm số này đổi ngoài một điều chỉnh nghiệp vụ hợp lệ có dấu vết.

### AC6 — Không hoàn trùng phần lượng đang xử lý

**Given** RF-420 đang xử lý 243.000 đồng cho 1 bình đã chấp nhận trả, **When** cùng yêu cầu gửi lại hoặc một yêu cầu khác nhắm vào chính phần lượng đó được tiếp nhận, **Then** không dành thêm tiền hoàn cho cùng nghĩa vụ. Lịch sử vẫn phân biệt được bình còn lại để xét một yêu cầu thực sự khác nếu còn đủ điều kiện.

### AC7 — Hàng nhận trả không tự mở lại chào bán

**Given** một bình trả về đã được kho nhận và đưa khu cách ly, OA-PX vẫn đóng bán, **When** cập nhật lượng nhận trả hoặc hoàn tiền thành công, **Then** không tự tăng lượng có thể bán mới và không hiện lại nút mua. Quyết định xử lý hàng cách ly và quyết định mở bán là hai việc riêng có thẩm quyền.

### AC8 — Quyền tra cứu không đi theo tính công khai của URL

**Given** một người không có quyền với O-420 biết mã sản phẩm hoặc URL trang cũ, **When** người đó tìm hoặc mở thông tin, **Then** không được đọc địa chỉ, khoản thu, mã hoàn và hồ sơ riêng của O-420. Người được phân quyền xử lý R-420 vẫn truy được dữ liệu cần thiết trong phạm vi trách nhiệm, kể cả khi bộ lọc danh mục mặc định chỉ hiện hàng đang bán.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể | Cách sửa trong đặc tả |
|---|---|---|
| Xóa sản phẩm và để dòng đơn chỉ giữ một liên kết đã gãy | Khách không biết mua gì, hậu mãi không đối chiếu đúng quy cách | Giữ bản chốt hoặc phiên bản bất biến đủ ý nghĩa của hàng đã bán |
| Lấy giá và chính sách hiện tại để tính mọi lần hoàn | Hoàn sai tiền hoặc từ chối quyền đã hình thành | Dùng dữ liệu đã chốt của dòng và các điều chỉnh hợp lệ có lịch sử |
| Ngừng bán đồng nghĩa hủy mọi giữ hàng | Cam kết đơn cũ bị phá vỡ, khoản tiền đã thu bị bỏ quên | Phân loại giữ trước chấp nhận, giữ cho đơn đã chấp nhận và tiền chưa rõ trước khi xử lý |
| Nhận hàng trả là tăng ngay khả dụng và bật bán | Hàng cách ly hoặc mặt hàng vẫn ngừng kinh doanh lại được cam kết mới | Tách kiểm nhận, tình trạng hàng, khả năng phân bổ và hiệu lực chào bán |
| Dùng tên/mã hiển thị cũ cho mẫu mới mà không phân biệt | Nhận sai hàng trả, lịch sử trông như mua mẫu mới | Có định danh bất biến, phiên bản và bộ thuộc tính nhận diện phù hợp |
| Xóa khóa nhận diện yêu cầu vì sản phẩm đã đóng | Khách gửi lại tạo thêm đơn hoặc hoàn thêm tiền | Giữ khả năng nhận diện tác động đã xử lý theo chính sách vòng đời giao dịch |
| Có backup nên coi như đã đáp ứng tra cứu | Vận hành không thể trả lời một ca hậu mãi thực tế | Kiểm thử đường đi tra cứu, quyền, mức chi tiết và khả năng đọc tệp liên quan |
| Giữ nguyên mọi thông tin và cho mọi nhân viên xem | Thừa dữ liệu hoặc sai phạm vi quyền đọc | Xác định mục đích, nhóm trường, thời gian, quyền và cách xử lý dữ liệu theo chính sách được xác nhận |

## Bài thực hành

### Bài 1 — Chọn dữ liệu đủ để trả lời sau ngừng bán

Một hộp H được bán theo hộp gồm 2 cốc, có màu và dung tích cố định. Tại lúc mua, khách đặt 2 hộp. Trang danh mục hiện đã bị gỡ; sau đó cửa hàng dùng tên “Hộp H mới” cho hộp 3 cốc khác dung tích. Hồ sơ đơn cũ còn mã chào bán, tên ngắn và tổng tiền, nhưng chưa có thông tin nào chứng minh quy cách cũ ngoài dữ kiện đề bài.

Hãy lập bảng ít nhất 5 dữ liệu cần truy lại hoặc bảo toàn để: (a) xác định khách đã mua gì; (b) kiểm tra yêu cầu trả 1 hộp; (c) không đổi lịch sử sang mẫu mới. Nêu vì sao chỉ lưu tên ngắn và tổng tiền chưa đủ. Không tự kết luận được trả lẻ một cốc khi đề chưa có chính sách cho phép.

### Bài 2 — Tính tiền hoàn từ dòng đã chốt

Trong một đơn độc lập đã thu thành công, khách mua 3 bình P giá 200.000 đồng/chiếc và 1 túi Q giá 400.000 đồng. Bình được giảm riêng 10%; túi không giảm riêng. Mã giỏ giảm 94.000 đồng, phân bổ theo tỷ lệ tiền hàng sau giảm riêng. Phí giao 20.000 đồng không được giảm. Sau khi ngừng bán P, khách được chấp nhận trả 1 bình. Chính sách: không tính lại ưu đãi của hàng giữ lại; không hoàn phí giao; ba bình có cùng điều kiện tiền hàng; không có phí hay khoản thu hồi khác.

Tính tổng đã thu, tiền hoàn cho 1 bình và thu ròng sau khi hoàn thành. Nêu những dữ liệu tối thiểu để một lần yêu cầu gửi lại không tạo thêm khoản hoàn. Không lấy giá của P hiện tại để tính.

### Bài 3 — Phân loại ba hồ sơ quanh mốc dừng

Chào bán Z ngừng nhận mua mới từ mốc T. Theo chính sách giả định, đơn đã chấp nhận trước T vẫn phải được thực hiện; giỏ chưa được chấp nhận không có quyền đặt mới sau T. Ba hồ sơ độc lập:

- A: giỏ có 1 Z, khách chỉ mới xem bản tính; đến sau T mới gửi đặt.
- B: REQ-B đã tạo O-B và giữ 1 Z trước T, khách mất phản hồi và gửi lại cùng mã/nội dung sau T.
- C: cổng báo thu thành công cho PAY-C sau T, nhưng hệ thống chưa xác minh được REQ-C có được chấp nhận trước T hay không.

Với từng hồ sơ, nêu kết quả cần thể hiện cho khách, dữ liệu phải tra và hành động nào không được thực hiện mù. Viết một tiêu chí nghiệm thu cho B. Không tự gộp khoản tiền hoặc lượng giữ của ba hồ sơ.

### Bài 4 — Bàn giao hồ sơ ngừng bán khi hoàn đang xử lý

Đơn độc lập O-55 đã được chấp nhận và thu đủ trước khi chào bán H2 ngừng kinh doanh. L1 gồm 3 hộp H2, mỗi hộp 2 cốc cùng màu và dung tích, giá 240.000 đồng/hộp; giảm riêng 10%. L2 gồm 1 tấm lót giá 200.000 đồng, không giảm riêng. Mã giỏ giảm 84.800 đồng, phân bổ theo tỷ lệ tiền hàng sau giảm riêng; phí giao 20.000 đồng không được giảm. Ba hộp có cùng điều kiện giá. Chính sách giả định cho phép trả theo nguyên hộp, không trả lẻ cốc, không tính lại ưu đãi hàng giữ lại và không hoàn phí giao; không có khoản thu hồi khác.

Ở T1, khách đã nhận đủ đơn và được chấp nhận trả đúng 1 hộp theo R-55. Kho đã nhận hộp này vào khu cách ly. RF-55 đang xử lý đúng tiền hàng thực trả của hộp đó, chưa có kết quả cuối. Một yêu cầu khác mã, gửi qua kênh khác, nhắm vào chính hộp thuộc R-55; hai hộp còn lại chưa có yêu cầu trả. Danh mục hiện tại có mẫu mới H3 gồm 3 cốc/hộp, giá 260.000 đồng; mẫu mới có định danh khác H2. Ở T2, RF-55 có bằng chứng thành công, sau đó cùng kết quả được gửi lại. Người không có quyền với O-55 chỉ biết URL H2 cũ.

Hãy bàn giao: (a) bản tính theo dòng và bảng lượng theo hộp/cốc; (b) bảng tiền tại T1 và T2, tách khoản đang xử lý khỏi khoản đã hoàn; (c) ít nhất 5 nhóm dữ liệu cùng liên kết cần giữ và phạm vi đọc của khách, nhân sự phụ trách, người chỉ biết URL; (d) ba tiêu chí Given–When–Then cho yêu cầu chồng phần lượng, kết quả hoàn lặp và tra cứu sau đổi mẫu. Không cộng giá H3 vào lịch sử H2 và không coi nhận trả là mở lại bán.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Bảng có thể gồm: định danh mặt hàng/biến thể và chào bán cũ; đơn vị bán hộp; cấu hình mỗi hộp 2 cốc với màu/dung tích cũ; số hộp đặt và đã giao; giá và ưu đãi phân bổ theo hộp; chính sách đủ điều kiện trả và phạm vi trả; hồ sơ trả trước đó hoặc đang xử lý; bằng chứng nhận diện khi kiểm nhận. Tên mới không cho biết hàng cũ có 2 hay 3 cốc. Tổng tiền không tự chứng minh cấu hình, lượng đã nhận hay số tiền của phần được trả. Muốn trả 1 hộp phải xét đúng hộp cũ và các điều kiện đã chốt; đề không cho phép suy quyền trả từng cốc.

**Bài 2:** Tiền bình trước giảm 600.000, giảm riêng 60.000, còn 540.000; túi còn 400.000. Nền phân bổ mã giỏ là 940.000; bình nhận 54.000, túi nhận 40.000. Tiền bình thực trả 486.000, tương ứng **162.000 đồng/chiếc**; túi 360.000. Tổng đã thu là `486.000 + 360.000 + 20.000 = 866.000 đồng`. Hoàn một bình **162.000 đồng**; sau khi hoàn thành thu ròng **704.000 đồng** = hai bình còn giữ 324.000 + túi 360.000 + phí giao 20.000. Cần liên kết dòng/phần lượng, nghĩa vụ trả đã chấp nhận, giao dịch thu, mã yêu cầu hoàn, số tiền đã dành và kết quả thực hiện để cùng tác động không được tính lại. Một yêu cầu khác cho phần hàng thực sự khác phải được xét theo lượng và tiền còn đủ điều kiện, không theo tình trạng bán hiện tại.

**Bài 3:**

| Hồ sơ | Kết quả cần theo dõi | Căn cứ và giới hạn |
|---|---|---|
| A | Không chấp nhận mua mới Z theo chính sách; khách sửa giỏ hoặc dừng | Tra chào bán, thời điểm hiệu lực, phiên bản giỏ và kết quả chấp nhận; không tự thay hàng hoặc coi giỏ cũ là cam kết |
| B | Trả O-B cùng tiến độ hiện có | Tra REQ-B, nội dung đã chốt, O-B và phần giữ; không tạo đơn/giữ/thu mới do gửi lại |
| C | Xác nhận có khoản thu theo bằng chứng, giữ kết quả chấp nhận ở trạng thái đang xác minh | Tra PAY-C và REQ-C cùng sự kiện có thẩm quyền, có chủ thể xử lý việc còn mở; không bỏ tiền và không tự tạo đơn sau T để hợp thức hóa |

Tiêu chí cho B: **Given** REQ-B đã tạo O-B trước T và cùng mã/cùng nội dung thuộc đúng khách, **When** yêu cầu được gửi lại sau T, **Then** trả đúng O-B hoặc tiến độ của nó, không tăng số đơn, lượng giữ hoặc khoản thu. Việc chặn giao dịch mới không được làm hệ thống quên kết quả một giao dịch đã chấp nhận.

**Bài 4:** Tiền L1 trước giảm là 720.000, giảm riêng 72.000, còn 648.000 đồng. Nền phân bổ mã giỏ là `648.000 + 200.000 = 848.000`; L1 nhận giảm 64.800, L2 nhận 20.000 đồng. L1 thực trả 583.200, tương ứng **194.400 đồng/hộp**; L2 thực trả 180.000 đồng. Tổng đã thu là **783.200 đồng**, gồm tiền hàng 763.200 và phí giao 20.000 đồng.

| Phạm vi lượng | Đặt và giao trong lịch sử | Đã nhận trả ở cả T1/T2 | Khách còn giữ |
|---|---:|---:|---:|
| H2 theo hộp | 3 hộp | 1 hộp | 2 hộp |
| H2 quy đổi để nhận diện | 6 cốc | 2 cốc | 4 cốc |

Quy đổi sang cốc để đối chiếu thành phần không tạo quyền trả lẻ. Hộp nhận trả vẫn ở khu cách ly; số này không phải lượng sẵn bán mới.

| Chỉ tiêu tiền | T1: RF-55 đang xử lý | T2: RF-55 đã thành công, kể cả tin lặp |
|---|---:|---:|
| Đã thu thành công | 783.200 | 783.200 |
| Đã hoàn thành công | 0 | 194.400 |
| Khoản đang xử lý | 194.400 | 0 |
| Thu ròng theo kết quả đã hoàn thành | 783.200 | 588.800 |

Đối chiếu T2: `2 × 194.400 + 180.000 + 20.000 = 588.800 đồng`. Hai hộp chưa yêu cầu trả có tiền hàng đã chốt 388.800 đồng, nhưng đó không phải khoản được tự động hoàn: yêu cầu thực sự mới vẫn phải được kiểm tra điều kiện. Yêu cầu khác mã nhắm đúng hộp của R-55 không được dành thêm 194.400 đồng trong lúc RF-55 còn chờ hoặc sau khi đã thành công.

Các nhóm dữ liệu cần giữ gồm: định danh H2/chào bán và bản chốt 2 cốc/hộp; lượng theo dòng và phần lượng R-55; giá/giảm phân bổ/chính sách đã chốt; PAY của O-55 và khoản thu; liên kết R-55–RF-55 cùng tiền đang dành/kết quả hoàn; quyết định dừng bán; kết quả kiểm nhận cách ly và quyền đọc. Khách của O-55 thấy thông tin đơn và tiến độ của mình; nhân sự phụ trách chỉ truy phần cần cho nhiệm vụ; người biết URL H2 không được thấy dữ liệu riêng của O-55. Không dùng bản H3 để điền lại cấu hình H2 đã thiếu.

Ba tiêu chí nghiệm thu có thể viết:

1. **Given** 1 hộp đã nằm trong R-55 với RF-55 đang xử lý, **When** nhận yêu cầu khác mã cho đúng hộp đó, **Then** nhận diện phần lượng đã có nghĩa vụ, không tạo thêm lượng trả hoặc khoản hoàn; hai hộp còn lại vẫn được theo dõi riêng. Khác mã không đồng nghĩa khác nghĩa vụ.
2. **Given** RF-55 đã ghi thành công 194.400 đồng, **When** nhận lại cùng kết quả, **Then** tổng hoàn vẫn 194.400 và thu ròng vẫn 588.800 đồng, không phát sinh khoản hoàn thứ hai hoặc cộng thêm hàng cách ly.
3. **Given** H2 đã đóng bán còn H3 là mẫu khác, **When** khách có quyền xem O-55, **Then** vẫn thấy 3 hộp H2 × 2 cốc cùng giá/ưu đãi cũ và kết quả R-55; không hiện nút mua lại H2 hoặc đổi lịch sử sang H3. Cùng truy vấn từ người chỉ biết URL phải không tiết lộ hồ sơ đơn riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trang sản phẩm vẫn mở được không chứng minh chào bán còn được nhận mua mới?
2. “Có bản sao lưu” và “nhân viên xử lý được hồ sơ hậu mãi” khác nhau ở tiêu chí kiểm chứng nào?
3. Vì sao lưu ID sản phẩm nhưng chỉ đọc mô tả hiện tại vẫn có thể làm sai việc kiểm nhận hàng trả?
4. Một khoản hoàn đang xử lý khác khoản đã hoàn thành ở những con số nào cần trình bày cho khách và người đối soát?
5. Tại sao đóng quyền đặt mới không cho phép xóa ngay dấu nhận diện yêu cầu cũ hoặc mặc định giữ mọi dữ liệu cá nhân vô thời hạn?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Hiển thị và nhận mua là hai chiều độc lập.** Trang có thể chỉ phục vụ thông tin hoặc lịch sử; phải kiểm tra phạm vi và hiệu lực chào bán tại điểm chấp nhận, không suy quyền đặt từ khả năng mở URL.
2. **Bản sao lưu chứng minh có một bản dữ liệu, chưa chứng minh đường tra cứu dùng được.** Cần thử đúng vai trò tìm đúng dòng, đọc được quy cách và điều kiện cũ, nối được phần lượng với tiền và việc còn mở. Một tệp không khôi phục được trong luồng đã cam kết chưa giải quyết nhu cầu đó.
3. **ID chỉ giúp nối đối tượng; ý nghĩa mô tả có thể đã đổi.** Nếu không giữ bản chốt hoặc phiên bản bất biến của quy cách, mẫu 2 cốc có thể bị hiển thị thành mẫu 3 cốc. Người kiểm nhận sẽ đòi hoặc nhận sai hàng dù khóa tham chiếu vẫn hợp lệ.
4. **Đang xử lý là nghĩa vụ còn mở, không phải bằng chứng khách đã nhận tiền.** Phải tách tổng thu, tổng hoàn thành công, tiền đang dành và thu ròng theo kết quả hoàn thành; đồng thời dùng phần đang dành khi xét quyền hoàn mới để không hoàn vượt. Tin thành công của cùng khoản chuyển số tiền giữa hai trạng thái, không tạo một nghĩa vụ mới.
5. **Vòng đời bán và vòng đời giao dịch không kết thúc cùng lúc.** Dấu nhận diện còn cần để kết quả đến muộn hoặc lần gửi lại không sinh tác động trùng. Việc giữ dữ liệu phải có mục đích, phạm vi, quyền và thời gian theo chính sách được xác nhận; nhu cầu hậu mãi không tự cho phép giữ dư hoặc cho mọi người đọc vô thời hạn.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng phạm vi ngừng nhận mua mới: sản phẩm, biến thể, chào bán và kênh, kèm hiệu lực và thẩm quyền.
- [ ] Phân biệt đóng bán, hiển thị trang, thực hiện cam kết cũ, tình trạng hàng và khả năng hậu mãi.
- [ ] Tra được đúng hàng đã bán qua định danh bất biến, bản chốt hoặc phiên bản; không thay bằng mô tả mẫu mới.
- [ ] Khôi phục được đơn vị bán, quy cách và thành phần gói để kiểm nhận đúng phần lượng được trả.
- [ ] Giá, ưu đãi phân bổ, phí và chính sách đủ để tính hoàn một phần bằng căn cứ của dòng đã chốt.
- [ ] Giỏ cũ chưa chấp nhận không vượt mốc dừng; yêu cầu cũ đã chấp nhận được gửi lại không tạo cam kết mới.
- [ ] Ca tranh chiếc cuối giữ tổng phân bổ hợp lệ không vượt lượng khả dụng; kết quả không suy từ giờ máy khách.
- [ ] Tra được lượng giao, trả và tiền dành cho nghĩa vụ đang xử lý để chặn yêu cầu khác mã nhưng chồng cùng phần lượng.
- [ ] Tách rõ khoản hoàn chờ khỏi hoàn thành; kết quả về muộn hoặc lặp không tăng tiền hoàn và không bị bỏ vì đóng bán.
- [ ] Hàng nhận trả được kiểm nhận theo chính sách, không tự mở bán hoặc cộng khả dụng từ kết quả hoàn tiền.
- [ ] Kiểm thử quyền đọc từng hồ sơ và khả năng đọc tệp lịch sử; chính sách lưu dữ liệu nêu mục đích, thời gian và người chịu trách nhiệm.

## 8. Ghi nhớ khi bàn giao yêu cầu

Một sản phẩm có thể ngừng bán trong một thời điểm, nhưng những cam kết đã hình thành từ sản phẩm đó còn có vòng đời riêng. Bộ yêu cầu tốt phải chứng minh được ba điều: không tiếp nhận sai giao dịch mới, không làm mất dữ liệu của giao dịch cũ và không tạo tác động lặp khi các kết quả hàng hoặc tiền tiếp tục đến.

Đừng kết thúc đặc tả ở thao tác “ẩn sản phẩm”. Hãy thử một yêu cầu thực tế sau khi ẩn: khách trả một phần hàng đã dùng mã giảm, kho nhận đúng quy cách, cổng hoàn đang xử lý và nhân viên tiếp quản ca. Nếu không tra được đúng hàng, đúng điều kiện, đúng phần lượng và đúng khoản tiền, khả năng lưu trữ danh mục vẫn chưa đáp ứng nhu cầu nghiệp vụ.

## Tài liệu tham khảo

1. [Shopify Help Center — Product status and availability](https://help.shopify.com/en/manual/products/product-status). Tra cứu khác biệt giữa trạng thái sản phẩm và khả năng tìm thấy hoặc mua hàng, đặc biệt Archived và Unlisted; đây là ví dụ nền tảng cụ thể, không tự thay thế quy tắc dừng bán của cửa hàng trong bài.
2. [Shopify Help Center — Viewing and managing order details](https://help.shopify.com/en/manual/fulfillment/managing-orders/managing-order-details). Tra cứu thông tin sản phẩm lịch sử trên đơn, liên kết sang phiên bản sản phẩm hiện tại và Timeline; dùng để đối chiếu vì sao bản chốt đơn không nên bị mô tả danh mục mới ghi đè.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn từng phần và trạng thái hoàn còn chờ; dùng để phân biệt nghĩa vụ hoàn với kết quả tiền và giới hạn tổng hoàn. Tài liệu thanh toán không quyết định thay chính sách đủ điều kiện trả hàng hay thời gian lưu dữ liệu của cửa hàng.
