# Phân biệt đã xuất bản, được phép bán và đang có hàng

> Một mặt hàng xuất hiện trên trang bán không chứng minh khách hiện tại được mua, còn một con số tồn dương không chứng minh cửa hàng được nhận đơn cho mặt hàng đó. Nguyên tắc cốt lõi là tách phạm vi hiển thị, quyền nhận cam kết bán và nguồn lực đáp ứng; chỉ chấp nhận từng dòng đơn khi các điều kiện có hiệu lực của đúng giao dịch cùng được thỏa mãn.

## Mục tiêu học tập

- Phân biệt trạng thái xuất bản, điều kiện được phép bán và khả năng đáp ứng số lượng của một chào bán cụ thể.
- Xác định phạm vi của từng điều kiện theo biến thể, nhà bán, kênh, khách, nơi nhận và thời điểm.
- Chuyển ba nhóm điều kiện thành kết quả quan sát được ở trang sản phẩm, giỏ hàng, điểm chấp nhận đơn và hậu mãi.
- Đặc tả tình huống hai khách tranh đơn vị cuối, khách gửi lại yêu cầu và thanh toán có kết quả muộn mà không nhận bán hoặc hoàn tiền trùng.
- Kiểm chứng giá, ưu đãi, lượng giữ và quyền hoàn theo dòng khi điều kiện bán thay đổi trước hoặc sau khi đơn được chấp nhận.

## 1. Ba câu hỏi cần trả lời riêng

Bài học tập trung vào nghiệp vụ thương mại điện tử, không trình bày lại kỹ thuật khảo sát hay quản lý yêu cầu BA chung. Các mã hàng, giá, thời hạn và chính sách dưới đây là giả định phục vụ học tập. Không dùng chúng để suy ra quy định pháp lý hoặc mặc định của một nền tảng.

Một đội triển khai thường dùng một nhãn như “đang bán” cho nhiều ý nghĩa. Khi trang có nút mua nhưng chốt đơn thất bại, từng bộ phận lại hiểu nhãn đó khác nhau. Để tránh tranh luận bằng tên trạng thái, cần đặt ba câu hỏi:

| Câu hỏi | Nhóm điều kiện | Kết quả cần xác định |
|---|---|---|
| Thông tin nào đã được phát hành cho ai, ở đâu? | Xuất bản | Mặt hàng có thuộc phạm vi hiển thị của kênh/đối tượng đang xét hay không |
| Cửa hàng có được tiếp nhận một cam kết bán trong giao dịch này không? | Được phép bán | Các điều kiện thương mại, vận hành và giới hạn áp dụng đã đạt chưa |
| Có nguồn lực nào có thể dành cho số lượng và thời hạn khách yêu cầu? | Khả năng đáp ứng | Có thể giữ hoặc phân bổ đúng loại nguồn lực theo cách bán đã công bố không |

Ba câu trả lời không thể thay thế nhau. Một trang có thể còn công khai để khách tra cứu một sản phẩm đã ngừng nhận đơn. Một mặt hàng có thể đủ tồn nhưng bị chặn bán tại địa chỉ khách chọn. Ngược lại, một đợt đặt trước có thể nhận đơn khi chưa có hàng vật lý trong kho, nếu có hạn mức cung ứng và điều kiện nhận đặt trước phù hợp.

**Đơn vị đánh giá không chỉ là tên sản phẩm.** Cần xác định chào bán nào, biến thể/quy cách nào, nhà bán nào, kênh nào và ngữ cảnh nào. “Còn áo” không trả lời được khách có thể mua hai áo xanh cỡ M từ nhà bán A để giao tới địa chỉ đang chọn hay không.

### 1.1. Đã xuất bản: thông tin được phát hành trong một phạm vi

Xuất bản là quyết định đưa thông tin tới một bề mặt hoặc nhóm người dùng. Có thể là website công khai, ứng dụng, kênh đại lý hoặc một danh mục dành riêng cho công ty. Trạng thái của một kênh không tự chuyển sang kênh khác.

Cần phân biệt:

- **Bản nháp:** nội dung đang chuẩn bị, không được dùng làm trang bán chính thức trong kênh đó.
- **Đã xuất bản:** nội dung được phát hành theo lịch và phạm vi đã cấu hình.
- **Ngừng xuất bản:** thông tin không còn được phát hành theo cơ chế đó; cách xử lý đường dẫn, trang tìm kiếm và lịch sử cần có quy tắc riêng.
- **Trang tra cứu sau ngừng bán:** vẫn cho phép xem thông tin phù hợp nhưng không nhận giao dịch mới.

“Xuất bản” không tự có nghĩa mọi khách đều nhìn thấy mọi thuộc tính. Giá hợp đồng, tồn chi tiết hoặc thông tin chào bán có thể phụ thuộc quyền truy cập. Khi đặc tả, phải nói rõ đang kiểm tra sự tồn tại của trang, khả năng được tìm thấy hay quyền xem một nội dung cụ thể.

Một trang kết quả tìm kiếm có thể cập nhật chậm hơn dữ liệu nhận đơn. Vì vậy ảnh chụp trang hay bộ nhớ đệm chỉ cho biết khách đã thấy gì, không phải bằng chứng cho điều kiện chấp nhận mới ở thời điểm hiện tại.

### 1.2. Được phép bán: quyền nhận cam kết trong giao dịch cụ thể

Được phép bán là kết quả đánh giá các ràng buộc có hiệu lực. Các điều kiện thường gặp gồm:

| Phạm vi | Ví dụ về câu hỏi cần chốt |
|---|---|
| Mặt hàng và nhà bán | Chào bán còn hoạt động? Biến thể được phép giao dịch? Nhà bán có bị tạm dừng nhận đơn? |
| Kênh và đối tượng | Chào bán có được bán trên ứng dụng này? Khách có thuộc nhóm được mua theo hợp đồng? |
| Thời gian | Chương trình mở bán đã bắt đầu và chưa kết thúc? Có múi giờ và biên thời gian rõ không? |
| Địa điểm/cách nhận | Hàng có thể bán và giao theo địa chỉ hoặc điểm nhận đã chọn không? |
| Số lượng | Đạt lượng tối thiểu, đúng bội số, chưa vượt hạn mức mua áp dụng? |
| Thông tin bắt buộc | Đã chọn đủ cấu hình hoặc cung cấp dữ liệu cần để cửa hàng thực hiện cam kết chưa? |
| Kiểm soát đặc thù | Có điều kiện phải xác minh hoặc phê duyệt trước khi nhận bán không? |

Các giới hạn pháp lý hoặc theo ngành, nếu có trong dự án thật, phải lấy từ chính sách và nguồn có thẩm quyền đã được xác nhận; BA không suy ra quyền bán chỉ từ việc hệ thống có một cờ “active”. Trong bài này, mọi điều kiện đều là chính sách giả định đã cho, không diễn giải luật.

Không nên gộp “khách được dùng mã giảm” vào “khách được mua” mà không có lý do. Khách có thể đủ điều kiện mua nhưng không đủ điều kiện một ưu đãi. Khi mã không hợp lệ, hệ thống có thể đưa ra giá mới để khách xác nhận thay vì cấm bán toàn bộ. Nếu chương trình chỉ mở bán cho một nhóm khách thì đó mới là điều kiện quyền mua; phải ghi rõ khác biệt này.

### 1.3. Đang có hàng: phải biết đang đếm nguồn nào

Trong hàng vật lý sẵn sàng giao, “có hàng” thường cần được hiểu là có **lượng khả dụng để nhận giao dịch đang xét**, không phải tổng số chiếc đang nằm tại kho.

