# Xác định dữ liệu giữ lại và dữ liệu phải tính lại khi mở giỏ cũ

> **Trọng tâm bài học:** Phân loại dữ liệu giỏ cũ thành ý định cần giữ, điều kiện cần kiểm tra, kết quả cần tính lại và cam kết phải đối chiếu để khách tiếp tục đúng lựa chọn. **Nguyên tắc cốt lõi:** Lưu được một giá trị không có nghĩa còn quyền dùng nó; báo giá mới không được xóa ý định, sự đồng ý cũ không được gắn sang bản khác và giỏ mở lại không được viết lại đơn đã chốt.

## Mục tiêu học tập

- Lập ma trận giữ lại, kiểm tra lại, tính lại và dựng lại cho từng dòng giỏ, quyền lợi và phương án giao.
- Tính báo giá hiện hành cùng bản giải thích chênh lệch khi giá, mã và phí thay đổi, kể cả dòng không còn khả dụng.
- Thiết kế đầu ra phân biệt lịch sử đã xem, đánh giá hiện tại, bản được khách đồng ý và kết quả chấp nhận.
- Xử lý hai tab, ý định chưa biết kết quả và cạnh tranh hàng cuối mà không làm mất lựa chọn hoặc nhân cam kết.
- Kiểm chứng tiền hoàn theo bản chốt của từng đơn vị, khoản đang chờ và nhánh thu muộn độc lập với lịch sử giỏ.


## 1. Mở lại giỏ là tiếp tục ý định mua, không phải tiếp tục một cam kết cũ

Khách thêm hai bình nước và một chiếc túi vào giỏ vào thứ Hai, nhìn thấy tổng tiền 930.000đ, rồi quay lại vào thứ Năm. Giá bình đã tăng, mã giảm đã hết hạn và chiếc túi có thể không còn hàng tại nơi giao. Nếu màn hình chỉ lấy giỏ đã lưu để hiển thị, khách nhìn thấy một lời hứa mà cửa hàng chưa chắc thực hiện được. Nếu hệ thống xóa toàn bộ giỏ rồi bắt khách chọn lại, nó đánh mất ý định mua mà chức năng lưu giỏ cần bảo vệ.

Bài toán cần giải là **giữ đúng điều khách đã chọn, nhưng không giả vờ rằng điều kiện bán vẫn còn nguyên**. Người phân tích phải chỉ rõ thông tin nào là ý định, thông tin nào chỉ là kết quả tính ở một thời điểm, thông tin nào được bảo lưu theo một cam kết có hạn và thông tin nào không được đọc lại cho người đang truy cập.

Một giỏ cũ có thể chứa ít nhất bốn lớp dữ liệu:

| Lớp dữ liệu | Ví dụ | Câu hỏi khi mở lại |
|---|---|---|
| Ý định mua | Biến thể màu đen, dung tích 750 ml, số lượng 2, khắc tên AN | Có còn hiểu được và còn đúng người sở hữu không? |
| Dữ kiện bán hiện tại | Sản phẩm còn bán, nhà bán còn hoạt động, địa chỉ nằm trong vùng giao | Có thể phục vụ lựa chọn đó ngay bây giờ không? |
| Kết quả tính | Giá sau giảm, phân bổ mã, phí giao dự kiến | Được tính từ phiên bản nào, còn hiệu lực không? |
| Cam kết hoặc liên kết giao dịch | Báo giá được bảo lưu đến một mốc, chỗ giữ hàng, mã đơn đã chấp nhận | Đã cam kết điều gì, cho ai, còn trong hạn nào? |

“Mở lại” không phải một hành vi đủ rõ để tự kéo dài hạn giỏ, hạn mã, hạn báo giá hoặc hạn giữ hàng. Các hạn đó có thể khác nhau. Một giỏ còn quyền sửa không có nghĩa một báo giá trong giỏ còn dùng để đặt; một giỏ đã chuyển thành đơn cũng không được biến trở lại thành giỏ có thể mua lần nữa chỉ vì trang được tải lại.

Các chính sách và số liệu dưới đây là bộ giả định học tập được nêu rõ cho từng ca. Không coi tên một trạng thái hoặc một chính sách mẫu là quy tắc bắt buộc của mọi cửa hàng.

## 2. Xác định đúng giỏ, đúng chủ thể và đúng phạm vi được tiếp tục

### 2.1. Nhận diện giỏ trước khi định giá lại

Cần phân biệt mã giỏ, mã dòng, mã sản phẩm và mã đơn đã phát sinh. Mã sản phẩm nhận diện hàng trong danh mục; mã dòng nhận diện một lựa chọn mua với các điều kiện cụ thể. Hai dòng có cùng SKU nhưng khác nhà bán, khắc tên hoặc đơn vị bán chưa chắc gộp được khi phục hồi.

Thông tin định danh tối thiểu để tiếp tục có thể gồm:

- Mã giỏ và trạng thái vòng đời hiện tại.
- Chủ thể sở hữu hoặc phạm vi phiên truy cập được phép tiếp tục.
- Phiên bản nội dung đã lưu và mốc sửa cuối hợp lệ.
- Mã dòng ổn định cùng lựa chọn biến thể, đơn vị và cấu hình.
- Quan hệ giữa dòng mua, thành phần combo và quyền quà.
- Liên kết đến ý định đặt và đơn đã được chấp nhận, nếu có.

Không lấy “giỏ gần nhất trên thiết bị này” làm bằng chứng đầy đủ về quyền đọc mọi địa chỉ hoặc quyền lợi của người đã đăng nhập trước đó. Nếu đổi tài khoản, cần quyết định rõ phần nào có thể chuyển như ý định hàng hóa và phần nào phải xét lại theo chủ thể mới. Không sao chép số dư, điểm, mã cá nhân, địa chỉ riêng hoặc bằng chứng đồng ý của chủ thể cũ sang chủ thể mới chỉ vì cùng thiết bị.

### 2.2. Kiểm tra vòng đời trước khi cho sửa hoặc đặt mới

| Tình trạng quan sát được | Có thể trình bày | Không được tự suy ra |
|---|---|---|
| Giỏ còn hoạt động, chưa có đơn | Các lựa chọn cũ và kết quả kiểm tra hiện tại | Mọi dữ liệu đã lưu đều còn hiệu lực |
| Giỏ hết hạn sửa | Bản xem cũ trong phạm vi được phép, hoặc đề nghị tạo giỏ mới từ lựa chọn còn hiểu được | Gia hạn ngầm chỉ vì khách mở trang |
| Giỏ đã chuyển thành đơn | Đường dẫn và kết quả của đơn đã chấp nhận | Tạo đơn thứ hai khi khách bấm lại |
| Yêu cầu đặt trước đó chưa biết kết quả | Trạng thái đang xác minh của đúng ý định | “Chưa thấy đơn” đồng nghĩa thất bại và có thể đặt mới |
| Giỏ bị khóa do bước xử lý đang chạy | Trạng thái cùng hành động được phép | Mở khóa bằng cách tải lại nội dung cũ |
| Giỏ không còn thuộc chủ thể truy cập | Thông báo phù hợp, không lộ dữ liệu riêng | Định giá rồi hiển thị toàn bộ thông tin cũ |

Nếu chính sách cho phép “mua lại từ giỏ đã hết hạn”, phải tạo phạm vi ý định mới hoặc phiên bản mới theo thiết kế đã chốt. Việc sao chép lựa chọn không sao chép chỗ giữ, lượt mã đã dùng, hạn báo giá hay cam kết tiền của lần trước.

### 2.3. Tách thời gian hoạt động và thời gian quan sát

Lưu riêng thời điểm sửa giỏ hợp lệ, thời điểm mở trang, thời điểm kiểm tra điều kiện bán và thời điểm tạo báo giá. Chúng trả lời các câu hỏi khác nhau. Nếu xem giỏ không kéo dài thời hạn theo chính sách, việc cập nhật “lần xem cuối” không được làm lùi hạn hết giỏ. Nếu một phản hồi tính giá được tạo trước khi chương trình kết thúc nhưng đến trình duyệt sau đó, phải kiểm tra hiệu lực tại mốc mà chính sách quy định, không dựa vào lúc phản hồi được nhận để giả định giá đã được bảo lưu.

## 3. Lập ma trận giữ lại, kiểm tra lại, tính lại và dựng lại

Không nên chia dữ liệu chỉ thành “lưu” và “không lưu”. Nhiều giá trị vẫn cần lưu để giải thích lịch sử nhưng không được dùng làm giá trị hiện hành. Một ma trận có hành động, nguồn xác nhận và cách trình bày sẽ dễ nghiệm thu hơn một danh sách tên trường.