Ví dụ một kho có 8 chiếc, gồm 3 chiếc đã dành cho đơn khác và 1 chiếc cách ly. Nếu hai nhóm này tách biệt, không có dự phòng khác và đều chưa được trừ vào con số đầu vào, lượng khả dụng của ví dụ là `8 − 3 − 1 = 4 chiếc`. Không dùng công thức này với một trường “available” đã trừ giữ chỗ, vì sẽ trừ lần hai.

Ngoài số lượng còn cần biết:

- Đúng biến thể, quy cách và tình trạng hàng nào.
- Nguồn có thuộc nhà bán/chào bán đang được chọn không.
- Nguồn có phục vụ địa chỉ, thời hạn giao và phương án chia kiện của giao dịch không.
- Lượng đang xem là quan sát tạm thời hay đã có phân bổ dành riêng.
- Có đơn vị đo và hệ số chuyển đổi nào cần giữ theo phiên bản không.

Đối với đặt trước, hàng sản xuất theo yêu cầu hoặc hàng số, nguồn lực cần kiểm tra có thể là suất theo đợt, phôi, năng lực làm hàng hoặc số mã cấp quyền. Một tệp sao chép không giới hạn không cần tồn kho bản sao giả, nhưng vẫn có thể có điều kiện được phép bán và điều kiện cấp quyền đúng người. Không dùng “không quản lý tồn” để bỏ qua mọi kiểm tra khác.

## 2. Lập ma trận trạng thái thay vì một nhãn tổng

Giả định cửa hàng Nắng kiểm tra trên website bán lẻ công khai. Luồng chốt website yêu cầu mặt hàng đang được xuất bản trong chính kênh này, đủ quyền bán cho ngữ cảnh khách, và có cơ chế đáp ứng hợp lệ. Một kênh bán riêng nếu tồn tại phải có hợp đồng nghiệp vụ riêng, không lấy đường dẫn nội bộ làm cách vượt kiểm tra website.

| Mặt hàng/ngữ cảnh | Xuất bản website | Cho phép bán theo điều kiện khác | Khả năng đáp ứng | Kết quả trong luồng website giả định |
|---|---|---|---|---|
| Cốc xanh C-X, giao nội thành, mua 2 | Có | Có | 3 chiếc khả dụng | Có thể tiếp tục kiểm tra và giữ 2 chiếc; trang hiển thị chưa phải cam kết |
| Bình P, giao nội thành, mua 1 | Có | Có | 1 chiếc khả dụng | Có thể tranh quyền giữ chiếc cuối; không hứa cho mọi giỏ đang nhìn thấy |
| Bình P, giao khu vực không được phục vụ | Có | Không theo địa chỉ | Cùng nguồn vẫn còn 1 chiếc | Không nhận đơn theo phương án này; tồn dương không xóa điều kiện địa điểm |
| Đèn D đã đủ hồ sơ nhưng chưa phát hành lên website | Không | Cờ thương mại đã bật | 8 chiếc khả dụng | Không nhận qua website công khai theo chính sách đã nêu |
| Hộp quà Q đã xuất bản, đợt bán chưa bắt đầu | Có | Không theo thời gian | 10 hộp khả dụng | Có thể trình bày thời điểm mở bán; chưa nhận cam kết mua mới |
| Sổ S đã xuất bản và đang mở bán | Có | Có | 0 chiếc, không nhận đặt trước | Không nhận lượng dương; có thể cho theo dõi khi có hàng nếu tính năng đó được cho phép |
| Tai nghe T theo đợt đặt trước | Có | Có cho đợt đặt trước | 0 chiếc hiện có, còn 5 suất được nhận | Có thể nhận tối đa theo suất và điều kiện đặt trước; không quảng cáo giao ngay |

Ma trận này không yêu cầu lưu đúng bốn cột thành bốn trường trong cùng bảng dữ liệu. Nó là sản phẩm phân tích để từng nhóm có cùng cách hiểu. Thiết kế kỹ thuật có thể khác, nhưng phải tái dựng được lý do cho kết quả tại điểm quyết định.

### 2.1. Tách kết quả dòng khỏi kết quả giỏ

Một giỏ có ba dòng có thể có kết quả khác nhau: dòng A đủ điều kiện, dòng B bị chặn địa chỉ, dòng C hết lượng. Không nên trả một thông báo “sản phẩm không khả dụng” khiến khách không biết sửa dòng nào hoặc sửa điều kiện gì.

Sau kết quả theo dòng còn phải áp chính sách cấp giỏ:

- **Chốt toàn bộ hoặc không:** nếu một dòng thất bại, không chấp nhận một đơn thành công cho phần còn lại mà khách chưa đồng ý; các phân bổ tạm cần được giải phóng hoặc phục hồi đúng quy trình.
- **Cho chốt phần hợp lệ:** phải trình bày phần nào bị loại, giá/phí/ưu đãi mới và xin xác nhận theo quy tắc. Không âm thầm bỏ hàng rồi thu số tiền dựa trên giỏ cũ.
- **Tách theo nhóm nhà bán:** mỗi nhóm có thể được chấp nhận riêng nếu hợp đồng đã công bố; vẫn phải bảo toàn quan hệ giữa nhóm, giao dịch thanh toán và đơn tổng.

“Dòng đạt” không đủ để khẳng định “giỏ đạt”. Một mã toàn giỏ có thể mất ngưỡng khi loại dòng; phí giao có thể thay đổi nếu không còn một kiện. Ngược lại, lỗi quyền ưu đãi chưa chắc làm dòng bị cấm mua ở giá thông thường.

### 2.2. Lý do thất bại phải có ý nghĩa nghiệp vụ

Một kết quả đánh giá hữu ích có ít nhất phạm vi, thời điểm, căn cứ điều kiện và hướng xử lý. Ví dụ:

| Kết quả nội bộ cần phân biệt | Cách giải thích phù hợp cho khách |
|---|---|
| Chưa phát hành trên kênh này | Mặt hàng chưa nhận đặt trên kênh hiện tại; không tiếp tục một trang cũ như thể vẫn mở |
| Địa chỉ không thuộc vùng phục vụ | Dòng này không giao tới địa chỉ đã chọn; khách có thể chọn phương án khác nếu được cung cấp |
| Chưa tới thời điểm mở bán | Cho biết thời gian mở dự kiến đã xác nhận; không hiển thị đồng hồ nếu chưa có nguồn thời gian đáng tin cậy |
| Không đủ lượng yêu cầu | Chỉ rõ dòng/lượng cần sửa hoặc tình trạng chưa đáp ứng; không phải lúc nào cũng cần lộ tồn chi tiết |
| Thiếu cấu hình bắt buộc | Chỉ ra lựa chọn còn thiếu; giữ lựa chọn hợp lệ khách đã nhập |
| Kết quả tiền hoặc đặt hàng chưa rõ | Theo dõi yêu cầu gốc; không yêu cầu tạo giao dịch tài chính mới chỉ vì màn hình mất phản hồi |

Không được tiết lộ dữ liệu nội bộ nhạy cảm chỉ để giải thích rõ. Khách cần biết phải làm gì, không nhất thiết được biết hàng đang giữ cho ai hoặc lý do kiểm soát nội bộ chi tiết của một nhà bán.

## 3. Điều kiện thay đổi dọc hành trình mua

### 3.1. Trang sản phẩm là thông tin để quyết định, không phải giữ hàng