| Dữ liệu trong giỏ cũ | Giữ lại để làm gì? | Việc phải làm khi mở lại | Kết quả không được làm ngầm |
|---|---|---|---|
| Mã dòng và mã lựa chọn mua | Theo dõi đúng ý định qua các lần cập nhật | Xác nhận đối tượng còn tồn tại và thuộc phạm vi giỏ | Chuyển sang SKU khác có tên gần giống |
| Biến thể, cấu hình, nội dung cá nhân hóa | Bảo toàn hàng khách định mua | Kiểm tra cấu hình còn được hỗ trợ, giá phụ thu và khả năng thực hiện | Bỏ khắc tên hoặc đổi màu để dòng hợp lệ |
| Số lượng yêu cầu | Bảo toàn lượng khách muốn mua | So với bước lượng, tối thiểu/tối đa và khả dụng hiện tại | Tự giảm từ 3 xuống 1 rồi coi khách đã đồng ý |
| Trạng thái chọn mua | Phân biệt phần định thanh toán và phần để lại | Kiểm tra lựa chọn còn hợp lệ; tái tính trên đúng tập được chọn | Bổ sung dòng chưa chọn để đủ ngưỡng mã |
| Nhà bán, chào bán, điều kiện giao | Giữ đối tác và điều kiện có ý nghĩa với khách | Xác nhận chào bán còn hợp lệ và cùng phạm vi | Chuyển nhà bán hoặc kiểu hàng mà không hỏi |
| Đơn giá, phụ thu đã nhìn thấy | Làm cơ sở so sánh trước/sau | Lấy giá hiện hành hoặc áp dụng đúng cam kết bảo lưu hợp lệ | Coi giá cũ là giá phải thu không có căn cứ |
| Mã khách đã nhập | Giải thích khách đã yêu cầu dùng gì | Xét lại hạn, chủ thể, phạm vi, ngưỡng, lượt và cộng hưởng | Xóa dấu vết mã hết hạn rồi không nói vì sao tiền tăng |
| Ưu đãi tự động đã áp dụng | So sánh với quyền mới | Xét lại phiên bản chương trình và tập dòng hợp lệ | Giữ giảm cũ vì đã lưu thành số trên dòng |
| Lựa chọn đổi điểm hoặc dùng số dư | Giữ yêu cầu dự kiến trong phạm vi đúng chủ thể | Kiểm tra số khả dụng, hạn lô, chỗ giữ và mức cho phép | Tiêu hoặc giữ thêm quyền chỉ vì mở trang |
| Quyền theo hạng | Giải thích căn cứ cũ | Xét hạng tại mốc chính sách quy định; kiểm tra có bảo lưu không | Dùng nhãn hạng cũ thay bằng chứng hiệu lực |
| Quà được gợi ý hoặc đã chọn | Giữ lựa chọn và quan hệ điều kiện | Xét lại ngưỡng, số suất, lựa chọn còn bán và khả năng giữ | Thay quà hoặc khẳng định đã giữ khi chưa có cam kết |
| Địa chỉ và phương án giao | Giảm công nhập lại trong phạm vi được phép | Xác nhận địa chỉ/dịch vụ còn dùng được, tính lại phí | Đổi sang địa chỉ khác để có giá tốt hơn |
| Tổng và phân bổ giảm | So sánh, giải thích số trước đó | Tính lại cùng phiên bản trên đúng tập dòng hiện hành | Lấy tổng mới nhưng phân bổ cũ cho quyền hoàn |
| Chỗ giữ và thời hạn giữ | Đối chiếu cam kết nguồn lực | Đọc trạng thái thực và nguồn giữ hiện tại | Khôi phục một chỗ giữ đã hết chỉ từ bản lưu |
| Ghi chú của khách | Giữ yêu cầu giao dịch có liên quan | Kiểm tra còn áp dụng, không dùng làm lệnh thay quy tắc bán | Cho ghi chú “giữ giá cũ” tự trở thành bảo lưu |
| Báo giá và sự đồng ý cũ | Truy vết đúng bản đã được nhìn/đồng ý | Đối chiếu phạm vi, hạn và nội dung còn khớp | Gắn sự đồng ý cũ vào một báo giá khác |
| Liên kết đơn/ý định đặt | Chống mất dấu kết quả khi quay lại | Tra đúng kết quả đã có trước hành động mới | Xóa liên kết để tái sử dụng giỏ đã chốt |

“Dựng lại” phù hợp với nhóm giao hoặc cách tổng hợp từ dữ kiện mới. Ví dụ thay địa chỉ khiến phương án lấy hàng từ hai kho đổi thành một kho; nhóm nhìn thấy có thể đổi nhưng mã dòng và lượng mua không được nhân lên. Dựng lại nhóm cũng không tự cấp thêm một lượt hỗ trợ giao cho mỗi nhóm mới.

Ma trận cần được áp dụng đến cấp thành phần khi combo hoặc quà có quan hệ phụ thuộc. Giữ tên combo nhưng làm mất thành phần bắt buộc là bảo toàn giao diện, không phải bảo toàn ý định mua.

## 4. Định nghĩa hiệu lực bằng phiên bản và điều kiện, không bằng tuổi dữ liệu đơn thuần

### 4.1. Một dữ liệu mới đọc chưa chắc là một báo giá có thể chấp nhận

Danh mục, tồn khả dụng, hạng và vận chuyển có thể được cập nhật ở các mốc khác nhau. Việc tất cả đều được đọc “hôm nay” không bảo đảm chúng thuộc cùng một kết quả bán có thể thực hiện. Cần xác định bộ dữ kiện nào tạo nên báo giá và khi nào phải kiểm tra lại tại chấp nhận.

Một kết quả báo giá nên chỉ ra:

- Giỏ và phiên bản nội dung nguồn.
- Tập dòng được chọn, lượng và cấu hình đã tính.
- Chủ thể và phạm vi quyền lợi được dùng.
- Phiên bản quy tắc giá, mã, quà và phí có tác động.
- Địa chỉ/phương án giao làm căn cứ tính phí.
- Tổng tiền cùng phân bổ theo dòng hoặc đơn vị cần thiết.
- Thời điểm tạo, hiệu lực và các điều kiện chưa được cam kết.
- Lỗi chặn đặt, phần còn chưa xác định và hành động cần khách làm.

Có thể giữ số đã xem để giải thích chênh lệch, nhưng phải phân biệt rõ “lần xem trước” với “kết quả hiện tại”. Nếu phí chưa tính được vì cần xác nhận địa chỉ, không được điền 0đ để hoàn thiện một tổng tưởng như chắc chắn.

### 4.2. Giá có bảo lưu là một ngoại lệ phải mô tả cụ thể

Một cửa hàng có thể bảo lưu báo giá trong một khoảng ngắn. Khi đó, phải biết bảo lưu cho chủ thể nào, đúng dòng nào, bao nhiêu đơn vị, cấu hình nào và đến mốc nào. Đồng thời cần biết thay lượng, đổi địa chỉ, đổi người hưởng hay chọn thêm hàng có làm mất bảo lưu không.

Bảo lưu giá không mặc nhiên bảo lưu tồn, mã một lần, quà hoặc phí. Ngược lại, một chỗ giữ hàng chưa chắc khóa đơn giá. Nếu cửa hàng cam kết cả gói, đặc tả phải nêu đủ gói và điều kiện chấp nhận. Không suy ra từ tên nút “giữ giỏ”.

Ví dụ độc lập: Q-B1 giữ giá hai A đến trước 15:00, không giữ tồn. Khách mở lại 14:58 vẫn có thể thấy giá bảo lưu, nhưng nếu không còn đủ hai A thì không được chấp nhận đơn đủ lượng chỉ vì giá còn hạn. Đúng 15:00, nếu khoảng hiệu lực kết thúc không bao gồm mốc này, phải xin báo giá mới. Hành vi tải lại lúc 14:59:59 không tự kéo dài đến 15:04:59.

### 4.3. So sánh ngữ nghĩa thay vì chỉ so tổng

Hai kết quả cùng 900.000đ vẫn có thể khác quyền hoàn: báo giá cũ A 540.000đ/B 360.000đ, báo giá mới A 560.000đ/B 340.000đ. Nếu khách chỉ trả B, phần tiền gốc có thể khác 20.000đ. Vì vậy không được coi tổng không đổi là đủ để tái sử dụng mọi sự đồng ý hoặc phân bổ cũ.

Cần so ít nhất đúng hàng/nhà bán/cấu hình, lượng, phần được chọn, phân bổ và điều kiện quyền lợi, phí cùng phương án giao. Quy tắc thay đổi nào cần xác nhận lại phải được chốt ở mức phù hợp với cam kết thực sự, không chỉ bằng “tăng tổng thì hỏi, giảm tổng thì không hỏi”.

## 5. Thiết kế luồng mở giỏ cũ có kết quả giải thích được

### 5.1. Luồng nghiệp vụ đề xuất

1. **Nhận diện và kiểm tra quyền truy cập.** Xác định đúng giỏ, chủ thể, trạng thái và các liên kết đặt trước đó.
2. **Giải quyết trạng thái đã chốt hoặc chưa biết kết quả.** Nếu có đơn đã chấp nhận, trả kết quả của đơn; nếu ý định đang xử lý, không tự tạo một lần đặt mới.
3. **Đọc ý định còn được phép tiếp tục.** Giữ mã dòng, cấu hình, lượng yêu cầu và phần chọn mua; ghi nhận phiên bản nguồn.
4. **Kiểm tra tính hợp lệ của lựa chọn.** Đánh dấu hàng ngừng bán, cấu hình không hỗ trợ, bước lượng sai hoặc địa chỉ cần xác nhận. Không sửa thay khách.
5. **Xét lại điều kiện bán và quyền.** Kiểm tra giá/quy tắc hiện tại hoặc bảo lưu hợp lệ, mã, hạng, điểm, quà, tồn và phương án giao.
6. **Tính cùng một báo giá.** Tính nền tiền, từng lớp giảm, phân bổ, quà và phí trên đúng tập dòng được chọn. Phân biệt giá dự kiến với phần đã cam kết.
7. **Lập bản chênh lệch.** Chỉ rõ dữ liệu được giữ, điều gì đã đổi, lý do, tác động tiền và điều khách cần quyết định.
8. **Nhận ý định tiếp theo trên phiên bản phù hợp.** Khách sửa, bỏ chọn, chọn lại hoặc đồng ý đặt; mọi thay đổi làm báo giá cũ không còn tương ứng phải được tính lại.
9. **Kiểm tra và chấp nhận ở ranh giới đặt.** Giữ nguồn lực cần thiết, phân xử cạnh tranh và chốt bản giao dịch theo chính sách. Mở lại giỏ không thay bước này.
10. **Lưu kết quả và liên kết.** Cho phép quay lại hoặc gửi lại để xem đúng kết quả, không nhân đơn, giữ, lượt hoặc khoản thu.

Một cửa hàng có thể chọn không tự ghi lại giỏ khi chỉ xem. Khi đó báo giá mới là kết quả đọc có phiên bản riêng; nội dung giỏ chỉ đổi khi khách thực hiện thao tác. Cửa hàng khác có thể ghi bản tái kiểm tra. Cả hai đều cần quy tắc rõ để hai lần mở không trở thành hai lần thêm hàng hoặc làm đổi lượng.

### 5.2. Luồng khái quát

```mermaid
flowchart TD
    A["Khách mở lại giỏ"] --> B{"Đúng chủ thể và phạm vi đọc?"}
    B -- "Không" --> C["Không lộ dữ liệu cũ; yêu cầu bước phù hợp"]
    B -- "Có" --> D{"Đã có đơn hoặc ý định chưa rõ kết quả?"}
    D -- "Có" --> E["Trả hoặc xác minh kết quả cũ; không đặt mới"]
    D -- "Không" --> F{"Giỏ còn quyền tiếp tục?"}
    F -- "Không" --> G["Giải thích hết hạn; sao chép sang ý định mới nếu cho phép"]
    F -- "Có" --> H["Giữ lựa chọn; kiểm tra hàng, quyền, giá và giao"]
    G --> H
    H --> I["Tạo báo giá cùng phiên bản và bản chênh lệch"]
    I --> J{"Còn lỗi chặn hoặc thiếu quyết định?"}
    J -- "Có" --> K["Giữ rõ ý định; khách sửa hoặc xác nhận lại"]
    K --> H
    J -- "Không" --> L["Khách đồng ý bản phù hợp; kiểm tra tại chấp nhận"]
    L --> M["Chốt một kết quả; lưu liên kết đơn và bản tiền"]
```

Nhánh từ giỏ hết hạn sang H chỉ áp dụng nếu có quyền tạo ý định mới; không phải cách gia hạn ngầm giỏ cũ. Trạng thái chưa biết kết quả ở E cần được giải quyết trước khi cho một ý định đặt có thể gây trùng cam kết.

## 6. Ví dụ hoàn chỉnh: giỏ ba ngày tuổi thay giá và mất mã

### 6.1. Dữ kiện và chính sách của ca

Giỏ G-91 thuộc khách K-91, còn hạn sửa 14 ngày tính từ lần sửa hợp lệ gần nhất. Chỉ xem không kéo dài hạn. Giỏ chưa có đơn và chưa giữ hàng. Địa chỉ D-91 vẫn hợp lệ; đơn vị tiền là đồng Việt Nam, các số dưới đây không có phần lẻ. Phí giao là một khoản riêng của đúng phương án, không tham gia ngưỡng mã hoặc nền giảm tự động.

Ở T0, khách lưu phiên bản nội dung v7:

| Dòng | Lựa chọn mua được giữ | Lượng | Giá tại T0 | Tiền trước giảm |
|---|---|---:|---:|---:|
| L-A | Bình A màu đen 750 ml, nhà bán S1, không khắc | 2 chiếc | 300.000đ/chiếc | 600.000đ |
| L-B | Túi B, nhà bán S1, quy cách tiêu chuẩn | 1 chiếc | 400.000đ/chiếc | 400.000đ |

Cả hai dòng được chọn mua. Mã M100 tại T0 giảm 100.000đ khi nền hàng trước mã từ 1.000.000đ; cả A và B được nhận giảm; phân bổ theo tỷ trọng tiền trước mã. Phí giao T0 là 30.000đ. Không có điểm đổi, quà, hỗ trợ giao hay khoản thu trước trong ca này.

Bản tính Q0 tại T0:

| Dòng | Tiền trước mã | Phần mã | Tiền ròng |
|---|---:|---:|---:|
| L-A × 2 | 600.000đ | 60.000đ | 540.000đ; mỗi A 270.000đ |
| L-B × 1 | 400.000đ | 40.000đ | 360.000đ |
| Tổng hàng | 1.000.000đ | 100.000đ | 900.000đ |

Tổng dự kiến Q0 là **900.000 + 30.000 = 930.000đ**. Q0 không có bảo lưu giá hoặc giữ tồn. Việc lưu giỏ chỉ lưu ý định và bản đã xem để so sánh, không biến Q0 thành cam kết ba ngày sau.

Ở T1, ba ngày sau, khách mở lại. Dữ kiện hiện tại:

- A còn bán, cùng biến thể/cấu hình; giá 320.000đ/chiếc, có ít nhất hai chiếc khả dụng.
- B còn bán, cùng quy cách; giá 420.000đ/chiếc, chỉ còn một chiếc khả dụng trước cạnh tranh.
- M100 đã hết hạn trước T1, không có quyền bảo lưu.
- Chương trình tự động A10 hiện hành giảm 10% cho dòng A khi trong phần được chọn có từ hai A; không giảm B; không kết hợp M100 trong ca này vì M100 đã không hợp lệ.
- Phí giao phương án cũ đến D-91 nay là 45.000đ.
- Xem giỏ và hiển thị Q1 chưa giữ hàng. Hàng phải được phân xử lại tại chấp nhận; đây không phải hứa chắc chiếc B cuối.

### 6.2. Phần giữ nguyên và phần thay đổi

Giữ L-A/L-B, lượng 2/1, màu/dung tích/quy cách, nhà bán, địa chỉ và tập chọn mua sau khi kiểm tra còn hợp lệ. Giữ chuỗi yêu cầu M100 như một lựa chọn không còn hiệu lực để giải thích, nhưng phần giảm của nó trong Q1 bằng 0. Không giữ số 100.000đ giảm hoặc phân bổ cũ như kết quả hiện hành.

Q1 tính trên cùng v7, chưa có thay đổi nội dung bởi người mua:

| Dòng | Tiền hiện tại trước giảm | A10 | Tiền ròng hiện tại |
|---|---:|---:|---:|
| L-A × 2 | 640.000đ | 64.000đ | 576.000đ; mỗi A 288.000đ |
| L-B × 1 | 420.000đ | 0đ | 420.000đ |
| Tổng hàng | 1.060.000đ | 64.000đ | 996.000đ |

Tổng dự kiến Q1 là **996.000 + 45.000 = 1.041.000đ**. Chênh lệch so Q0:

```text
Tăng giá A: 2 × (320.000 − 300.000)       +40.000
Tăng giá B: 420.000 − 400.000             +20.000
Mất mã M100 cũ                          +100.000
Có A10 hiện tại                         −64.000
Tăng phí giao: 45.000 − 30.000            +15.000
Tổng tăng                              +111.000
930.000 + 111.000 =                    1.041.000
```

Đây là cách giải thích tiền có thể đối chiếu. Câu “giá đã thay đổi” không giải thích được vì sao mức tăng không chỉ là 60.000đ của hàng hóa.

### 6.3. Đầu ra khách phải hiểu

Màn hình cần phân biệt:

- Vẫn là hai A và một B đúng lựa chọn cũ, chưa bị tự đổi hoặc giảm lượng.
- M100 đã hết hạn, không còn giảm 100.000đ; A10 mới giảm 64.000đ cho hai A.
- Tổng lần xem trước 930.000đ, tổng dự kiến hiện tại 1.041.000đ, phí giao hiện tại 45.000đ.
- B hiện có khả năng đáp ứng một chiếc, nhưng chưa được giữ cho khách chỉ vì mở lại.
- Muốn đặt phải đồng ý và được chấp nhận theo Q1 hoặc một bản còn hợp lệ tương ứng, không dùng sự đồng ý cũ với Q0.

Nếu chỉ nói “mã không hợp lệ” nhưng vẫn để tổng 930.000đ ở vị trí thanh toán, đầu ra mâu thuẫn. Nếu xóa M100 khỏi giỏ không để thông tin chênh lệch, khách khó hiểu vì sao quyền đã thấy biến mất. Nếu giữ cả phần mã cũ và A10, tổng sai vì cộng hai kết quả từ hai thời điểm khác nhau.

### 6.4. Chấp nhận và trả một phần sau này

Giả sử K-91 đồng ý Q1; tại chấp nhận I-91 giữ đủ hai A và một B, tạo đúng một O-91. Cửa hàng thu 1.041.000đ và giao đủ. Bản chốt lưu hai đơn vị A với 320.000đ trước giảm, 32.000đ A10 và **288.000đ thực trả mỗi đơn vị**; B thực trả 420.000đ, phí giao 45.000đ.

Sau đó, khách được duyệt trả một A. Chính sách ca này bảo lưu giá ròng của hàng còn giữ và không hoàn phí giao đã thực hiện. Không có thu hồi quà, điểm hay khoản điều chỉnh khác. Tiền hoàn là **288.000đ**, không phải 270.000đ từ giỏ cũ, 320.000đ giá trước giảm hoặc một nửa tổng 576.000đ cộng nhầm phí.

Sau hoàn thành công:

```text
Đã thu                                 1.041.000
Đã hoàn một A                            288.000
Tiền ròng còn giữ                        753.000
Đối chiếu: A còn lại 288.000 + B 420.000 + phí 45.000 = 753.000
```

Khi khoản hoàn đang xử lý, nó chiếm quyền hoàn của đúng đơn vị A. Gửi lại cùng hồ sơ không tạo khoản 288.000đ thứ hai; hồ sơ khác cùng đơn vị phải bị phân xử theo lượng đã trả hoặc đang xử lý. Hàng A nhận về vào khu kiểm tra theo giả định ca này, không tự trở lại lượng có thể bán chỉ vì đã hoàn tiền.

### 6.5. Sản phẩm bàn giao: bộ quyết định ML-G91 và sổ đầu-cuối

Bộ ML-G91 bổ sung dưới đây dùng nguyên dữ kiện mục 6, không thêm ưu đãi hay thay cách tính. Để nghiệm thu thời hạn, đặt T0 lúc 10:00 và T1 đúng ba ngày sau lúc 10:00, cùng múi giờ UTC+7. Lần sửa hợp lệ cuối là T0; mở T1 không lùi hạn sửa 14 ngày. Q1 là đánh giá trên v7, không có bảo lưu giá hoặc tồn; tại chấp nhận phải xác nhận các điều kiện còn khớp. Trong ca chính giá, A10, phí và hàng không đổi giữa T1 với chấp nhận 10:02.

Chính sách mẫu của ML-G91 cho O-91 chờ thu đến trước 10:17, tương ứng 15 phút sau chấp nhận. Thu đủ thành công lúc 10:05 chuyển hàng đang giữ sang phục vụ đơn; tác vụ hết hạn chờ thu cũ không được giải phóng hàng của đơn đã thu đủ. Ca trả tiền muộn là nhánh thay thế, trong đó không có khoản thu thành công trước 10:17, không có kết quả cần xác minh còn treo và việc hết hạn/giải phóng đã hoàn tất.

| Thành phần bàn giao | Nội dung cần có cho G-91 | Điều kiện kiểm tra |
|---|---|---|
| Ma trận dữ liệu | L-A/L-B, cấu hình, lượng 2/1 được giữ; giá/mã/A10/phí/khả dụng được xét hiện tại; Q0 giữ ở lịch sử | Không có giá trị giảm của M100 trong tính tiền Q1 |
| Bản đánh giá DG91-T1 | K-91, G-91 v7, D-91, tập chọn A:2/B:1, căn cứ giá và quyền, thời điểm kiểm tra | Hiển thị chưa giữ, không diễn giải “B còn 1” là đã cam kết |
| Bản so sánh Q0–Q1 | Năm thành phần thay đổi +40.000/+20.000/+100.000/−64.000/+15.000đ | Tổng chênh +111.000đ, từ 930.000đ đến 1.041.000đ |
| Bằng chứng đồng ý | K-91 đồng ý đúng Q1 và tập A:2/B:1, phí 45.000đ trước chấp nhận I-91 | Không lấy bằng chứng từng nhìn Q0 thay cho đồng ý Q1 |
| Bản chốt O-91 | A-U1 và A-U2 mỗi đơn vị 320.000−32.000=288.000đ; B-U1 420.000đ; phí 45.000đ | Cộng đủ 1.041.000đ, liên kết được về v7/Q1/I-91 |
| Hồ sơ trả R91-AU1 | Đúng A-U1, chính sách bảo lưu hàng giữ và không hoàn phí; một nghĩa vụ HT91-AU1 288.000đ | Lượng, quyền hoàn và tiền đang chờ gắn cùng đơn vị, không lấy Q0 hoặc giỏ hiện tại |
| Hồ sơ thu muộn độc lập | Khoản thu thực CT91-L 1.041.000đ, quyết định không tiếp tục, một nghĩa vụ HT91-L | Không cộng vào HT91-AU1, không phục hồi chỗ giữ đã giải phóng |