Tại trang sản phẩm, hệ thống có thể hiển thị nội dung đã xuất bản, giá theo lựa chọn, điều kiện ưu đãi và khả năng giao ước tính. BA cần ghi rõ mốc nào bắt đầu giữ nguồn lực. Trong phần lớn ví dụ của bài này, xem trang và thêm giỏ **chưa giữ hàng**; chỉ luồng chốt đã được xác định mới tạo giữ tạm.

Nếu dự án chọn giữ hàng ngay từ giỏ, đó là một chính sách khác cần đặc tả: ai được giữ, bao lâu, giới hạn bao nhiêu và khi nào nhả. Không suy ra chính sách từ chữ “còn hàng” trên trang.

Khi khách chọn biến thể, thay địa chỉ hoặc đăng nhập, thông tin được phép bán và lượng phục vụ có thể đổi. Các phản hồi phải đi cùng lựa chọn đang được xét. Không để phản hồi “còn 3” của màu xanh cỡ M cập nhật vào màn hình đang chọn màu đỏ cỡ L.

### 3.2. Giỏ hàng giữ lựa chọn, chưa giữ mọi quyền lợi

Giỏ cần nhận diện đúng chào bán, biến thể và lượng. Khi mở lại giỏ, hệ thống phải xác định phần nào chỉ là bản tham khảo cũ và phần nào đã được bảo đảm theo chính sách.

Bản tính tiền trong giỏ phải cho biết phạm vi áp dụng của giá và ưu đãi. Nếu giá đổi trước chấp nhận, khách cần thấy chênh lệch và xác nhận theo thiết kế. Không dùng trạng thái “đã xuất bản” để giữ mã giảm đã hết hạn, cũng không lấy tồn dương làm bằng chứng khách đã được cấp lượt dùng mã.

Cùng một mã SKU xuất hiện qua hai danh mục không tạo hai nguồn hàng. Hai chào bán của hai nhà bán cũng không mặc nhiên dùng chung kho. Những liên kết này quyết định phép kiểm tra lượng, không phải vị trí sản phẩm trên giao diện.

### 3.3. Điểm chấp nhận phải có kết quả nhất quán

Một mô hình ở cấp nghiệp vụ có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Khách gửi yêu cầu chốt với bản giỏ"] --> B["Nhận diện yêu cầu và ngữ cảnh giao dịch"]
    B --> C{"Đã có kết quả cho cùng yêu cầu?"}
    C -->|Có| D["Trả kết quả hoặc tiến độ của giao dịch gốc"]
    C -->|Chưa| E["Kiểm tra xuất bản trên đúng kênh"]
    E --> F["Kiểm tra điều kiện được phép bán từng dòng"]
    F --> G["Tính giá và quyền ưu đãi theo chính sách"]
    G --> H["Kiểm tra và dành nguồn lực phù hợp"]
    H --> I{"Đủ điều kiện chấp nhận theo chính sách giỏ?"}
    I -->|Không| J["Không nhận cam kết sai và xử lý phân bổ tạm"]
    I -->|Có| K["Chốt dòng đơn và căn cứ điều kiện đã chấp nhận"]
    K --> L["Theo dõi tiền và thực hiện nghĩa vụ theo giao dịch gốc"]