Sổ sau là sản phẩm kiểm tra được từ đầu đến cuối. Các mốc “sau giao” và “sau trả” là các sự kiện đã được xác nhận của ca, không suy từ việc mở trang.

| Bước | Sự kiện quan sát | Nội dung/phiên bản và nguồn lực | Thu, hoàn và kết quả cần đối chiếu |
|---|---|---|---|
| CS00 | Lưu giỏ tại T0 | v7 A:2/B:1; Q0 đã xem; không giữ hàng | Chưa thu; tổng dự kiến 930.000đ |
| CS01 | K-91 mở T1 lúc 10:00 | Giữ ý định v7; DG91-T1/Q1 cập nhật; B:1 khả dụng nhưng chưa giữ | Chưa thu; Q1 1.041.000đ; giải thích +111.000đ |
| CS02 | Đồng ý Q1; I-91 chấp nhận 10:02 | Một O-91; giữ A:2/B:1 một lần; chờ thu trước 10:17 | Nghĩa vụ 1.041.000đ; thực thu 0đ |
| CS03 | Mở giỏ và gửi lại I-91 lúc 10:03 | Trả O-91/bản chốt; không tái giá đơn và không thêm giữ | Không có khoản thu chỉ vì xem hoặc gửi lại |
| CS04 | Thu đủ 10:05; sau đó giao đủ | Giữ phục vụ O-91, rồi xuất/giao A:2/B:1 và đóng lượng giữ tương ứng | Thực thu 1.041.000đ; hết hạn chờ thu cũ không làm hàng quay về bán |
| CS05 | Chấp nhận R91-AU1; HT91-AU1 đã gửi, chưa rõ | Một A-U1 nhận vào khu kiểm tra; chưa có quyết định tái bán | Quyền hoàn 288.000đ, đang chờ 288.000đ; chưa ghi đã hoàn |
| CS06 | Cùng HT91-AU1 báo thành công hai lần | Một lần xử lý nhận trả và một lần ghi kết quả; A-U2/B-U1 vẫn ở khách | Hoàn thành công 288.000đ, đang chờ 0đ; tiền ròng 753.000đ |

**Nhánh biên độc lập, thay CS02:** K-92 giành chiếc B cuối trước khi I-91 được chấp nhận. ML-G91 không cho chấp nhận giỏ thiếu B và không có đồng ý mua riêng A, nên I-91 phải có kết quả không chấp nhận đủ tập. Giữ rõ ý định A:2/B:1; nếu đã giữ tạm A trong bước phân xử, giải phóng phần đó khi kết luận thất bại theo chính sách mẫu, không để một giỏ lỗi chiếm A vô hạn. Chưa có thu thật thì không ghi tiền hoàn giả.

**Nhánh thu muộn độc lập, thay CS04 trở đi:** O-91 đã chấp nhận lúc 10:02 nhưng không thu được trước 10:17; sau giải phóng, B thuộc đơn khác. Khi CT91-L thực nhận 1.041.000đ lúc 10:20, ghi một khoản thu thật và HT91-L toàn bộ 1.041.000đ theo mục 9.4. Trong lúc HT91-L đang chờ, mở giỏ hoặc nhận lại CT91-L không được sinh lệnh hoàn toàn bộ thứ hai. Chỉ khi HT91-L được xác nhận thành công mới ghi hoàn lũy kế 1.041.000đ, ròng 0đ; không gộp nhánh này với sổ hoàn A-U1 của ca chính.

### 6.6. Vì sao chọn thiết kế này và nghiệm thu chuyển tiếp ra sao?

1. **Giữ v7 trong khi tạo Q1 riêng:** Chỉ xem không có thẩm quyền sửa lượng/cấu hình. Tách bản đánh giá bảo vệ ý định và giúp hai tab nhận ra phản hồi thuộc v7 thay vì làm nội dung giỏ quay lùi.
2. **Lưu lý do và phân bổ, không chỉ hiệu số tổng:** +111.000đ có nhiều nguyên nhân bù trừ; Q0 và Q1 có tiền A theo đơn vị khác nhau. Giữ cả phân bổ và căn cứ giải thích được số thu lẫn quyền hoàn mà không cần dựa vào danh mục tương lai.
3. **Kiểm tra chấp nhận sau bước đồng ý:** B khả dụng ở T1 không phải B được giữ. Cần phân xử đủ tập mua và mọi nguồn giữ; không dùng một báo giá đầy đủ để hợp thức hóa đơn bị tự bỏ B.
4. **Tách bản chốt, sổ thu và sổ hoàn khỏi giỏ:** O-91 tiếp tục tồn tại dù giỏ được mở hoặc hạng khách đổi. Hoàn đang chờ chiếm đúng quyền của A-U1; hết giữ không xóa một khoản thu thật đến muộn và cũng không biến nó thành quyền lấy lại hàng.

| Mã | Given: điều kiện | When: hành động/sự kiện | Then: đầu ra nghiệm thu |
|---|---|---|---|
| CS-G1 | G-91 v7 thuộc K-91, chưa có đơn, đúng dữ kiện T1 | K-91 chỉ mở lại | Giữ lượng 2/1 và hạn cũ; Q1 1.041.000đ, +111.000đ; không giữ/thu |
| CS-G2 | Tab Y đã sửa thành v8/Q2 trong lúc DG91-T1 cho v7 đang về | Q1 tới muộn hoặc tab X xin chốt v7 | Không ghi đè v8 và không ghép lượng mới với giảm cũ; yêu cầu bước xác nhận đúng bản |
| CS-G3 | K-91 đồng ý Q1, vẫn đủ A:2/B:1, giá/quyền/phí khớp tại 10:02 | Chấp nhận I-91 rồi gửi lại cùng nội dung | Một O-91 với tiền 288.000/288.000/420.000 và phí 45.000đ; giữ một lần |
| CS-G4 | Nhánh độc lập có B đã thuộc K-92 trước chấp nhận | I-91 yêu cầu đủ A:2/B:1 | Không cam kết thiếu B hoặc tự thu 621.000đ; kết luận thất bại thì giải phóng A giữ tạm nếu có |
| CS-G5 | O-91 thu đủ lúc 10:05 và đang phục vụ giao | Đến hạn chờ thu cũ 10:17, khách mở giỏ | Không giải phóng hàng đã chuyển phục vụ đơn; trả kết quả O-91, không tạo giao dịch mới |
| CS-G6 | A-U1 được nhận trả hợp lệ, HT91-AU1 288.000đ còn chờ | Gửi lại R91-AU1 hoặc hồ sơ khác nhắm cùng đơn vị | Giữ một quyền hoàn; trả trạng thái hồ sơ cũ hoặc phân xử xung đột, không cộng thêm 288.000đ |
| CS-G7 | HT91-AU1 còn chờ | Cùng kết quả thành công đến hai lần | Một hoàn 288.000đ, ròng 753.000đ; một A ở khu kiểm tra, không tự tăng tồn bán |
| CS-G8 | Nhánh độc lập đã hết giữ/giải phóng, không tiếp tục và B thuộc đơn khác | CT91-L 1.041.000đ đến lặp | Một thực thu và một nghĩa vụ hoàn toàn bộ; không tái giữ hoặc lấy B của người khác |

## 7. Hàng không còn mua được và thay đổi cấu hình phải trở thành quyết định rõ

### 7.1. Giữ ý định không có nghĩa giữ trạng thái “mua được”

Nhánh sau độc lập với thành công ở mục 6.4: ngay lúc T1, B không còn khả dụng. Giỏ vẫn có thể giữ L-B × 1 để khách biết món nào đang thiếu, nhưng phải đánh dấu không thể chấp nhận tập chọn hiện tại. Nếu trình bày tổng dự kiến cho toàn bộ lựa chọn, không được khiến số đó trông như khoản có thể thanh toán ngay.

Khách có thể chọn chờ, tìm thay thế, bỏ chọn B hoặc bỏ B, tùy chức năng cửa hàng cho phép. Nếu khách chọn chỉ mua hai A, báo giá mới trên tập này là 640.000 − 64.000 + 45.000 = **621.000đ**, với giả định phí vẫn 45.000đ. B vẫn có thể ở giỏ dưới trạng thái chưa chọn. Không được dùng B chưa chọn để xét thêm ngưỡng, quà hoặc mức hỗ trợ giao.

Nếu khách giảm chỉ còn một A, điều kiện A10 “từ hai A” không còn đạt. Tổng lúc đó là 320.000 + 45.000 = **365.000đ**. Đây là báo giá cho một ý định mới trước chấp nhận. Nó không làm số hoàn của một A đã bán theo O-91 trở thành 320.000đ: quyền hoàn của O-91 vẫn theo bản đã chốt và chính sách trả tương ứng.

### 7.2. Dữ liệu cấu hình không còn ánh xạ được

Ví dụ một mã cấu hình khắc tên đã bị thay bằng mẫu mới. Không được tự gán mẫu mới chỉ vì cùng chữ AN. Đầu ra cần chỉ rõ cấu hình cũ không còn đáp ứng, phần lựa chọn nào vẫn hiểu được và hành động khách cần làm. Phụ thu mới có thể phải tính lại sau khi khách chọn lại mẫu; số phụ thu chưa biết không được coi là 0đ.

Nếu biến thể được gộp hoặc đổi mã trong danh mục, phải có căn cứ ánh xạ cho cùng lựa chọn mua. Việc đổi mã kỹ thuật có thể không đổi ý định; đổi dung tích hoặc chất liệu là đổi hàng. Người phân tích cần mô tả điều kiện tương đương, không dùng quy tắc “mã không còn thì lấy biến thể mặc định”.

### 7.3. Combo, quà và nhóm giao

Khi một thành phần không còn bán, cần biết combo có cho thay thành phần hay phải chọn lại toàn bộ. Giữ dòng cha với số lượng 1 nhưng bỏ thành phần thiếu có thể khiến khách nhận bộ khác. Khi mất ngưỡng quà, giữ dấu vết lựa chọn quà nhưng phải tính lại quyền và khả năng giao; quà dự kiến không phải món đã cam kết.

Nếu phương án giao cũ không còn phục vụ, giữ địa chỉ trong phạm vi được phép để khách xác nhận, nhưng đánh dấu phương án không hợp lệ và xin chọn lại. Không tự đổi sang giao nhanh tính phí cao hơn hoặc tách thành nhiều kiện mà không tính lại phạm vi hỗ trợ và thông tin cần đồng ý.

## 8. Mã, điểm, hạng và chỗ giữ có thể cũ theo những cách khác nhau

### 8.1. Mã từng nhập và lượt được giữ không phải một thứ

Mã có thể còn đúng chuỗi nhưng hết hạn, hết lượt, đổi phạm vi hoặc không áp dụng cho chủ thể hiện tại. Nếu từng có chỗ giữ lượt, phải đọc trạng thái thực của chỗ giữ đó. Không giữ lại “đã áp dụng” từ một bản giỏ rồi trừ lượt mới khi mở trang, cũng không cấp thêm lượt vì chỗ giữ cũ không còn hiển thị.

Cần ghi rõ việc mở lại chỉ kiểm tra khả năng hay có thực hiện giữ quyền. Trong chính sách mở giỏ chỉ xem, nhiều lần tải lại không thay sổ lượt. Nếu có hành động giữ riêng, phải có định danh, phạm vi và hạn; hành động gửi lại cần trả kết quả của cùng chỗ giữ.

### 8.2. Điểm dự định dùng phải được kiểm tra lại theo sổ thực

Một yêu cầu “dùng 5.000 điểm” có thể được giữ như ý định, nhưng điểm khả dụng có thể đã đổi vì đơn khác, hết hạn lô hoặc thu hồi. Cần phân biệt:

| Tình huống | Cách xử lý cần đặc tả |
|---|---|
| Chưa từng giữ điểm | Xét khả dụng hiện tại; không dùng số dư chụp ở giỏ cũ |
| Đang có giữ hợp lệ cho chính giỏ | Nhận diện đúng lượng đã giữ; không trừ nó hai lần khi tính khả dụng cho cùng phạm vi |
| Giữ đã hết và đã giải phóng | Không tái tạo từ ảnh chụp; nếu xin giữ lại phải qua kiểm tra hiện tại |
| Đã trừ điểm do đơn được chấp nhận | Chuyển sang kết quả của đơn; không coi đó là điểm còn để đặt giỏ lần nữa |
| Giỏ đổi chủ thể | Không chuyển quyền điểm hoặc chỗ giữ của người trước sang người sau |

Nếu điểm không đủ như trước, chính sách có thể yêu cầu khách chọn lại mức đổi hoặc đề xuất mức tối đa mới. Không được vừa âm thầm giảm điểm dùng vừa tự tăng khoản tiền mặt rồi coi khách đã chấp nhận. Nếu giảm điểm làm mất ngưỡng khác, phải tính lại toàn bộ các lớp bị ảnh hưởng.

### 8.3. Hạng theo thời điểm và bản giao dịch đã chốt

Nhãn Gold lưu trong giỏ là dấu vết đã xem, không thay bằng chứng hạng tại mốc xét. Khi chưa có cam kết, quyền theo hạng có thể phải xét lại lúc mở hoặc lúc chấp nhận tùy chính sách. Khi đơn đã được chấp nhận và bảo lưu quyền theo bản chốt, mở giỏ cũ không được xét hạng hiện tại để viết lại đơn.

### 8.4. Giữ tồn không sống trong một bản JSON cũ

Nếu giỏ có bản lưu “giữ B:1 đến 14:15”, cần đọc kết quả hiện tại: còn hiệu lực, đã chuyển sang đơn, đã giải phóng hay đang chưa biết kết quả. Dòng chữ trên giỏ không phải nguồn để tăng/giảm tồn. Mở lại sau hạn không tự chiếm lại chiếc B đã được cam kết cho người khác.

Giá bảo lưu, lượt giữ và tồn giữ cần được giải thích riêng. Nếu một phần cam kết đã hết, không được giữ nút “đặt theo cam kết cũ” mà không phân xử những phần còn lại.

## 9. Nhiều tab, gửi lại và thông tin đến muộn

### 9.1. Mở hai nơi không làm phát sinh hai giỏ đã được chấp nhận

Giả sử tab X mở v7 và nhận Q1, tab Y sửa lượng A thành 1 tạo v8/Q2. Khi Q1 về muộn, nó không được ghi đè báo giá v8 hoặc làm lượng trở lại 2. Phản hồi phải gắn với phiên bản nguồn, và hành động đặt từ tab X cần kiểm tra bản khách đang đồng ý có còn tương ứng với nội dung được chấp nhận không.

Cách xử lý có thể là yêu cầu làm mới, trình bày chênh lệch hoặc cho đặt một phạm vi tách biệt đã được định nghĩa. Không được trộn lượng A của v8 với giảm A10 của v7 để có một kết quả không tồn tại trong quy tắc nào.

### 9.2. Lần đặt trước chưa rõ kết quả phải được xử lý trước lần đặt mới

Khách đã gửi I-91 rồi đóng trang. Khi mở giỏ, trình duyệt chưa thấy O-91 không chứng minh đơn chưa được tạo. Cần xác minh I-91. Nếu đã chấp nhận, trả cùng O-91 và bản chốt. Nếu đang xử lý, hiển thị trạng thái phù hợp; không phát sinh một I mới chỉ vì khách quay lại.

Một nội dung mới có thể là ý định mới, nhưng phải phân biệt với gửi lại. Cùng định danh yêu cầu mà thay lượng, cấu hình hoặc báo giá cần bị phát hiện là xung đột, không được tự diễn giải thành “cập nhật yêu cầu cũ” nếu nó đã có kết quả.

### 9.3. Chiếc B cuối giữa mở giỏ và đặt hàng

Nhánh độc lập của mục 6: K-91 và K-92 đều nhìn thấy B còn 1. Mở giỏ chỉ xem nên cả hai chưa có quyền đối với chiếc đó. Khi chấp nhận, chỉ một giao dịch được giữ B; giao dịch kia không được thành công đầy đủ dựa vào kiểm tra lúc mở. Cũng không được tự bỏ B và thu giá khác mà chưa có sự đồng ý theo chính sách.

Kết quả thất bại cần cho biết giỏ còn giữ ý định nào, khoản giữ nào đã hoặc chưa có và khách có thể làm gì. Nếu đã giữ A trước khi biết B thiếu, quy tắc phải nêu giữ A được giải phóng hay chờ lựa chọn trong hạn nào; không để khách bị chiếm nguồn lực vô hạn bởi một giỏ chưa thể chấp nhận.

### 9.4. Tiền muộn không phục hồi một cam kết đã mất

Nhánh thay thế cho thành công mục 6.4: O-91 đã được chấp nhận và chờ thu theo cửa sổ được nêu rõ; hết hạn hợp lệ trước khi có tiền, hàng đã giải phóng, chiếc B đã thuộc giao dịch khác. Sau đó cửa hàng thực nhận 1.041.000đ. Chính sách nhánh này không tiếp tục đơn khi thiếu B và không có chấp thuận thay thế.

Cần ghi nhận khoản thực thu và nghĩa vụ hoàn **1.041.000đ**, xử lý đúng một lần, thay vì tự dựng lại giỏ/giữ B hoặc tự chuyển khách sang chỉ mua A. Thông báo tiền đến hai lần cho cùng giao dịch không phải thu hai lần; nếu thực sự có hai khoản thu khác nhau, phải đối soát hai giao dịch riêng, không được bỏ khoản thứ hai chỉ vì cùng mã đơn.

Trạng thái “lệnh hoàn đã gửi” không bằng “hoàn thành công”. Khi chưa có kết quả, khoản đang xử lý phải được theo dõi để tránh khởi tạo hoàn toàn bộ thêm lần nữa. Nhánh này không cộng vào lịch sử thu/hoàn một A của ca chính.

## 10. Thiết kế dữ liệu và đầu ra để giải thích được quá trình mở lại

### 10.1. Tách bản ý định, bản đánh giá và bản chốt

| Đối tượng | Nội dung chính | Quy tắc khi có kết quả mới |
|---|---|---|
| Nội dung giỏ | Dòng, cấu hình, lượng, chọn mua, quan hệ, phiên bản | Chỉ đổi theo thao tác hoặc quy tắc có thẩm quyền rõ |
| Kết quả đánh giá | Hợp lệ/không hợp lệ/chưa xác định, giá/quyền/khả dụng, lý do, thời điểm | Có thể thay thế bằng đánh giá mới nhưng không xóa nghĩa lịch sử cần đối chiếu |
| Báo giá | Tập dòng và điều kiện nguồn, các lớp tiền, phân bổ, phí, hiệu lực | Tạo phiên bản mới khi đầu vào hoặc kết quả liên quan thay đổi |
| Sự đồng ý | Đúng chủ thể, báo giá/phạm vi và thời điểm | Không tự gắn vào nội dung khác |
| Kết quả chấp nhận | Ý định, đơn, bản tiền, nguồn giữ/chuyển, trạng thái | Là nguồn cho thực hiện và quyền hoàn, không bị giỏ mới ghi đè |

Không cần lộ mọi trường nội bộ cho người mua. Cần đủ dữ liệu để người mua hiểu điều đã đổi và để vận hành xác minh một kết quả mà không dựa vào trí nhớ hoặc danh mục hiện tại.

### 10.2. Bản chênh lệch nên có ý nghĩa đối với người mua

Một bản so sánh hữu ích có thể gồm: dòng bị tác động, lựa chọn được giữ, dữ liệu trước/sau, lý do, ảnh hưởng tiền hoặc khả năng mua và hành động tiếp theo. Đừng chỉ trả mã lỗi “STALE” cho mọi vấn đề. Giá đổi cần được thấy khác với hàng hết; địa chỉ thiếu xác nhận khác với mã hết lượt.

Trong G-91, có thể trình bày bốn thông điệp riêng: giá A/B cập nhật, M100 hết hạn, A10 hiện áp dụng và phí giao mới. Chỉ rõ tổng 1.041.000đ còn dự kiến cho đến chấp nhận và giữ hàng thành công. Không đặt cạnh nhau hai tổng mà không ghi tổng nào đang dùng để xin đồng ý.

### 10.3. Những điều kiện cần lưu cho đối soát