```

Sơ đồ không bắt buộc kỹ thuật phải gọi các dịch vụ theo đúng thứ tự một lần. Nó đặt các kết quả bắt buộc: không nhận bán thiếu điều kiện, không giữ quá nguồn và không sinh tác động lặp. Giải pháp có thể đánh giá lại hoặc thực hiện có bù trừ, nhưng phải chứng minh trạng thái cuối và trạng thái chưa rõ được quản lý.

Khoảng hở giữa “kiểm tra thấy đủ” và “dành được nguồn” là rủi ro chính ở chiếc cuối. Không thể bảo đảm bằng việc tắt nút mua ở máy khách. Hai yêu cầu hợp lệ cùng lúc phải được phân xử tại nơi kiểm soát nguồn lực sao cho tổng giữ hợp lệ không vượt khả dụng.

### 3.4. Sau khi chấp nhận, thay đổi mở bán không tự sửa lịch sử

Cần phân biệt các tình huống:

| Sự kiện sau khi đơn được chấp nhận | Kết quả không được suy diễn | Điều cần xử lý thật |
|---|---|---|
| Sản phẩm bị gỡ khỏi website | Mọi đơn cũ tự hủy | Tiếp tục thực hiện hoặc chuyển nhánh xử lý đã được duyệt; lịch sử vẫn tra cứu được |
| Giá hoặc ưu đãi mới thay đổi | Đơn cũ tự tính lại | Giữ bản giá và phân bổ đã chấp nhận; thay đổi đơn là quy trình riêng |
| Nguồn khả dụng cho đơn mới về 0 | Đơn đang có phân bổ mất hàng | Phân biệt nguồn đã dành với nguồn còn nhận mới; nếu thật sự mất nguồn đã hứa phải mở ngoại lệ |
| Nhà bán dừng nhận đơn mới | Các nghĩa vụ giao/hoàn cũ đã hết | Duy trì quyền truy vết và người chịu trách nhiệm cho đơn, trả hàng và tiền |
| Phát hiện rủi ro cần dừng giao | Cứ tiếp tục giao vì đơn đã chấp nhận | Có quyết định dừng, phạm vi ảnh hưởng, thông báo và xử lý tiền/hàng theo quy trình được xác nhận |

Bảo toàn lịch sử không có nghĩa bỏ qua lý do an toàn hoặc kiểm soát hợp lệ mới phát hiện. Nó có nghĩa việc thay đổi nghĩa vụ phải có căn cứ, chủ thể quyết định và kết quả rõ, thay vì phát sinh ngầm từ một cờ xuất bản.

## 4. Những bất biến cần giữ giữa hàng, tiền và quyền lợi

### 4.1. Giá phải trả và quyền dùng ưu đãi

Quyền mua, quyền dùng giá và quyền dùng ưu đãi có thể dùng chung một phần dữ kiện nhưng cần kết quả riêng. Ví dụ tài khoản đã được duyệt làm đại lý có quyền mua theo kênh B2B, nhưng mã dành cho khách mới vẫn không áp dụng. Khách mua được không có nghĩa được cộng mọi ưu đãi.

Đặc tả nên trả lời:

1. Điều kiện nào chỉ quyết định có được mua, điều kiện nào quyết định giá hoặc mức giảm?
2. Đánh giá theo dòng, nhóm nhà bán hay toàn giỏ?
3. Thời điểm kiểm tra, giữ lượt ưu đãi và tiêu thụ lượt là khi nào?
4. Khi một dòng bị loại, các dòng còn lại có mất ngưỡng hoặc đổi phí không?
5. Sau chấp nhận, hủy/trả một phần có tính lại ưu đãi hay giữ phân bổ cũ?

Một điều kiện mới áp dụng cho giao dịch mới không tự có hiệu lực hồi tố với tiền hoàn của đơn cũ. Tiền hoàn phải dựa trên phần lượng đủ điều kiện, giá đã chốt, ưu đãi đã phân bổ và các thành phần được hoàn theo chính sách ca đó.

### 4.2. Lượng giữ không phải lượng đã giao

Cần tách ít nhất các ý nghĩa nghiệp vụ: lượng khách muốn mua, lượng tạm giữ, lượng đã cam kết, lượng đã giao, lượng đã dành cho trả hàng và lượng đã được chấp nhận trả. Không nhất thiết là sáu cột bắt buộc nhưng không được làm mất các ý nghĩa này.

Khi chuyển một giữ tạm thành phân bổ của chính đơn đó, không trừ khả dụng thêm một lần như thể nhận đơn mới. Khi hủy hoặc hết hạn, không cộng lại một lượng đã được giải phóng trước đó. Với nguồn dùng chung giữa hàng lẻ và bộ, mọi cách bán phải cùng tiêu thụ đúng nguồn gốc thay vì có hai lượng tồn độc lập giả.

Lượng được nhận mới phải kiểm tra theo số lượng yêu cầu, không chỉ theo điều kiện `khả dụng > 0`. Còn 1 chiếc không cho phép nhận 2 chiếc. Nếu cho bán thiếu hoặc đặt trước phần còn lại, phải nêu cơ chế và cam kết tương ứng, không âm thầm đổi cách đáp ứng.

### 4.3. Thanh toán chưa rõ phải được theo dõi như một việc còn mở

Giả định thanh toán chỉ được khởi tạo sau khi giữ nguồn thành công. Tuy nhiên kết quả thu có thể tới sau khi giữ đã hết hạn. Không được từ việc “nguồn hiện tại không còn” kết luận tiền cũng chưa thu, hoặc tự giữ vượt nguồn để hợp thức hóa một khoản tiền đến muộn.

Cần xác minh giao dịch gốc và chọn nhánh đã công bố: kiểm tra khả năng đáp ứng lại, trao đổi phương án thay thế nếu có thẩm quyền, hoặc tạo nghĩa vụ hoàn phù hợp. Khi hoàn chưa có bằng chứng thành công, vẫn là đang hoàn/chờ xác minh; không thông báo khách đã nhận tiền.

Mã nhận diện yêu cầu không phải lý do bỏ kiểm tra quyền. Mỗi lần khách truy vấn hoặc gửi lại vẫn cần quyền đối với giao dịch; kết quả cũ chỉ được trả trong đúng phạm vi. Cùng mã nhưng nội dung thay đổi phải bị phát hiện xung đột theo thiết kế, không sửa âm thầm đơn gốc.

## 5. Ví dụ hoàn chỉnh: trang đang mở, chiếc cuối và trả một phần

### 5.1. Dữ kiện và chính sách giả định

Cửa hàng Nắng bán trên website, giao tới địa chỉ nội thành đã chọn. Tại thời điểm bắt đầu:

| Dòng | Mặt hàng | Lượng khách chọn | Đơn giá | Xuất bản/được phép bán | Nguồn khả dụng trước ca |
|---|---|---:|---:|---|---:|
| L1 | Cốc xanh C-X, 350 ml | 2 chiếc | 250.000 đồng/chiếc | Có/Có | 3 chiếc |
| L2 | Bình P, 500 ml | 1 chiếc | 400.000 đồng/chiếc | Có/Có | 1 chiếc |

Chính sách của riêng ca này:

- Chỉ nhận đơn khi giữ đủ cả hai dòng; không chốt một phần tự động.
- Giá đã gồm các khoản phải trả cho hàng trong ví dụ, không có thuế/phí bổ sung khác ngoài phí giao đã nêu.
- C-X được giảm 10% tiền hàng; P không thuộc phạm vi giảm. Không có mã toàn giỏ hoặc mức trần.
- Phí giao 40.000 đồng cho đơn; không hoàn phí giao trong nhánh khách tự trả một cốc sau khi đã nhận đủ.
- Giữ tạm có hiệu lực 10 phút. Chỉ khởi tạo thu sau giữ thành công; một yêu cầu đặt thuộc một khách và một nội dung giỏ xác định.
- Khi yêu cầu trả một phần được chấp nhận, không tính lại ưu đãi của hàng giữ lại. Mỗi cốc có giảm bằng nhau. Yêu cầu trả/hoàn phải tính cả phần lượng và tiền đang dành cho hồ sơ chưa xong.
- Luồng chính giả định thanh toán thành công trong thời hạn, giao đủ và yêu cầu trả cốc được chấp nhận theo chính sách đã chốt.

### 5.2. Bản chốt tiền có thể kiểm chứng

| Thành phần | Trước giảm | Giảm được áp dụng | Tiền khách trả |
|---|---:|---:|---:|
| L1: 2 C-X | 500.000 | 50.000 | 450.000 |
| L2: 1 P | 400.000 | 0 | 400.000 |
| Tiền hàng | 900.000 | 50.000 | 850.000 |
| Phí giao | 40.000 | 0 | 40.000 |
| **Tổng** | **940.000** | **50.000** | **890.000** |

Mỗi cốc thực trả `450.000 / 2 = 225.000 đồng`. Nếu chấp nhận trả 1 cốc theo chính sách trên, quyền hoàn của ca đó là **225.000 đồng**, không phải giá niêm yết 250.000 đồng và không phải một phần tùy ý của tổng đơn.

Sau khi hoàn thành hoàn tiền, thu ròng còn **665.000 đồng**. Kiểm tra độc lập: `225.000` cho cốc giữ lại + `400.000` cho bình + `40.000` phí giao = `665.000 đồng`. Quyền trả cốc còn lại cần xét theo điều kiện và phần lượng chưa bị dành cho hồ sơ khác, không bị xóa chỉ vì dòng từng có một lần hoàn.

### 5.3. Nhật ký đầu-cuối và kết quả phải có

| Mốc | Bằng chứng/sự kiện | Hàng và điều kiện | Tiền và thông tin khách |
|---|---|---|---|
| E1 | Khách xem C-X và P | Trang được xuất bản; quan sát khả dụng chưa tạo giữ | Giá và điều kiện hiện tại là thông tin trước mua |
| E2 | Khách tạo bản giỏ V7 | L1=2, L2=1, đúng quy cách và chào bán | Bản tính 890.000 đồng được trình bày rõ |
| E3 | Khách gửi R-71 | Kiểm tra lại xuất bản, quyền bán, giá, ưu đãi và lượng theo V7 | Chưa kết luận đã thu tiền |
| E4 | R-71 giữ thành công | Giữ 2 C-X và chiếc P cuối; khả dụng nhận mới tương ứng còn 1 C-X và 0 P | Đủ điều kiện đi tiếp theo chính sách toàn giỏ |
| E5 | Tạo đơn O-71 và giao dịch thu | Bản chốt đơn lưu phạm vi đã được chấp nhận; phân bổ không được trừ lần hai | Khách theo dõi đúng một giao dịch 890.000 đồng |
| E6 | Cổng xác nhận thu thành công | Không đổi trạng thái giao chỉ từ bằng chứng tiền | Đã thu 890.000 đồng đúng một lần |
| E7 | Website ngừng xuất bản P | P không nhận giao dịch website mới; phân bổ P của O-71 vẫn thuộc O-71 | Đơn cũ vẫn tra cứu được theo quyền; không tính lại tiền |
| E8 | Kho giao và khách nhận đủ | L1 đã giao 2, L2 đã giao 1; đóng nghĩa vụ giao theo bằng chứng | Đơn không còn giao thiếu nhưng hậu mãi vẫn có thể phát sinh |
| E9 | Khách yêu cầu trả 1 C-X | Xét đúng L1, lượng 1 chưa nằm trong hồ sơ khác | Quyền hoàn dự kiến 225.000, không liên quan việc P bị gỡ trang |
| E10 | Duyệt và khởi tạo hoàn RFD-71 | Dành phần lượng 1 và tiền tương ứng; không làm cốc trả tự thành hàng bán được | Đang hoàn 225.000, chưa gọi là đã hoàn |
| E11 | Kết quả hoàn thành hợp lệ | L1 đã trả 1/2; P và cốc còn giữ không bị thay đổi sai | Đã hoàn 225.000 một lần; thu ròng 665.000 đồng |

Sản phẩm BA bàn giao không chỉ là nhật ký. Cần có bảng điều kiện cho mỗi dòng, điểm chấp nhận của giỏ, bản tính tiền, chính sách giữ/nhả, ánh xạ sự kiện tài chính và bộ tiêu chí cho các nhánh thất bại.

### 5.4. Vì sao cần các quyết định này?

1. **Tách xuất bản khỏi nghĩa vụ đơn cũ:** việc gỡ P chặn bán mới nhưng không làm mất dữ liệu để giao và giải thích đơn O-71.
2. **Giữ chiếc cuối ở nguồn có thẩm quyền:** trang của nhiều khách có thể cùng hiển thị “còn hàng”; chỉ một phân bổ hợp lệ được phép lấy chiếc P cuối.
3. **Chốt tiền theo dòng và đơn vị:** khi trả một cốc có thể chứng minh chính xác 225.000 đồng thay vì tính một tỷ lệ không rõ trên tổng tiền.
4. **Chọn chính sách toàn giỏ trước khi xử lý thất bại:** tránh thành công mập mờ khi C-X giữ được nhưng P không còn.
5. **Tách duyệt hoàn khỏi kết quả hoàn:** vừa ngăn thông báo sai, vừa bảo vệ hạn mức lượng/tiền khi hồ sơ còn đang xử lý.

### 5.5. Các nhánh ngoại lệ độc lập

**Nhánh A — Khách khác giữ chiếc P trước R-71.** R-71 không được nhận thành công toàn giỏ. Nếu đã giữ tạm 2 C-X, phải xử lý giải phóng đúng phần đó theo quy trình. Khách có thể sửa giỏ, nhưng bản giỏ mới và tổng tiền mới phải được xác nhận; không tự tạo O-71 chỉ còn C-X rồi vẫn thu 890.000 đồng.

**Nhánh B — P bị ngừng xuất bản trước khi R-71 được chấp nhận.** Chính sách website của ví dụ chặn giao dịch mới này dù còn chiếc P trong kho. Không dùng bản trang khách vừa xem để vượt điều kiện hiện tại. Nếu thay đổi xảy ra sau điểm chấp nhận thì theo luồng đơn cũ ở E7, không áp nhánh B hồi tố.

**Nhánh C — Địa chỉ chuyển ra vùng không phục vụ P.** Giữ nguyên lựa chọn hợp lệ để khách hiểu ảnh hưởng, nhưng đánh giá lại điều kiện giao và tiền. Tồn còn không đủ để kết luận được bán. Không thu theo địa chỉ cũ rồi âm thầm chuyển sang địa chỉ mới chưa được cửa hàng chấp nhận.

**Nhánh D — Thu tiền được xác nhận sau khi giữ hết hạn.** Không tự lấy lại chiếc P nếu nó đã thuộc đơn khác. Theo chính sách giả định cho nhánh này, cửa hàng không đáp ứng được toàn giỏ và phải hoàn đầy đủ khoản đã thu 890.000 đồng, không giữ phí giao cho một đơn không thực hiện. Chỉ tạo một nghĩa vụ hoàn cho khoản thu đó; theo dõi kết quả tới cuối. Đây là nhánh riêng, không cộng thêm vào hoàn 225.000 của luồng chính.

**Nhánh E — Cùng R-71 được gửi lại hoặc thay nội dung.** Cùng khách, cùng mã và cùng nội dung được nối về giao dịch gốc, kể cả giao dịch đang chờ hoặc đã bị từ chối; không giữ và thu mới. Cùng mã nhưng đổi L2 thành 2 bình phải trả xung đột theo thiết kế. Muốn thay giỏ cần một yêu cầu mới hợp lệ, và vẫn kiểm tra khả dụng thực tế.

## 6. Tiêu chí nghiệm thu trọng yếu

Các tiêu chí sau sử dụng đúng chính sách website và dữ kiện ví dụ, không phải quy tắc mặc định cho mọi cửa hàng.

### AC1 — Xuất bản không tự cấp quyền mua

**Given** một chào bán đang được xuất bản nhưng địa chỉ khách không thuộc vùng được bán/giao của chào bán đó, **When** khách chốt đơn, **Then** dòng bị chặn theo điều kiện địa chỉ; tồn dương hoặc việc trang còn truy cập được không làm kết quả trở thành hợp lệ.

### AC2 — Tồn dương không thay điều kiện kênh

**Given** đèn D chưa được xuất bản lên website, cờ thương mại đã bật và kho còn 8 chiếc, **When** một yêu cầu website dùng đường dẫn hoặc bản trang cũ để mua D, **Then** yêu cầu không được nhận qua luồng website công khai theo chính sách của ca này; không có đơn thành công hoặc khoản thu ngoài quyền đã định.

### AC3 — Kiểm tra đủ lượng, không chỉ kiểm tra còn hàng

**Given** C-X có 1 chiếc khả dụng, không cho đặt trước hoặc bán vượt, **When** khách yêu cầu 2 chiếc, **Then** không chấp nhận lượng 2; hệ thống trình bày kết quả để khách sửa hoặc dừng theo chính sách, không tự lấy biến thể khác bù vào.

### AC4 — Hai khách tranh chiếc cuối

**Given** P còn đúng 1 chiếc khả dụng và hai khách độc lập cùng mua 1 chiếc, **When** hai yêu cầu được xử lý, **Then** tổng giữ hợp lệ cho P không vượt 1 chiếc; chỉ giao dịch có phân bổ thành công được tiếp tục theo luồng cần giữ hàng. Một lần xem trang trước không tạo ưu tiên nếu không có chính sách giữ tương ứng.

### AC5 — Gửi lại không nhân tác động

**Given** R-71 đã có kết quả hoặc đang xử lý, **When** đúng khách gửi lại cùng mã và nội dung V7, **Then** hệ thống trả kết quả/tiến độ của giao dịch gốc, không tạo đơn, giữ thêm 2 C-X/1 P hoặc khởi tạo khoản thu mới. Cùng mã khác nội dung bị phát hiện xung đột.

### AC6 — Gỡ trang sau chấp nhận không làm mất đơn

**Given** O-71 đã được chấp nhận với phân bổ hợp lệ, **When** P bị ngừng xuất bản để chặn bán mới, **Then** đơn và bản chốt P vẫn có thể được tra cứu theo quyền; không tự xóa dòng, nhả phân bổ hoặc tính lại giá chỉ vì đổi trạng thái xuất bản.

### AC7 — Hoàn một phần dựa trên bản chốt

**Given** O-71 đã giao đủ và yêu cầu trả 1 C-X được chấp nhận theo luồng chính, **When** tính quyền hoàn, **Then** tiền hàng được hoàn là 225.000 đồng, phí giao hoàn 0 đồng trong nhánh này; không đổi trạng thái P hoặc lấy giá hiện tại để tính lại. Gửi lại cùng yêu cầu không tạo khoản hoàn thứ hai cho cùng phần lượng.

### AC8 — Giữ hết hạn không xóa khoản thu muộn

**Given** giữ của R-71 hết hạn, chiếc P đã được phân bổ hợp lệ cho đơn khác và sau đó xác nhận thu 890.000 đồng của R-71 tới, **When** xử lý kết quả muộn, **Then** không lấy hàng của đơn khác hoặc tạo giữ vượt nguồn; ghi nhận khoản thu và một nghĩa vụ hoàn 890.000 theo nhánh D. Chưa có kết quả hoàn thành thì không thông báo đã hoàn.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch | Cách sửa cụ thể |
|---|---|---|
| Dùng một cờ “active” cho cả trang, quyền bán và tồn | Không biết vì sao trang thấy được nhưng không mua được; thay đổi một mục làm sai mục khác | Lập ba kết quả theo đúng phạm vi, rồi mô tả điều kiện cuối của kênh và điểm chấp nhận |
| Thấy tổng tồn dương là bật mua cho mọi biến thể | Bán nhầm màu/cỡ, nhận lượng không có hoặc dùng nguồn của nhà bán khác | Kiểm tra đúng biến thể, chào bán, lượng và nguồn phục vụ ngữ cảnh |
| Có 1 chiếc nên nhận mọi yêu cầu có lượng dương | Nhận 2 chiếc dù chỉ còn 1 | So sánh lượng cần dành với khả dụng và chính sách nhận thiếu/đặt trước đã công bố |
| Lấy trang bộ nhớ đệm làm quyền chấp nhận | Chốt theo điều kiện đã hết hiệu lực | Đánh giá lại tại mốc có thẩm quyền, trình bày thay đổi và yêu cầu xác nhận khi cần |
| Không giữ được P nhưng vẫn thu toàn giỏ cũ | Khách trả tiền cho phần không được cửa hàng nhận bán | Chọn chính sách toàn giỏ/chốt phần trước; xử lý phân bổ và tiền theo kết quả đó |
| Gỡ sản phẩm là xóa dòng mọi đơn cũ | Mất lịch sử, không giao được và không tính được hoàn | Tách chặn bán mới khỏi duy trì nghĩa vụ cũ; giữ bản chốt và quyền tra cứu phù hợp |
| Mã giảm không đạt thì cấm bán luôn | Chặn nhầm một giao dịch có thể mua ở giá khác | Tách quyền mua khỏi quyền ưu đãi; tính lại và xin xác nhận nếu chính sách cho phép |
| Giữ hết hạn thì bỏ qua kết quả thu đến muộn | Khách đã mất tiền nhưng hệ thống coi chưa có giao dịch | Đối soát theo giao dịch gốc, xử lý nghĩa vụ đáp ứng/hoàn và chống tin lặp |
| Hoàn một cốc theo giá niêm yết hoặc chỉ kiểm tiền đã hoàn xong | Hoàn vượt tiền thực trả hoặc hai yêu cầu cùng dành một phần lượng | Dùng giá/phân bổ đã chốt, kiểm cả lượng và tiền đã dành cho hồ sơ đang xử lý |

## 8. Bài thực hành

Các bài là những ca độc lập. Không cộng số tiền hay phân bổ của bài này vào bài khác, và không giả định mọi trạng thái xuất bản có cùng chính sách với mọi kênh.

### Bài 1 — Đọc ba điều kiện theo ngữ cảnh

Một website yêu cầu đồng thời: đã xuất bản trên website, đủ điều kiện bán cho địa chỉ khách, và giữ đủ lượng hàng sẵn sàng giao. Không bán vượt, không đặt trước. Một khách yêu cầu 2 chiếc mỗi mặt hàng:

| Mặt hàng | Xuất bản website | Địa chỉ được bán/giao | Khả dụng đúng mặt hàng |
|---|---|---|---:|
| A | Có | Có | 3 |
| B | Có | Không | 6 |
| C | Không | Có | 4 |
| D | Có | Có | 1 |

Hãy lập kết quả từng dòng, nêu điều kiện nào thất bại và thông tin cần giải thích cho khách. Sau đó xét hai chính sách: toàn giỏ hoặc không, và cho khách xác nhận lại phần hợp lệ. Chưa có giữ hàng hoặc thanh toán phát sinh trong đầu vào.

### Bài 2 — Tính quyền hoàn khi điều kiện bán mới đổi

Đơn đã chấp nhận có 3 cốc giá 200.000 đồng/chiếc, giảm 10% tiền hàng chia đều theo chiếc, phí giao 30.000 đồng. Khách đã trả đủ, nhận đủ. Sau đó cốc bị ngừng xuất bản và giá công bố mới của một phiên bản thay thế là 230.000 đồng/chiếc. Chính sách của đơn cũ: chấp nhận trả 1 cốc, không tính lại giảm của phần giữ lại, không hoàn phí giao; chưa có yêu cầu trả hoặc hoàn nào khác.

Hãy tính tổng đã thu, quyền hoàn của 1 cốc, thu ròng sau khi hoàn xong và số lượng cốc còn giữ. Nêu ba thông tin phải lấy từ đơn cũ, không lấy từ trạng thái hoặc giá danh mục hiện tại. Khi thao tác hoàn đã gửi nhưng chưa có kết quả cuối, hãy phân biệt con số quyền hoàn và tiền đã hoàn thành.

### Bài 3 — Thiết kế ca chiếc cuối và tiền về muộn

Mặt hàng K có 1 chiếc khả dụng, giá 500.000 đồng, không giảm/phí khác. Hai yêu cầu độc lập R-A và R-B của hai khách cùng mua 1 chiếc. R-A giữ thành công trong 5 phút, khởi tạo thanh toán nhưng chưa có kết quả. Theo chính sách đã cho, khi hết hạn chưa xác nhận thu thì giữ được nhả. R-B sau đó giữ hợp lệ và được chấp nhận. Sau lúc này, kết quả thu 500.000 của R-A mới được xác nhận. Cửa hàng không còn nguồn đáp ứng khác và không đề xuất thay thế; chính sách là hoàn đầy đủ cho R-A.

Hãy lập bảng trạng thái hàng, tiền và nghĩa vụ của hai yêu cầu tại thời điểm kết quả thu muộn đến. Đề không cho kết quả tiền của R-B, không được tự suy ra. Viết ba tiêu chí nghiệm thu cho: nhả giữ bị gửi lặp, kết quả thu R-A bị gửi lặp, khách A gửi lại R-A với nội dung không đổi. Nêu vì sao không thể kết luận “R-A thất bại nên chưa thu gì”.

### Bài 4 — Bảo vệ quyền hoàn khi nhiều hồ sơ cùng mở

Một đơn độc lập đã giao đủ, gồm 3 chiếc M giá 120.000 đồng/chiếc và 1 chiếc N giá 200.000 đồng. M được giảm 10% tiền hàng, sau đó được phân bổ thêm ưu đãi toàn giỏ 24.000 đồng chỉ cho 3 chiếc M, chia đều; N không được giảm. Phí giao 30.000 đồng. Không có thuế hoặc phí khác. Khách đã thanh toán đủ theo bản chốt này. Luồng mua mới trên website yêu cầu đang xuất bản và có đủ lượng khả dụng; không cho đặt trước hoặc bán vượt.

Chính sách của đơn: cho trả từng chiếc M, giữ nguyên phân bổ giảm đã chốt, không tính lại ngưỡng ưu đãi khi trả và không hoàn phí giao. Hiện tại 1 chiếc M đã trả và hoàn thành hoàn tiền. Hồ sơ H2 đã được chấp nhận cho 1 chiếc M khác, đang dành lượng và tiền nhưng chưa có kết quả hoàn. Chưa có hồ sơ nào khác. M vừa bị ngừng xuất bản, còn N vẫn xuất bản nhưng khả dụng cho giao dịch mới bằng 0. Khách gửi yêu cầu mới H3 muốn trả 2 chiếc M. Mọi điều kiện trả khác đều đạt; không được nhận chồng phần lượng đã dành và không tự giảm lượng yêu cầu thay khách.

Hãy bàn giao bốn đầu ra:

1. Bản tính tổng đã thu, tiền thực trả mỗi M và bảng đối chiếu phần đã hoàn, đang dành, còn có thể nhận hồ sơ mới của dòng M.
2. Kết quả cho H3 và lựa chọn cần khách xác nhận; phân biệt tác động của trạng thái M/N tới đơn mới và tới nghĩa vụ đơn cũ.
3. Nếu khách xác nhận H3 chỉ trả 1 chiếc M, tính tổng tiền đã hoàn thành hiện tại, tổng tiền đang dành chờ hoàn và thu ròng dự kiến sau khi cả H2/H3 hoàn thành. Không gọi tiền đang dành là tiền đã hoàn.
4. Hai tiêu chí Given–When–Then: H2 chưa xong nhưng H3 đòi 2 chiếc, và kết quả hoàn H2 được gửi lặp sau thành công. Tiêu chí phải giữ được cả giới hạn lượng lẫn tiền.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** A đạt các điều kiện quan sát và có thể tiếp tục tranh quyền giữ 2 chiếc; chưa được nói đã chấp nhận chỉ từ bảng. B thất bại điều kiện địa chỉ dù tồn 6; cần nói rõ không đáp ứng phương án giao đã chọn. C chưa xuất bản trong kênh này, nên không nhận qua website theo chính sách. D thiếu lượng vì cần 2 nhưng chỉ có 1; không được tự nhận 2 hoặc đổi sang mặt hàng khác.

Với chính sách toàn giỏ, chưa có giỏ được chấp nhận vì B/C/D đều không đạt; không có khoản thu hoặc giữ phải suy đoán từ đầu vào. Với chính sách chốt phần hợp lệ, có thể trình bày chỉ A hoặc những điều chỉnh khách được phép chọn, tính lại giá/phí/ưu đãi nếu phát sinh và yêu cầu xác nhận. Việc A đạt không cho phép tự tạo đơn phần A khi khách chưa đồng ý.

**Bài 2:** Tiền hàng trước giảm là `3 × 200.000 = 600.000`; giảm `60.000`; tiền hàng thực trả `540.000`; tổng đã thu **570.000 đồng**. Mỗi cốc có tiền hàng thực trả **180.000 đồng**. Quyền hoàn 1 cốc là **180.000**, phí giao hoàn 0. Sau khi hoàn xong, thu ròng **390.000 đồng** = 2 cốc còn giữ × 180.000 + 30.000 phí giao.

Ba căn cứ phải lấy từ đơn cũ gồm cấu hình/quy cách và lượng đã giao, giá cùng phân bổ giảm đã chấp nhận, chính sách hậu mãi áp dụng cho lần mua đó. Việc ngừng xuất bản không xóa nghĩa vụ cũ; giá 230.000 của phiên bản thay thế không phải căn cứ hoàn. Khi đang xử lý hoàn, quyền hoàn là 180.000 nhưng tiền hoàn đã hoàn thành của ca vẫn là 0 nếu chưa có bằng chứng thành công; phải giữ nghĩa vụ đang mở và phần lượng/tiền đã dành để không nhận hoàn chồng.

**Bài 3:** Tại thời điểm kết quả thu muộn tới:

| Yêu cầu | Hàng | Tiền và nghĩa vụ |
|---|---|---|
| R-A | Giữ cũ đã nhả, không còn phân bổ K | Đã xác nhận thu 500.000; một nghĩa vụ hoàn 500.000 đang cần thực hiện/theo dõi. Chưa có bằng chứng hoàn thì chưa ghi đã hoàn |
| R-B | Đang có phân bổ hợp lệ của chiếc K theo dữ kiện | Chưa biết kết quả tiền; không suy đã thu hoặc phải hoàn |

Có thể viết: (1) **Given** giữ R-A đã được nhả một lần, **When** cùng sự kiện hết hạn được nhận lại, **Then** không tăng khả dụng thêm chiếc thứ hai và không tác động phân bổ R-B. (2) **Given** khoản thu R-A đã được nhận diện và tạo nghĩa vụ hoàn, **When** kết quả thu đó đến lặp, **Then** không cộng thu lặp hoặc tạo nghĩa vụ/khoản hoàn mới ngoài khoản gốc; vẫn theo dõi một nghĩa vụ đến kết quả. (3) **Given** R-A thuộc khách A và nội dung gốc không đổi, **When** A gửi lại cùng yêu cầu, **Then** trả lại tiến độ giao dịch gốc, không giữ chiếc của R-B hoặc thu mới.

R-A không được đáp ứng hàng nhưng khoản thu đã có bằng chứng là một sự kiện độc lập. Gọi toàn bộ yêu cầu là “thất bại” không được làm mất số tiền đã thu và nghĩa vụ hoàn. Nhả giữ, thu tiền và hoàn tiền là những tác động khác nhau, phải liên kết nhưng không dùng kết quả của tác động này để suy diễn tác động kia chưa từng xảy ra.

**Bài 4:** Tiền M trước giảm là `3 × 120.000 = 360.000`; giảm theo dòng `36.000`; giảm giỏ phân bổ `24.000`; M thực trả `300.000`, tương đương **100.000 đồng/chiếc**. Tổng đã thu là `300.000 + 200.000 + 30.000 = 530.000 đồng`.

| Phần quyền của dòng M trước xử lý H3 | Lượng | Tiền theo bản chốt |
|---|---:|---:|
| Đã trả và đã hoàn thành hoàn tiền | 1 | 100.000 |
| Đang dành cho H2, chưa hoàn thành | 1 | 100.000 |
| Chưa trả và chưa dành cho hồ sơ nào | 1 | 100.000 |
| Tổng của dòng M đã giao/thực trả | 3 | 300.000 |

H3 yêu cầu 2 nhưng chỉ còn **1 chiếc/100.000 đồng** chưa bị sử dụng hoặc dành. Không chấp nhận H3 với lượng 2; có thể trình bày tối đa 1 để khách xác nhận, chưa tạo hồ sơ thành công cho lượng đã tự sửa. Tính mỗi phần riêng vì kiểm tiền đã hoàn thành mà bỏ tiền đang dành sẽ thấy nhầm còn 200.000 và nhận chồng chiếc thuộc H2.

M ngừng xuất bản chặn nhận mua mới trong luồng website đã nêu, không xóa quyền trả của đơn cũ. N vẫn xuất bản nhưng không có khả dụng thì chưa nhận mua lượng dương theo cách bán hàng sẵn có; trạng thái này không sửa dòng N đã giao hay lấy tiền N làm hạn mức hoàn M. Các điều kiện mới không thay chính sách trả đã cho của đơn cũ.

Sau khi khách xác nhận H3 lượng 1 và hồ sơ được chấp nhận, hiện tại đã hoàn thành **100.000 đồng**, đang dành chờ hoàn **200.000 đồng** cho H2/H3. Thu ròng hiện tại theo tiền hoàn thành là `530.000 − 100.000 = 430.000 đồng`; thu ròng dự kiến sau hai hồ sơ thành công là `530.000 − 300.000 = 230.000 đồng`, bằng N 200.000 + phí giao 30.000. Không ghi ngay đã hoàn 300.000 khi H2/H3 còn chờ kết quả.

- **Given** M đã giao 3, đã trả/hoàn 1 và H2 đang dành 1, **When** H3 xin trả 2, **Then** không chấp nhận lượng 2 hoặc nghĩa vụ hoàn 200.000; chỉ đưa phương án 1/100.000 để khách xác nhận, không lấy lại phần dành của H2. Sau chấp nhận phương án mới, tổng lượng đã trả và đang dành không vượt 3, tổng tiền đã hoàn và đang dành không vượt 300.000 của M.
- **Given** H2 đã hoàn thành 100.000 cho đúng 1 chiếc và H3 đang có phần dành riêng, **When** cùng kết quả hoàn H2 đến lại, **Then** giữ đúng một lần hoàn 100.000 và một lần ghi nhận trả 1 của H2; không giảm phần dành H3 hoặc mở thêm quyền trả. Tổng các phần của M vẫn đối chiếu đúng 3 chiếc/300.000 đồng.

</details>

## 9. Câu hỏi tự kiểm tra

1. Vì sao một sản phẩm đang xuất bản và có tồn dương vẫn có thể không được nhận mua tại địa chỉ khách chọn?
2. Khách thêm 2 chiếc vào giỏ có đồng nghĩa cửa hàng đã giữ 2 chiếc không? Cần bằng chứng nào để khẳng định có giữ?
3. Khi khách mua được nhưng không đủ điều kiện dùng mã giảm, có nhất thiết chặn mua không? Cần quyết định thêm điều gì?
4. Vì sao chuyển giữ tạm thành phân bổ của chính đơn đó không được trừ khả dụng thêm một lần?
5. Cùng mã yêu cầu được gửi lại với lượng khác có được coi là thao tác thử lại bình thường không?
6. Khi xét hoàn một phần, vì sao phải kiểm cả hồ sơ đang dành lượng/tiền, không chỉ khoản hoàn đã thành công?

<details>
<summary>Đáp án và giải thích câu hỏi tự kiểm tra</summary>

1. **Ba điều kiện có phạm vi khác nhau.** Xuất bản cho biết thông tin được phát hành, tồn dương cho biết một nguồn có lượng; cả hai không cấp quyền bán/giao cho địa chỉ cụ thể. Cần kiểm điều kiện nơi nhận và nguồn thực sự phục vụ giao dịch.
2. **Không mặc định có giữ.** Giỏ có thể chỉ lưu lựa chọn. Muốn khẳng định có giữ phải có kết quả dành đúng nguồn, lượng, giao dịch và thời hạn theo chính sách; ảnh trang hoặc nút thêm giỏ không thay bằng chứng này.
3. **Không nhất thiết chặn mua.** Cần biết điều kiện đó là quyền mua hay chỉ quyền ưu đãi. Nếu được mua ở giá khác thì phải tính lại đúng phần ảnh hưởng và lấy xác nhận cần thiết, không thu âm thầm theo giá mới.
4. **Đây là chuyển nghĩa của cùng lượng đã dành, không phải tiêu thụ mới.** Trừ thêm sẽ làm mất lượng khả dụng giả và có thể khiến hệ thống báo hết hàng dù nguồn chưa bị dùng thêm. Phải đối chiếu giữ cũ và phân bổ mới của cùng đơn.
5. **Không.** Cùng mã nhưng nội dung khác phải bị phát hiện xung đột, không sửa đơn gốc hoặc trả kết quả cũ như thể đã đáp ứng lượng mới. Muốn đổi giỏ cần yêu cầu mới hợp lệ và đánh giá điều kiện lại.
6. **Hồ sơ đang mở đã chiếm một phần quyền xử lý.** Bỏ qua phần đang dành có thể cho hai hồ sơ cùng trả một chiếc hoặc cùng hoàn một phần tiền. Cần tách phần đã xong, đang dành và còn lại theo đúng dòng, đồng thời không gọi tiền chờ hoàn là đã hoàn.

</details>

## 10. Checklist nghiệm thu

- [ ] Đã tách xuất bản, quyền bán và khả năng đáp ứng thành ba kết quả có phạm vi rõ, không gom vào một cờ “đang bán”.
- [ ] Mỗi phép đánh giá nhận diện đúng chào bán, biến thể, nhà bán, kênh, khách, địa chỉ, lượng và thời điểm liên quan.
- [ ] Đã chốt trang/giỏ có giữ hàng hay không, điểm bắt đầu giữ, thời hạn, điều kiện nhả và bằng chứng chuyển thành phân bổ.
- [ ] Có kết quả theo dòng và chính sách tổng hợp giỏ; một dòng lỗi không dẫn tới tự bỏ hàng hoặc thu theo tổng cũ.
- [ ] Có tiêu chí cho hai khách mua chiếc cuối bảo đảm tổng giữ hợp lệ không vượt nguồn và người không giữ được không bị báo thành công sai.
- [ ] Giá, ưu đãi và phí có bản chốt truy vết được theo dòng; có cách xin xác nhận khi thay đổi trước chấp nhận.
- [ ] Cùng yêu cầu gửi lại không nhân đơn, lượng giữ, khoản thu hoặc khoản hoàn; cùng mã khác nội dung được phát hiện xung đột.
- [ ] Đã phân biệt ngừng nhận bán mới với giao, tra cứu và hậu mãi của đơn đã được chấp nhận.
- [ ] Khoản thu muộn sau hết giữ có nghĩa vụ đáp ứng/hoàn rõ, không chiếm nguồn của đơn khác hoặc bỏ quên tiền đã thu.
- [ ] Trả một phần dùng giá/phân bổ của đơn cũ và kiểm cả lượng/tiền đã xử lý lẫn đang dành; tiền đang hoàn chưa được báo là đã hoàn.
- [ ] Các ca kiểm có cả kết quả khách nhìn thấy, biến động hàng/tiền và phép đối chiếu tổng, không chỉ kiểm một nhãn trạng thái.

## 11. Ghi nhớ khi bàn giao yêu cầu

“Đã xuất bản” trả lời về thông tin được phát hành trong một phạm vi. “Được phép bán” trả lời về quyền nhận cam kết cho một giao dịch cụ thể. “Có hàng” phải được diễn giải theo lượng, nguồn và phương thức đáp ứng thực tế, không dừng ở một con số tồn tổng.

Khi bàn giao, BA cần chỉ rõ điểm chấp nhận, bằng chứng và lý do từ chối của từng dòng; chính sách tổng hợp giỏ; mốc giữ/nhả; căn cứ tiền đã chốt; và cách tiếp tục theo dõi nghĩa vụ cũ sau thay đổi bán mới. Một mô tả chỉ đúng khi trang và thanh toán đều phản hồi ngay vẫn chưa bao phủ được chiếc cuối, yêu cầu gửi lại hoặc khoản hoàn còn đang xử lý.

## 12. Tài liệu tham khảo

Các nguồn dưới đây minh họa cách một số nền tảng tách các khái niệm liên quan; không thay thế chính sách đã xác nhận của cửa hàng và không biến giả định của bài thành mặc định chung.

- [Shopify Developer Documentation — Publication](https://shopify.dev/docs/api/admin-graphql/latest/objects/Publication): Tham khảo phạm vi phát hành sản phẩm/bộ sưu tập tới kênh, giúp phân biệt việc xuất hiện trên kênh với các điều kiện khác của giao dịch.
- [commercetools Documentation — Inventory](https://docs.commercetools.com/api/projects/inventory): Tham khảo quản lý lượng theo SKU và kênh cung ứng, cùng các giá trị tồn và khả dụng để đặt câu hỏi đúng về nguồn đang kiểm tra.
- [Stripe Documentation — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tham khảo cơ chế nhận diện thao tác gửi lại và so sánh tham số; cần đặc tả chống tác động lặp cho toàn giao dịch thương mại, không chỉ dựa vào một lần gọi thanh toán.
- [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tham khảo hoàn toàn phần/một phần và tình trạng hoàn còn chờ, hỗ trợ phân biệt quyết định hoàn với bằng chứng khoản hoàn đã có kết quả.