- Sự kiện mở lại và chủ thể trong phạm vi cần thiết, không thu thập thêm dữ liệu không phục vụ quyết định.
- Phiên bản giỏ nguồn cùng mã dòng/đơn vị và tập được chọn.
- Mốc kiểm tra, căn cứ giá/quyền/giao và trạng thái giữ thực tế.
- Lý do các lựa chọn cũ mất hoặc đổi hiệu lực.
- Báo giá trước/sau, phân bổ và phần chưa xác định.
- Quyết định khách đã thực hiện và bản họ đồng ý.
- Kết quả chấp nhận/không chấp nhận, liên kết ý định và đơn.
- Nếu có tiền đến muộn: giao dịch thực thu, quyết định tiếp tục hay hoàn, nghĩa vụ và trạng thái từng khoản.

Lưu lịch sử không có nghĩa hiển thị lại mọi thông tin cũ cho bất kỳ người mở liên kết. Quyền truy cập và thời hạn giữ dữ liệu cần theo chính sách của hệ thống. Bài này chỉ yêu cầu đọc và sử dụng đúng dữ liệu cần cho nghiệp vụ giỏ, không mở rộng sang thu thập hồ sơ khách không liên quan.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới đây dùng G-91 và chính sách đã nêu khi có số liệu; các nhánh thay thế phải được khởi tạo độc lập, không nối số tồn hoặc tiền với ca chính một cách tùy tiện.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | K-91 mở đúng G-91 v7 còn hạn, chưa có đơn | Giữ L-A/L-B, cấu hình và lượng 2/1; không tự đặt |
| AC02 | Người khác mở giỏ không có quyền | Không lộ nội dung riêng; không dùng quyền K-91 để báo giá cho người khác |
| AC03 | Chỉ xem giỏ theo chính sách không kéo dài hạn | Mốc sửa hợp lệ và hạn giỏ không bị lùi; lần xem có thể ghi riêng |
| AC04 | Giỏ hết hạn, cửa hàng cho sao chép lựa chọn | Tạo ý định mới theo quy tắc; không sao chép giữ/lượt/bảo lưu cũ |
| AC05 | G-91 có kết quả I-91 đã chấp nhận | Trả đúng O-91; không tạo đơn hoặc giữ lần hai |
| AC06 | I-91 đang chưa rõ kết quả | Hiển thị/xác minh đúng trạng thái; không kết luận thất bại để đặt mới |
| AC07 | Giá A/B ở T1 như mục 6 | Tiền trước giảm 1.060.000đ, không dùng 1.000.000đ của Q0 |
| AC08 | M100 hết hạn, không bảo lưu | Mã được giải thích là không áp dụng; phần giảm hiện tại 0đ, không cộng với A10 |
| AC09 | Hai A được chọn, A10 hiện hành | A giảm 64.000đ, ròng 576.000đ; B ròng 420.000đ |
| AC10 | Phí mới 45.000đ, địa chỉ vẫn hợp lệ | Q1 1.041.000đ; tăng 111.000đ có các thành phần đối chiếu được |
| AC11 | Địa chỉ/phương án giao chưa xác định lại được | Phí và tổng liên quan thể hiện chưa xác định; không dùng 0đ để cho đặt |
| AC12 | Cấu hình cũ không còn đáp ứng | Không tự đổi mẫu; giữ rõ ý định và yêu cầu chọn lại phần không hợp lệ |
| AC13 | B không khả dụng lúc mở | Giữ dấu vết B, chặn chấp nhận tập hiện tại; không âm thầm bỏ dòng |
| AC14 | Khách bỏ chọn B, mua hai A, phí vẫn 45.000đ | Tính tập mới 621.000đ; B không đóng góp nền/ngưỡng của phần mua |
| AC15 | Khách giảm còn một A, không mua B | Không đủ A10; báo giá mới 365.000đ, cần chấp nhận bản phù hợp |
| AC16 | Có chỗ giữ điểm cho chính phạm vi còn hạn | Nhận diện giữ cũ, không giữ thêm hoặc trừ hai lần; hiển thị số đúng |
| AC17 | Giữ B đã giải phóng, B thuộc giao dịch khác | Không khôi phục giữ từ bản lưu; kết quả thiếu hàng đúng thực tế |
| AC18 | Q1 từ v7 đến sau khi v8/Q2 đã hiện | Không ghi đè lượng/giá của v8; đặt phải theo bản phù hợp |
| AC19 | Hai báo giá cùng tổng nhưng phân bổ A/B khác | Không tự gắn phân bổ cũ vào bản mới; áp quy tắc xác nhận đã chốt |
| AC20 | Hai khách đều thấy B còn 1 rồi cùng đặt | Chỉ một cam kết có B; bên kia có kết quả rõ và không bị thu giá tự đổi |
| AC21 | Gửi lại I-91 cùng nội dung sau thành công | Một O-91, một lượng giữ/chuyển, một bộ quyền; không xét lại như đặt mới |
| AC22 | O-91 thu/giao đủ theo Q1; duyệt trả một A | Quyền hoàn 288.000đ; sau hoàn ròng 753.000đ; không lấy 270.000đ của Q0 |
| AC23 | Hoàn AC22 đang chờ, hồ sơ được gửi lại và kết quả thành công lặp | Chỉ một khoản 288.000đ; lượng nhận trả/tồn kiểm tra không tăng lặp |
| AC24 | Nhánh hết giữ/thiếu B, thực nhận muộn 1.041.000đ, không tiếp tục | Ghi thực thu và nghĩa vụ hoàn toàn bộ một lần; không phục hồi giỏ hay lấy B của người khác |

Với AC22–AC23, cần đối chiếu cả đơn vị hàng, số tiền, khoản đang xử lý và trạng thái kết quả; chỉ kiểm tra tổng hiển thị sau cùng sẽ không phát hiện được một khoản hoàn trùng chưa có phản hồi.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả quan sát được | Cách đặc tả để tránh |
|---|---|---|
| Lấy giá đã lưu làm giá phải thu | Khách đặt theo điều kiện không còn được chấp nhận | Tách bản đã xem với báo giá hiện hành hoặc bảo lưu hợp lệ |
| Xóa giỏ để khỏi phải xử lý dữ liệu cũ | Mất cấu hình, lượng và ý định mua của khách | Giữ lựa chọn hiểu được, đánh dấu phần cần xử lý |
| Đọc lại trang là gia hạn mọi đồng hồ | Mã/giữ tồn kéo dài ngoài chính sách | Nêu từng hạn và sự kiện được phép làm mới |
| Mã hết hạn vẫn giữ số giảm trên dòng | Tổng không khớp điều kiện hiện tại | Xét lại mã và tính lại cả phân bổ liên quan |
| Tổng không đổi thì giữ mọi sự đồng ý cũ | Thay hàng, phân bổ hoặc quyền hoàn mà khách không biết | So sánh ngữ nghĩa phạm vi và nội dung cần cam kết |
| Dùng số dư/điểm cũ làm khả dụng | Tiêu quyền đã dùng hoặc đã hết hạn | Đọc sổ thực và nhận diện giữ của đúng phạm vi |
| Mở giỏ là giữ hàng lần nữa | Nhiều lần xem chiếm thêm tồn | Phân biệt kiểm tra với hành động giữ có định danh |
| Hết hàng thì tự bỏ hoặc thay dòng | Khách nhận đơn khác ý định | Giữ lỗi rõ; xin quyết định và báo giá mới |
| Phí chưa biết thì điền 0đ | Tổng thanh toán thấp giả tạo | Dùng trạng thái chưa xác định và chặn bước cần số chắc chắn |
| Phản hồi giá cũ ghi đè bản mới | Giỏ hiển thị lượng/giảm không thể cùng tồn tại | Gắn phiên bản nguồn và từ chối kết quả lỗi thời |
| Không thấy đơn nên tạo lại | Trùng đơn, giữ, lượt và thu | Xác minh ý định trước; gửi lại trả kết quả cũ |
| Tái giá giỏ để tính hoàn đơn đã bán | Hoàn sai số tiền từng đơn vị | Dùng phân bổ đã chốt của đơn và chính sách trả tương ứng |
| Tiền đến muộn tự phục hồi cam kết | Chiếm hàng đã thuộc người khác hoặc giao thiếu không đồng ý | Đối soát thực thu và nhánh tiếp tục/hoàn có căn cứ |
| Lưu được lịch sử nghĩa là được hiển thị cho mọi người | Lộ quyền và thông tin của chủ thể trước | Kiểm tra quyền đọc trước nội dung; chỉ dùng dữ liệu cần thiết |

## Bài thực hành

### Bài 1. Từ báo giá cũ sang lựa chọn hiện tại

Ca này độc lập với G-91. Giỏ C1 lưu X × 2 giá 200.000đ/chiếc, Y × 1 giá 300.000đ, mã OLD70 giảm 70.000đ trên cả hàng khi nền trước mã từ 700.000đ, phí 20.000đ. Chưa giữ hàng, chưa có cam kết giá. Tất cả được chọn mua.

Khi mở lại: X giá 210.000đ, Y giá 320.000đ; OLD70 hết hạn; tự động X5 giảm 5% riêng X khi chọn từ hai X; phí hợp lệ mới 30.000đ. Y hiện không khả dụng. Không có chương trình khác, điểm, quà hoặc thu trước.

Yêu cầu:

1. Nêu phần giữ nguyên và phần phải xét lại, gồm cách xử lý Y và mã OLD70.
2. Tính tổng đã xem trước, tổng dự kiến trên toàn bộ tập chọn hiện tại và chênh lệch.
3. Nếu khách bỏ chọn Y và giữ hai X, tính báo giá mới. Có thể tự bỏ chọn Y rồi coi khách đã đồng ý không?
4. Nếu sau đó chỉ mua một X, tính lại và giải thích vì sao không lấy một nửa tiền ròng của hai X.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Giữ mã dòng, đúng X/Y, lượng yêu cầu 2/1 và phần chọn như ý định; xác nhận chủ thể/cấu hình. Xét lại giá, mã, X5, phí và khả dụng. OLD70 không tạo giảm hiện tại nhưng cần giải thích mất hiệu lực; Y được giữ dấu vết thiếu hàng, không tự thay hoặc xóa.
2. Cũ: 700.000 − 70.000 + 20.000 = 650.000đ. Hiện tại toàn bộ tập chọn: X 420.000 − 21.000 = 399.000đ; Y 320.000đ; phí 30.000đ; tổng dự kiến 749.000đ. Chênh lệch +99.000đ = tăng giá X/Y 40.000 + mất mã 70.000 − X5 21.000 + tăng phí 10.000. Vì Y thiếu, không được trình bày 749.000đ như một tập có thể chấp nhận đủ ngay.
3. Hai X: 399.000 + 30.000 = 429.000đ. Chỉ tính tập này sau quyết định bỏ chọn phù hợp; không tự chuyển ý định khách hoặc dùng Y chưa chọn để xét quyền.
4. Một X không đạt điều kiện từ hai X: 210.000 + 30.000 = 240.000đ. Một nửa 399.000 là 199.500đ chỉ phản ánh phân bổ khi mua hai X, không phải giá của một X trong ý định hiện tại. Chưa có đơn nên cần tái tính điều kiện theo tập mua mới.

</details>

### Bài 2. Có bản bảo lưu nhưng không có đủ nguồn lực

Ca C2 độc lập. Khách lưu hai hộp P giá 250.000đ/hộp và đã nhận Q2 bảo lưu đúng cấu hình, đúng hai hộp, cho đúng chủ thể đến **trước 15:00**. Thay lượng làm mất bảo lưu; Q2 không giữ tồn và không giữ phí. Chương trình NEW40 hiện tại giảm 40.000đ khi mua từ hai hộp ở giá hiện hành 270.000đ/hộp, không cộng với Q2. Phí hiện hợp lệ 35.000đ. Lúc 14:58 khả dụng hai hộp; đến 14:59:30 một giao dịch khác giữ một hộp. Chỉ xem không giữ gì và không kéo dài hạn.

Yêu cầu:

1. Lúc 14:58, nêu tổng theo Q2 và điều kiện chưa được hứa chắc. Có tự cộng NEW40 vào Q2 không?
2. Lúc 14:59:40 khách đặt đủ hai hộp, có thể chấp nhận chỉ vì Q2 còn hạn không? Nêu cách xử lý ý định thay vì tự giảm lượng.
3. Đúng 15:00, giả sử tồn lại có hai hộp, tính tổng theo giá/chương trình hiện hành. Mở trang từ 14:58 có giữ Q2 qua mốc này không?
4. Nếu khách tự chọn chỉ một hộp lúc 14:59:45, tính tổng theo chính sách thay lượng và nêu báo giá cần dùng.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Q2: 2 × 250.000 + 35.000 = 535.000đ. Giá được bảo lưu đúng phạm vi nhưng tồn chưa giữ; phí dùng mức hiện hợp lệ, không phải mặc nhiên bảo lưu. Không cộng NEW40 vì hai cơ chế loại trừ trong đề.
2. Chỉ còn một hộp nên không chấp nhận cam kết đủ hai từ dữ liệu lúc mở. Giữ rõ ý định hai hộp, báo thiếu hoặc xin khách chọn phương án được phép, không tự giảm còn một rồi thu số khác. Nếu có giữ phần nào cần áp đúng quy tắc giải phóng/chờ đã chốt.
3. Tại mốc kết thúc bị loại trừ, Q2 hết hiệu lực. Mua hai theo giá hiện hành: 540.000 − 40.000 + 35.000 = 535.000đ. Tổng bằng Q2 không làm hai bản trở thành một: hàng theo đơn vị ròng hiện tại là 250.000đ, nhưng căn cứ chương trình và quyền có thể khác; vẫn phải dùng báo giá tương ứng và quy tắc đồng ý phù hợp. Xem sớm không kéo dài hạn.
4. Thay lượng làm mất Q2, một hộp không đạt NEW40: 270.000 + 35.000 = 305.000đ. Cần bản báo giá cho một hộp hiện tại, không lấy nửa 500.000đ của bảo lưu cũ rồi cộng phí.

</details>

### Bài 3. Thiết kế kết quả khi hai tab và một khoản hoàn cùng quay lại

Ca C3 độc lập. Giỏ v4 có A × 2 giá hiện tại 180.000đ/chiếc, B × 1 giá 240.000đ, mã M60 giảm 60.000đ trên toàn bộ hàng từ nền 600.000đ; phân bổ theo tiền trước mã. Phí 20.000đ không nhận giảm. Không có quyền khác. Q4 hợp lệ cho v4 nhưng xem không giữ hàng.

Tab X mở v4 và đợi Q4. Tab Y giảm A còn 1 tạo v5; khi đó mất M60 và tạo Q5. Phản hồi Q4 đến sau Q5. X vẫn bấm đặt theo v4. Trong nhánh thành công riêng, khách làm mới, chủ động chọn lại A × 2, được báo giá mới có cùng dữ kiện giá/mã như Q4, rồi I3 được chấp nhận đúng một O3, thu/giao đủ. Chính sách trả bảo lưu giá ròng hàng giữ, phí không hoàn. Khách trả một A; khoản hoàn đã gửi nhưng chưa có kết quả, rồi quay lại trang và bấm lại.

Yêu cầu:

1. Tính Q4 và Q5, chỉ ra vì sao không lấy lượng v5 cùng giảm của Q4.
2. Nêu cách xử lý Q4 đến muộn và ý định đặt theo bản không còn tương ứng, không tự tạo cam kết từ hai bản.
3. Tính tiền thực trả một A trong O3 và số hoàn của một A, rồi đối chiếu tiền ròng sau thành công.
4. Nêu kết quả khi gửi lại cùng I3 và khi gửi lại hồ sơ hoàn đang chờ; phân biệt một giao dịch được báo hai lần với hai giao dịch thực khác nhau.
5. Viết ba điều kiện nghiệm thu cho mở giỏ đã chốt, hoàn chờ và tiền muộn sau giải phóng. Với nhánh tiền muộn, giả định không tiếp tục và đã thực nhận toàn bộ tổng O3.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Q4: trước mã 600.000đ, A nhận 36.000đ giảm và B 24.000đ; A ròng 324.000đ, B 216.000đ, phí 20.000đ; tổng 560.000đ. Q5: một A 180.000 + B 240.000 = 420.000đ, không đủ mã; tổng 440.000đ. Dùng lượng v5 với M60 của v4 sẽ làm giảm trên tập không đạt ngưỡng và tạo kết quả không có căn cứ.
2. Q4 phải gắn v4 và không ghi đè Q5/v5. Đặt từ tab X cần phát hiện không còn tương ứng và yêu cầu bước xác nhận/làm mới theo thiết kế. Không âm thầm áp lượng hoặc bản đồng ý từ tab khác. Nhánh thành công trong đề là một quyết định mới sau làm mới, không phải tự cho yêu cầu lỗi thời thành công.
3. O3 theo bản mới có dữ kiện như Q4: mỗi A trước giảm 180.000đ, giảm 18.000đ, thực trả 162.000đ. Hoàn một A 162.000đ; sau thành công ròng 560.000 − 162.000 = 398.000đ = A còn lại 162.000 + B 216.000 + phí 20.000. Giá hiện tại sau này không thay con số gốc này.
4. Gửi lại I3 cùng nội dung trả O3, không thêm đơn/giữ/thu. Hồ sơ hoàn đang chờ giữ đúng quyền 162.000đ và trả trạng thái hiện tại, không tạo khoản nữa. Thông báo thành công lặp cùng giao dịch chỉ ghi một lần; nếu thật sự có hai giao dịch thực thu khác nhau, phải ghi nhận/đối soát riêng hai khoản thay vì bỏ khoản thứ hai vì cùng mã ý định.
5. Có thể đặc tả: (a) đã có O3 từ I3, khi mở giỏ và gửi lại I3, thì trả cùng O3 và không tạo chỗ giữ mới; (b) đã gửi hoàn 162.000đ cho một A, khi cùng hồ sơ được gửi lại và hai thông báo thành công đến, thì chỉ hoàn thành một lần 162.000đ, ròng 398.000đ; (c) ở nhánh độc lập đã hết giữ, nguồn đã giải phóng và không tiếp tục, khi thực nhận muộn 560.000đ, thì ghi khoản thu thật và một nghĩa vụ hoàn 560.000đ, không dựng lại cam kết hàng. Không cộng khoản của nhánh (c) vào sổ thành công/hoàn một A ở nhánh (b).

</details>

### Bài 4. Thiết kế bản tái đánh giá và hoàn khi giỏ cũ qua nhiều phiên bản

Ca C4 độc lập. Giỏ G4 của K4 còn quyền sửa, lưu v6 cách đây hai ngày với X × 3 giá 150.000đ/chiếc, Y × 1 giá 250.000đ; toàn bộ được chọn. OLD70 giảm 70.000đ trên hàng nếu nền trước mã từ 700.000đ, phí 20.000đ. Q-cũ chỉ là bản đã xem, không giữ giá/hàng/quyền và không có thu trước.

Lúc 10:00 hôm nay: X cùng cấu hình giá 160.000đ, Y giá 260.000đ; OLD70 hết hạn; X10 hiện giảm 10% riêng X khi chọn từ ba X, không giảm Y, không có chương trình khác. Phí hiện tại 35.000đ, không nhận giảm. Có đúng ba X và một Y trước cạnh tranh; chỉ mở không giữ. Tab A chờ đánh giá v6, tab B bỏ chọn Y tạo v7/Q7. Phản hồi đánh giá v6 tới sau Q7. Sau khi làm mới, K4 chủ động chọn lại Y tạo v8/Q8 có đúng dữ kiện tiền và tập hàng như đánh giá v6 hiện tại.

Ca chính chấp nhận I4 theo Q8 lúc 10:04 và giữ đủ hàng chờ thu đến trước 10:19; thu đủ lúc 10:08 rồi giao đủ. Chính sách trả bảo lưu giá ròng của hàng giữ, phí không hoàn; không có quà/điểm. R4 yêu cầu trả đúng X-U2, được nhận vào khu kiểm tra và duyệt hoàn; HT4 đã gửi nhưng chưa có kết quả. Nhánh hàng cuối và nhánh thu muộn là các ca độc lập, không nối sổ với ca chính.

Yêu cầu:

1. Viết ma trận ngắn phân loại mã dòng/cấu hình/lượng/chọn mua, OLD70, tiền cũ, phí và dữ kiện khả dụng khi mở G4. Nêu lý do không dùng sự đồng ý từng có với Q-cũ.
2. Tính tổng Q-cũ, báo giá hiện tại cho v6, chênh lệch có từng nguyên nhân và Q7 sau bỏ chọn Y. Nêu kết quả cho phản hồi v6 đến sau v7 và bước cần có trước chấp nhận Q8.
3. Thiết kế kết quả của I4 và một lần gửi lại cùng I4. Trong nhánh độc lập, khách khác giữ Y trước 10:04 thì cửa hàng phải xử lý ý định và nguồn giữ tạm thế nào nếu chính sách không chấp nhận thiếu Y?
4. Tính phân bổ X từng đơn vị ở O4, tiền hoàn của X-U2, trạng thái quyền khi HT4 còn chờ và tiền ròng sau hai thông báo thành công. Có tái xét điều kiện X10 theo hai X khách còn giữ không?
5. Viết bốn GWT, lần lượt cho giỏ đã chốt được mở lại, gửi cùng định danh nhưng đổi nội dung, hai hồ sơ cùng X-U2 và thu muộn. Ở nhánh thu muộn, không có thu trước 10:19; hết giữ/giải phóng hợp lệ, Y đã thuộc đơn khác; thực nhận toàn bộ tiền O4 lúc 10:21 và chính sách không tiếp tục.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Giữ ý định v6 về đúng X/Y, mã dòng, cấu hình, lượng 3/1 và phần chọn; xác nhận chủ thể và lựa chọn còn hợp lệ. OLD70 được giữ ở dấu vết yêu cầu nhưng phải xét lại hiệu lực, nên không có giảm hiện hành. Q-cũ giữ để so sánh, không làm giá thu; giá/X10/phí phải tính lại trên đúng tập chọn, khả dụng phải đọc hiện tại và kiểm tra lại tại chấp nhận. Sự đồng ý cũ không chứng minh K4 đã chấp nhận căn cứ giá/quyền/phí hiện tại hoặc tập mua của v8.
2. Q-cũ: 3×150.000+250.000−70.000+20.000 = 650.000đ. Hiện tại v6: X 480.000−48.000 = 432.000đ, Y 260.000đ, phí 35.000đ, tổng 727.000đ. Tăng 77.000đ = giá X +30.000 + giá Y +10.000 + mất OLD70 70.000 − X10 48.000 + phí 15.000. Q7 chỉ mua X: 432.000+35.000 = 467.000đ; Y chưa chọn không đóng góp nền. Phản hồi v6 không ghi đè v7. K4 chọn lại Y là thao tác mới tạo v8; cần Q8 tương ứng, đồng ý đúng bản và kiểm tra điều kiện hiện tại tại 10:04, không tự biến phản hồi cũ thành đồng ý.
3. I4 thành công trả một O4 với X:3/Y:1, nghĩa vụ 727.000đ và một lượng giữ, rồi nhận thực thu 727.000đ ở 10:08. Gửi lại cùng I4/nội dung trả cùng O4/trạng thái, không thêm thu hoặc giữ. Nếu Y đã bị giành ở nhánh độc lập, không nhận tập thiếu Y hoặc tự chuyển sang 467.000đ; giữ rõ ý định, báo thiếu và xin quyết định. Chính sách mẫu kết luận không chấp nhận thì giải phóng phần X giữ tạm nếu có, không để giỏ lỗi chiếm nguồn lực.
4. Mỗi X: 160.000−16.000 = 144.000đ; tổng X 432.000đ. X-U2 được hoàn 144.000đ. Khi HT4 chờ, quyền này đã được chiếm; không coi là “chưa hoàn nên còn nguyên để gửi thêm”. Hai thông báo cùng thành công chỉ ghi 144.000đ một lần, ròng 727.000−144.000 = 583.000đ = hai X 288.000 + Y 260.000 + phí 35.000. Không tái xét X10 vì đề bảo lưu giá ròng hàng giữ; đổi lựa chọn trước chấp nhận và trả hàng đã bán là hai căn cứ khác nhau. X nhận về chưa tự thành tồn bán.
5. Bốn GWT có thể là: (a) Given I4 đã tạo O4, When mở lại G4 và gửi I4 cũ, Then trả O4, không tái giá đơn hoặc nhân giữ; (b) Given I4 đã có kết quả X:3/Y:1, When gửi I4 với Y bỏ chọn, Then báo xung đột nội dung, không ghi lại kết quả cũ thành đơn khác; (c) Given R4/HT4 chiếm đúng X-U2, When hồ sơ khác cũng nhận trả X-U2 và HT4 chưa rõ, Then phân xử quyền theo đơn vị và giữ một hạn mức 144.000đ, không cấp thêm; (d) Given đã hết giữ hợp lệ 10:19 và Y thuộc đơn khác, When thực nhận 727.000đ lúc 10:21, Then ghi khoản thu thật cùng một nghĩa vụ hoàn 727.000đ, không lấy lại Y; chỉ xác nhận hoàn khi có kết quả. Nhánh (d) không cộng với hoàn 144.000đ của ca chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vẫn cần giữ bản giá đã xem dù không được dùng nó làm giá thu khi mở lại?
2. Phân biệt “chỉ xem không sửa giỏ” với “không cần đánh giá lại điều kiện bán”. Hai phát biểu này có đồng nghĩa không?
3. Một báo giá còn trong hạn có đủ chứng minh hàng, lượt mã và phí đều được bảo lưu không?
4. Vì sao cùng tổng tiền chưa đủ để kết luận bản cũ và bản mới có cùng ý nghĩa khi khách trả một phần?
5. Khi mở giỏ thấy yêu cầu đặt cũ chưa biết kết quả, vì sao không được coi việc không thấy mã đơn trên trình duyệt là thất bại?
6. Vì sao phải tách nhận hàng trả, duyệt quyền hoàn, hoàn đang chờ và hoàn thành công khỏi việc tăng tồn có thể bán?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Bản đã xem là căn cứ so sánh và giải thích lịch sử quyền, tổng cùng lý do thay đổi. Nó không tự tạo bảo lưu; phải gắn nhãn đúng thời điểm và không trộn các phần giảm cũ với giá hiện tại.
2. Không đồng nghĩa. Không sửa giỏ là bảo toàn nội dung ý định/phiên bản; vẫn cần tạo đánh giá hiện tại cho giá, quyền, khả dụng và giao để khách biết lựa chọn đó còn thực hiện được không. Hai lớp có thể có phiên bản và mốc thời gian riêng.
3. Không. Phạm vi bảo lưu phải chỉ rõ từng thành phần, chủ thể, lượng, cấu hình và điều kiện mất hiệu lực. Có thể giữ giá nhưng không giữ tồn, hoặc phí thay theo địa chỉ; không suy cam kết đầy đủ từ một thời hạn hiển thị.
4. Hai tổng bằng nhau có thể phân bổ khác theo đơn vị, đổi bên bán hoặc đổi điều kiện quyền. Quyền hoàn của món bị trả và cam kết khách nhận có thể đổi, nên cần so ngữ nghĩa và lưu đúng bản được chấp nhận.
5. Kết quả phía giao dịch có thể đã được tạo trong khi trình duyệt mất phản hồi. Phải xác minh đúng ý định; đã thành công thì trả cùng đơn, chưa rõ thì theo dõi trạng thái, không đặt một ý định mới gây trùng đơn/giữ/thu.
6. Chúng là các quyết định khác nhau: hàng nhận về có thể cần kiểm tra, quyền được duyệt có thể chưa gửi tiền và lệnh gửi có thể chưa có kết quả. Nếu gom chung sẽ dễ hoàn lặp, ghi hoàn khi chưa trả tiền hoặc bán lại hàng chưa đạt điều kiện.

</details>

## Checklist nghiệm thu

- [ ] Phân loại đủ ý định, dữ kiện hiện tại, kết quả tính và cam kết của từng dòng, không chỉ lưu một tổng.
- [ ] Kiểm tra quyền đọc và chủ thể trước khi trình bày thông tin giỏ cũ hoặc quyền cá nhân.
- [ ] Nêu rõ sự kiện được làm mới từng hạn; chỉ mở không kéo dài hạn sửa, mã, bảo lưu hoặc giữ.
- [ ] Giữ cấu hình/lượng yêu cầu khi thiếu hàng; không tự đổi SKU, nhà bán, lượng hoặc phương án giao để hợp lệ.
- [ ] Tái xét mã, hạng, điểm, quà và phí trên đúng tập chọn; trạng thái chưa xác định không được thay bằng số 0.
- [ ] Đối chiếu G-91: Q0 930.000đ, Q1 1.041.000đ và đủ năm nguyên nhân tăng ròng 111.000đ.
- [ ] Gắn đánh giá/báo giá/sự đồng ý với đúng phiên bản; phản hồi cũ không ghi đè nội dung mới.
- [ ] Giải quyết đơn đã có hoặc ý định chưa biết kết quả trước khi cho chấp nhận một lần đặt mới.
- [ ] Phân xử chiếc B cuối tại chấp nhận; kết quả thất bại có quy tắc cho mọi phần đã giữ tạm.
- [ ] Sau thu đủ, tác vụ hết hạn chờ thu cũ không giải phóng hàng đã chuyển phục vụ đơn.
- [ ] Hoàn một A-U1 theo O-91 là 288.000đ, ròng 753.000đ; chặn hai hồ sơ chiếm cùng quyền khi khoản đầu còn chờ.
- [ ] Kiểm tra riêng nhánh thực thu muộn, giữ trạng thái hoàn chưa rõ và không khôi phục hàng đã thuộc giao dịch khác.

## Kết luận

Mở lại giỏ cũ đúng nghĩa là giữ được ý định mà không làm sai hiện tại, đồng thời bảo vệ lịch sử giao dịch đã chốt khỏi bị giỏ mới viết lại. Đầu ra tốt cho biết phần nào còn nguyên, phần nào đổi, vì sao đổi, khách cần quyết định gì và bản nào sẽ trở thành căn cứ thu, giữ hàng hoặc hoàn sau này.

## Tài liệu tham khảo

1. [commercetools — Cart preparation and review](https://docs.commercetools.com/learning-implement-checkout/custom-checkout/cart-preparation-and-review). Tra cứu cách rà soát giỏ cũ, cập nhật giá/khuyến mãi, kiểm tra chủ thể và phiên bản trước checkout; dùng để đối chiếu mô hình tái đánh giá, không áp nguyên chính sách mẫu của bài vào mọi nền tảng.
2. [Shopify — Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu cách biểu diễn và cập nhật dòng, thuộc tính lựa chọn cùng phí giao trong phiên giỏ; đối chiếu dữ liệu lựa chọn với dữ liệu tính, không coi bản hiển thị là một đơn đã chấp nhận.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần và lựa chọn xử lý tồn khi hoàn; phân biệt thao tác hoàn tiền với quyết định nhận trả hoặc nhập lại tồn. Mọi con số và chính sách bảo lưu trong bài là giả định học tập đã nêu.

