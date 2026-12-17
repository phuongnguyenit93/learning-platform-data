# Quản trị marketplace với cân bằng cung cầu, thanh khoản và niềm tin

> **Trọng tâm bài học:** Chẩn đoán marketplace theo từng ô thị trường, từ năng lực cung thực sự đến giao dịch hoàn tất, thay vì chỉ tăng số tài khoản. **Nguyên tắc cốt lõi:** Mỗi can thiệp phải tạo giá trị cho cả hai phía, đo bằng mẫu số và thời hạn nhất quán, đồng thời bảo vệ niềm tin và tính bền vững của nền tảng.

## Mục tiêu học tập

- Phân biệt cân bằng cung cầu, thanh khoản và niềm tin bằng dấu hiệu quan sát được trong hành trình giao dịch.
- Xác định ô thị trường và quy đổi nhu cầu, năng lực cung về đơn vị tương thích, không đếm trùng lịch.
- Tính tỷ lệ ghép, hoàn tất và sử dụng cung với nhóm theo dõi, mẫu số và cửa sổ quan sát rõ ràng.
- Thiết kế quy tắc hiển thị, xác nhận lịch và xử lý ngoại lệ bằng bảng quyết định hoặc tiêu chí Given–When–Then.
- Ưu tiên một thử nghiệm theo nút thắt, kèm chỉ số bảo vệ hai phía và điều kiện dừng trước khi mở rộng.

Marketplace không chỉ là một danh sách người bán đặt cạnh một ô tìm kiếm. Đó là sản phẩm tổ chức để những người có nhu cầu và những người có khả năng đáp ứng tìm thấy nhau, thống nhất điều kiện, hoàn tất trao đổi và có lý do quay lại. Một bên có thể rất đông mà bên còn lại vẫn không tìm được đối tác phù hợp.

Bài học này dùng tình huống giả định một nền tảng đặt buổi học với gia sư để làm rõ cách Product Manager xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và lập lộ trình cho marketplace. Các con số chỉ phục vụ học tập, không phải chuẩn ngành hay dữ liệu của một doanh nghiệp.

## 1. Marketplace khác gì sản phẩm bán hàng thông thường?

Trong mô hình bán hàng trực tiếp, doanh nghiệp thường kiểm soát phần lớn hàng hóa hoặc năng lực cung ứng rồi bán cho khách. Trong marketplace, nhiều bên cung độc lập tham gia tạo ra nguồn hàng, thời gian hoặc dịch vụ. Nền tảng thiết kế cơ chế kết nối và quy tắc giao dịch, nhưng không mặc nhiên sở hữu toàn bộ nguồn cung.

| Đặc điểm | Bán hàng trực tiếp | Marketplace |
|---|---|---|
| Nguồn cung chính | Doanh nghiệp quyết định mua, sản xuất hoặc bố trí | Nhiều bên cung quyết định tham gia và duy trì hoạt động |
| Giá trị cho khách | Có hàng hoặc dịch vụ tốt để mua | Tìm được bên cung phù hợp và giao dịch đủ thuận tiện, đáng tin |
| Rủi ro sản phẩm | Khách không mua hoặc hàng không đáp ứng | Khách không tìm được bên cung; bên cung không nhận được nhu cầu; giao dịch thất bại |
| Công việc của PM | Tối ưu hành trình khách và hoạt động cung ứng | Tối ưu đồng thời hai phía, tương tác giữa họ và quy tắc của thị trường |

Ranh giới thực tế có thể pha trộn: một marketplace có thể tự cung ứng ở một số phân khúc, hoặc hỗ trợ sâu việc báo giá, thanh toán và kiểm soát chất lượng. Cần mô tả rõ nền tảng chịu trách nhiệm đến đâu thay vì chỉ gắn nhãn mô hình.

### Những dạng khác nhau cần đo khác nhau

- **Hàng hóa:** có thể tìm kiếm, đặt mua, giao nhận và trả hàng. Kho hàng hiển thị không đồng nghĩa hàng còn mua được.
- **Dịch vụ theo lịch:** thời gian của bên cung có tính dễ mất đi. Một giờ trống tối nay không thể lưu kho cho tuần sau.
- **Công việc dự án:** hai bên thường cần trao đổi phạm vi và báo giá; ghép đôi nhanh chưa chắc tốt hơn ghép đôi đúng năng lực.
- **Rao vặt hoặc tạo đầu mối:** nền tảng có thể quan sát lượt liên hệ nhưng không quan sát đầy đủ giao dịch cuối cùng. Khi đó không được gọi mọi lượt liên hệ là đơn hoàn tất.

Ví dụ xuyên suốt: phụ huynh muốn đặt gia sư Toán lớp 9, học trực tuyến buổi tối. Gia sư muốn nhận lịch phù hợp với chuyên môn, mức phí và thời gian của mình. Nền tảng cần tạo giá trị cho cả hai, không chỉ tăng số hồ sơ gia sư.

## 2. Ba bài toán gắn liền: cân bằng, thanh khoản và niềm tin

**Cân bằng cung cầu** là sự phù hợp giữa nhu cầu và năng lực đáp ứng trong một phạm vi cụ thể. Cân bằng không có nghĩa số người mua bằng số người bán. Một gia sư có thể dạy nhiều buổi; một phụ huynh có thể tìm nhiều lần nhưng chỉ muốn mua một buổi.

**Thanh khoản** là khả năng một nhu cầu hợp lệ hoặc một đơn vị cung có thể tìm được đối tác phù hợp trong khoảng thời gian chấp nhận được. Đây là khái niệm về khả năng trao đổi trên nền tảng, không phải số dư tiền mặt của công ty.

**Niềm tin** là mức độ người tham gia có cơ sở để kỳ vọng rằng thông tin, hành vi của đối tác và cách nền tảng xử lý vấn đề sẽ đáng tin cậy. Niềm tin không chỉ đến từ sao đánh giá; nó còn đến từ lịch trống chính xác, điều kiện giá rõ ràng, cam kết có thể thực thi và giải quyết tranh chấp nhất quán.

Ba yếu tố tác động qua lại:

```mermaid
flowchart TD
    A["Nguồn cung phù hợp, còn khả dụng"] --> B["Khách tìm được lựa chọn đáp ứng nhu cầu"]
    B --> C["Hai phía xác nhận điều kiện giao dịch"]
    C --> D["Giao dịch hoàn tất, trải nghiệm đáng tin"]
    D --> E["Khách quay lại, bên cung nhận được giá trị"]
    E --> F["Bên cung tiếp tục mở bán và duy trì chất lượng"]
    F --> A
    C --> G["Hủy hoặc không thực hiện cam kết"]
    G --> H["Xử lý sự cố và sửa nguyên nhân"]
    H --> A
```

Vòng lặp chỉ có ích khi các mắt xích thực sự hoạt động. Thêm nhiều hồ sơ chất lượng thấp có thể làm tìm kiếm khó hơn, tạo nhiều lần bị từ chối và làm suy giảm niềm tin. Hiệu ứng mạng lưới không tự xuất hiện chỉ vì tổng số tài khoản tăng.

## 3. Chọn đúng đơn vị thị trường trước khi đọc số liệu

### 3.1. Một marketplace thường gồm nhiều “ô thị trường”

Một **ô thị trường** là phạm vi trong đó cung và cầu đủ khả năng thay thế cho nhau. Tùy sản phẩm, phạm vi này có thể được xác định bởi:

- Vị trí và bán kính phục vụ.
- Danh mục, chuyên môn hoặc loại hàng.
- Khoảng giá và yêu cầu chất lượng.
- Khung thời gian người dùng cần giao dịch.
- Điều kiện quan trọng như ngôn ngữ, hình thức trực tuyến hay trực tiếp.

Với ví dụ gia sư, “Toán lớp 9, trực tuyến, tối ngày thường, khoảng giá phù hợp” có thể là một ô thị trường. Một gia sư dạy tiếng Anh vào buổi sáng không giải quyết được thiếu cung trong ô này.

Không chia nhỏ đến mức mỗi ô chỉ có vài quan sát rồi kết luận chắc chắn. Có thể dùng một số chiều quan trọng nhất để vận hành, gộp các ô có tính thay thế cao và xem xu hướng nhiều kỳ khi dữ liệu còn ít.

### 3.2. Đếm năng lực đáp ứng, không chỉ đếm hồ sơ

Các khái niệm sau không thể thay thế cho nhau:

| Khái niệm | Ví dụ | Rủi ro nếu dùng nhầm |
|---|---|---|
| Nguồn cung đã đăng ký | 500 hồ sơ gia sư | Bao gồm người đã ngừng dạy |
| Nguồn cung đủ điều kiện | 200 hồ sơ đáp ứng yêu cầu nền tảng | Có thể không còn lịch trống |
| Nguồn cung đang hoạt động | 80 gia sư có hoạt động gần đây | Có thể chỉ sửa hồ sơ, không nhận học sinh |
| Nguồn cung khả dụng | 40 gia sư đang mở lịch phù hợp | Một người có thể mở nhiều hoặc ít giờ |
| Năng lực cung có thể bán | 160 giờ học phù hợp trong tuần | Phải tránh đếm trùng cùng một giờ cho nhiều ô |

Một người dạy được cả Toán và Lý không có hai giờ cung nếu chỉ còn một giờ trống. Nếu cùng một khung giờ được công bố trên nhiều nền tảng, lịch của nền tảng mình có thể thay đổi trước khi có đơn. Đây là lý do cần theo dõi độ mới và độ chính xác của thông tin khả dụng.

Ở phía cầu, một người tìm năm lần chưa chắc có năm nhu cầu độc lập. Hãy chọn đơn vị đo theo quyết định thực tế: người dùng, phiên tìm kiếm, yêu cầu đặt lịch hoặc đơn hàng, rồi dùng nhất quán.

## 4. Thiết kế hành trình giá trị cho cả hai phía

PM cần hiểu mỗi phía “thuê” nền tảng để làm việc gì và rào cản nào khiến họ rời đi.

| Phía | Việc cần hoàn thành | Dấu hiệu nhận giá trị ban đầu | Lý do thường rời đi |
|---|---|---|---|
| Phụ huynh | Tìm gia sư phù hợp và đặt được buổi học | Hoàn tất buổi học đầu tiên đáp ứng kỳ vọng | Không có lịch phù hợp, giá không rõ, gia sư hủy |
| Gia sư | Có học sinh phù hợp với công sức bỏ ra | Hoàn tất buổi dạy có thu nhập | Không có yêu cầu phù hợp, nhiều yêu cầu rác, chờ quá lâu |

Không nên lấy “tạo tài khoản” làm bằng chứng đủ cho việc kích hoạt. Gia sư hoàn thành hồ sơ nhưng không bao giờ có yêu cầu phù hợp chưa thực sự nhận được giá trị.

Hãy vẽ hai phễu nối với nhau:

```mermaid
flowchart LR
    A["Phụ huynh có nhu cầu"] --> B["Tìm lựa chọn phù hợp"]
    B --> C["Gửi yêu cầu hợp lệ"]
    D["Gia sư đủ điều kiện"] --> E["Mở lịch còn khả dụng"]
    E --> B
    E --> F["Nhận yêu cầu phù hợp"]
    C --> F
    F --> G["Chấp nhận và xác nhận lịch"]
    G --> H["Buổi học diễn ra"]
    H --> I["Hoàn tất và ghi nhận kết quả"]
    I --> J["Hai phía quay lại"]
    F --> K["Từ chối hoặc hết hạn"]
    K --> B
```

Mỗi điểm rơi cần có nguyên nhân riêng. “Không gửi yêu cầu” có thể do không có lựa chọn phù hợp, không hiểu giá, chưa tin người dạy hoặc chỉ đang tham khảo. Không thể chọn giải pháp đúng chỉ từ một tỷ lệ chuyển đổi tổng.

Nghiên cứu định tính nên lấy cả người đã giao dịch, người tìm nhưng thất bại, bên cung có nhiều đơn và bên cung không có đơn. Chỉ phỏng vấn nhóm thành công sẽ che mất rào cản thanh khoản.

## 5. Đo thanh khoản: thống nhất sự kiện, mẫu số và thời hạn

### 5.1. Viết “hợp đồng chỉ số” trước khi xây bảng điều khiển

Với mỗi chỉ số, cần ghi rõ:

1. Đơn vị được đếm: người, phiên, yêu cầu, đơn hay giờ cung.
2. Điều kiện đưa vào và loại trừ, chẳng hạn dữ liệu thử nghiệm, bot hoặc yêu cầu trùng.
3. Ô thị trường và khoảng thời gian quan sát.
4. Trạng thái được tính là thành công.
5. Thời hạn để đánh giá kết quả và cách xử lý các quan sát chưa đủ thời gian.

Ví dụ: một “yêu cầu hợp lệ” đã có môn học, lịch mong muốn, khoảng giá và được gửi bởi tài khoản không phải thử nghiệm. Chấp nhận trong 24 giờ nghĩa là yêu cầu được xác nhận bởi một gia sư phù hợp trong vòng 24 giờ kể từ lúc gửi. Đây là cam kết đo lường giả định của bài học, không phải thời hạn phù hợp với mọi marketplace.

### 5.2. Nhóm chỉ số phía cầu

**Tỷ lệ tìm kiếm không có lựa chọn khả dụng**

```text
Số phiên tìm kiếm hợp lệ không có lựa chọn phù hợp, còn khả dụng
÷ Tổng số phiên tìm kiếm hợp lệ
```

“Có kết quả” phải có ý nghĩa thực tế. Mười hồ sơ không nhận lịch mong muốn vẫn có thể là không có lựa chọn khả dụng. Nếu chỉ đo số trang kết quả rỗng, cần đặt tên đúng và không suy diễn rằng mọi phiên còn lại đều có thể đặt được.

**Tỷ lệ ghép thành công trong thời hạn**

```text
Số yêu cầu hợp lệ được xác nhận với bên cung phù hợp trong thời hạn
÷ Tổng số yêu cầu hợp lệ đã đủ thời gian quan sát
```

**Tỷ lệ hoàn tất theo nhu cầu đầu vào**

```text
Số yêu cầu hợp lệ dẫn đến một giao dịch hoàn tất
÷ Tổng số yêu cầu hợp lệ của cùng nhóm theo dõi đã đủ thời gian quan sát
```

Tỷ lệ này khác với tỷ lệ hoàn tất trên đơn đã xác nhận. Chỉ số thứ nhất phản ánh khả năng biến nhu cầu thành kết quả; chỉ số thứ hai giúp hiểu độ tin cậy sau khi đã ghép.

**Thời gian đến khi ghép thành công** nên xem phân vị, ví dụ trung vị và p90, thay vì chỉ trung bình. Nếu chỉ tính trên các yêu cầu đã ghép, cần công bố điều đó và trình bày kèm tỷ lệ chưa ghép. Một hệ thống bỏ lại nhiều yêu cầu khó vẫn có thể có thời gian ghép của nhóm thành công rất đẹp.

### 5.3. Nhóm chỉ số phía cung

**Mức sử dụng năng lực cung**

```text
Số giờ cung được dùng cho giao dịch hoàn tất
÷ Tổng số giờ cung thực sự mở để bán trong cùng phạm vi
```

Trong bài này, giờ được tính theo thời lượng dạy chuẩn hóa; không đưa giờ tạm khóa hoặc ngoài vùng phục vụ vào mẫu số. Nếu dùng giờ đã được đặt thay vì giờ đã hoàn tất, phải đặt tên khác để không che giấu hủy lịch.

Ngoài mức sử dụng, cần xem:

- Thời gian từ lúc bên cung đủ điều kiện, mở bán đến giao dịch đầu tiên.
- Tỷ lệ bên cung nhận được ít nhất một yêu cầu phù hợp trong kỳ.
- Số giao dịch hoặc thu nhập ròng phân bố theo nhóm bên cung.
- Tỷ lệ chấp nhận, phản hồi và hủy từ phía cung.
- Tỷ lệ bên cung tiếp tục mở bán ở những kỳ sau.

Mức sử dụng quá thấp khiến bên cung không muốn ở lại. Nhưng ép mức sử dụng sát 100% có thể khiến khách mới không còn lựa chọn và làm tăng thời gian chờ. Mục tiêu phụ thuộc vào mức biến động nhu cầu, khả năng bổ sung cung và lời hứa dịch vụ.

### 5.4. Không có một tỷ lệ cung/cầu chuẩn cho mọi thị trường

So sánh 100 người mua với 100 người bán gần như vô nghĩa nếu không biết tần suất mua và năng lực mỗi người bán. Khi cần ước lượng vận hành, hãy quy đổi về đơn vị tương thích:

```text
Nhu cầu dự kiến: số buổi học đủ điều kiện trong một tuần
Năng lực khả dụng: số buổi có thể bán trong cùng tuần, đúng môn và khung giờ
```

Tổng năng lực bằng tổng nhu cầu vẫn không bảo đảm ghép được: có thể thừa buổi sáng nhưng thiếu buổi tối. Vì vậy phải kết hợp quy mô với phân bố và mức độ phù hợp.

## 6. Chẩn đoán mất cân bằng trước khi chọn tính năng

| Quan sát | Giả thuyết cần kiểm chứng | Kiểm tra tiếp theo | Can thiệp có thể thử |
|---|---|---|---|
| Nhiều phiên không có lịch phù hợp | Thiếu cung thật ở một số khung giờ | Lịch khả dụng theo môn, giá, giờ; yêu cầu chưa được đáp ứng | Tuyển cung đúng ô; khuyến khích mở lịch cần thiết |
| Có nhiều lựa chọn nhưng ít gửi yêu cầu | Giá trị chưa rõ, giá không phù hợp hoặc thiếu niềm tin | Phỏng vấn người rời đi; xem chi phí đầy đủ và thông tin hồ sơ | Làm rõ tổng giá, chuyên môn, điều kiện học thử |
| Nhiều yêu cầu nhưng ít chấp nhận | Lịch cũ, thông báo chậm hoặc yêu cầu không phù hợp | Lý do từ chối, độ mới lịch, độ trễ phản hồi | Nhắc xác nhận lịch, lọc điều kiện trước khi gửi |
| Xác nhận tốt nhưng hoàn tất thấp | Hủy, vắng mặt hoặc kỳ vọng sai | Tách bên hủy, thời điểm, lý do và hoàn tiền | Nhắc lịch, chính sách hủy rõ, quy trình xử lý sự cố |
| Nhiều bên cung không có đơn | Thừa cung hoặc phân phối cơ hội lệch | Phân bố lượt hiển thị, điều kiện nhận việc và chất lượng | Dừng tuyển đại trà; cải thiện khám phá và phân phối phù hợp |
| Khách mua một lần rồi rời đi | Chất lượng chưa tốt hoặc nhu cầu vốn ít lặp lại | Nhóm quay lại theo chu kỳ nhu cầu, phản hồi sau giao dịch | Cải thiện kết quả cốt lõi hoặc điều chỉnh kỳ vọng giữ chân |

Một dấu hiệu có thể có nhiều nguyên nhân. “Ít giao dịch” chưa đủ để kết luận cần giảm giá. Nếu nguyên nhân là gia sư không phản hồi, trợ giá cho phụ huynh có thể chỉ tạo thêm yêu cầu thất bại.

### Kiểm tra trước khi mở rộng địa bàn hoặc danh mục

- Ô hiện tại đã có giao dịch lặp lại mà không phụ thuộc hoàn toàn vào đội vận hành chưa?
- Sự thiếu hụt ở ô mới có thể được nguồn cung hiện tại đáp ứng không?
- Có đủ nhu cầu tập trung để bên cung mới nhận giá trị sớm không?
- Đội hỗ trợ có khả năng giải quyết sự cố và bảo vệ tiêu chuẩn chất lượng không?

Mở thêm mười danh mục không nhất thiết tốt hơn làm một danh mục đạt thanh khoản. Mỗi danh mục mới có thể tạo một bài toán khởi động riêng.

## 7. Khởi động thị trường: tập trung giá trị thay vì tạo quy mô giả

Bài toán ban đầu thường là: khách không đến vì ít bên cung; bên cung không tham gia vì ít khách. PM cần tìm cách tạo giao dịch có ích trong phạm vi hẹp.

### 7.1. Chọn một ngách có lý do thắng

Một ngách tốt có nhu cầu đủ rõ, khả năng tiếp cận hai phía và lời hứa sản phẩm mà đội ngũ thực hiện được. Ví dụ: chỉ hỗ trợ Toán lớp 9 trực tuyến vào buổi tối, thay vì mọi môn học ở mọi trình độ.

Đây là giả thuyết định vị: “Phụ huynh trong ngách này coi lịch tối đáng tin và khả năng chọn người phù hợp quan trọng hơn số lượng hồ sơ rất lớn.” Cần kiểm chứng bằng hành vi tìm, đặt và học thực tế, không chỉ bằng lời đồng ý khi phỏng vấn.

### 7.2. Dùng vận hành thủ công để học, không để ngụy trang sản phẩm

Trong giai đoạn đầu, đội ngũ có thể hỗ trợ ghép lịch hoặc xác nhận thông tin. Cần ghi lại:

- Những bước vận hành đã làm thay người dùng.
- Thời gian và chi phí trên mỗi giao dịch.
- Trường hợp nào không thể xử lý được.
- Kết quả nào sẽ mất đi nếu bỏ hỗ trợ thủ công.

Nếu 80% giao dịch cần nhân viên gọi nhiều lần, tỷ lệ hoàn tất cao chưa chứng minh được luồng tự phục vụ đã tốt. Tuy vậy, dữ liệu vận hành có thể chỉ ra phần nào đáng tự động hóa trước.

Không tạo hồ sơ giả, lịch giả, đánh giá giả hoặc số lượng giao dịch giả để làm thị trường có vẻ đông. Đó không phải giải pháp cho bài toán khởi động và sẽ làm hỏng niềm tin.

### 7.3. Trợ giá phải gắn với nút thắt

- Thiếu cung giờ tối: thử khuyến khích mở và thực hiện buổi dạy đúng khung thiếu.
- Có cung tốt nhưng khách ngại thử: thử ưu đãi cho buổi đầu với điều kiện minh bạch.
- Nhiều người đăng ký nhưng không giao dịch: không tiếp tục thưởng đăng ký nếu việc đó không tạo giá trị.

Trước khi chạy, xác định đối tượng, ngân sách tối đa, thời hạn, hành vi được thưởng, cách chống lạm dụng và điều kiện kết thúc. Theo dõi kết quả sau khi ưu đãi dừng. Giao dịch được mua hoàn toàn bằng trợ giá không tự chứng minh nhu cầu bền vững.

## 8. Thiết kế cơ chế ghép đôi và quy tắc phân phối cơ hội

Công cụ ghép đôi có thể là tìm kiếm tự chọn, gửi yêu cầu cho nhiều bên cung, đấu giá, báo giá hoặc điều phối trực tiếp. Không có cơ chế tốt nhất độc lập với đặc điểm giao dịch.

### 8.1. Ưu tiên khả năng đáp ứng trước độ phổ biến

Trong tìm kiếm gia sư, một thứ tự cân nhắc hợp lý để thử nghiệm là:

1. Loại những lựa chọn không đáp ứng điều kiện bắt buộc.
2. Kiểm tra lịch còn khả dụng và mức phí phù hợp.
3. Xếp theo mức phù hợp về chuyên môn và nhu cầu.
4. Cân nhắc độ tin cậy thực hiện và chất lượng quan sát được.
5. Dành cơ hội khám phá có kiểm soát cho bên cung mới đủ điều kiện.

Nếu chỉ xếp theo tổng số đánh giá, gia sư cũ có thể tiếp tục nhận phần lớn cơ hội trong khi gia sư mới không đủ giao dịch để chứng minh năng lực. Nhưng chia đều hiển thị một cách máy móc cũng có thể làm giảm chất lượng ghép. PM cần cân bằng khám phá với mức phù hợp và an toàn, không hứa rằng mọi bên cung sẽ có số đơn bằng nhau.

Nếu có vị trí được tài trợ, phải giúp người dùng nhận biết và không bỏ qua các điều kiện phù hợp bắt buộc chỉ vì bên cung trả phí.

### 8.2. Giảm tắc nghẽn do cách gửi yêu cầu

Cho phép một khách gửi hàng chục yêu cầu cùng lúc có thể làm số đầu mối tăng nhưng khiến bên cung lãng phí thời gian. Các phương án cần thử gồm:

- Chỉ gửi đến bên cung đáp ứng điều kiện và còn năng lực.
- Giới hạn số yêu cầu đang chờ khi có lý do rõ ràng.
- Hết hạn hoặc đóng các yêu cầu còn lại khi một giao dịch đã được xác nhận.
- Phân biệt “quan tâm” với “sẵn sàng đặt” trong giao diện và dữ liệu.
- Làm rõ lúc nào lịch được giữ, giữ bao lâu và khi nào được giải phóng.

Đây là quyết định sản phẩm có tác động đến cả hai phía. Phải đo cả tốc độ tìm được người của khách lẫn công sức xử lý yêu cầu không thành công của bên cung.

### 8.3. Giá là một tín hiệu, không phải lời giải duy nhất

Tăng giá khi thiếu cung có thể khiến một phần nhu cầu dịch chuyển hoặc khiến bên cung sẵn sàng mở thêm lịch. Nhưng không thể tạo ngay chuyên môn hoặc uy tín còn thiếu. Thay đổi giá cũng có thể làm giảm khả năng tiếp cận và cảm giác công bằng.

Trước khi thay đổi cơ chế giá, cần làm rõ bên nào quyết định giá, ai chịu chi phí, cách thông báo, tác động phân phối và giới hạn kinh doanh liên quan. Với sản phẩm thực tế, phải có đánh giá phù hợp về điều khoản và yêu cầu pháp lý tại thị trường triển khai.

## 9. Niềm tin phải được thiết kế trên toàn bộ vòng đời giao dịch

### Trước giao dịch: giúp người dùng đưa ra quyết định có cơ sở

- Hồ sơ mô tả rõ chuyên môn, phạm vi phục vụ và lịch cập nhật.
- Phân biệt tự khai với thông tin đã được kiểm tra; nhãn xác minh phải nói đúng điều đã xác minh.
- Hiển thị tổng giá và khoản có thể phát sinh trước khi người dùng cam kết.
- Nêu rõ điều kiện hủy, thay đổi lịch, hoàn tiền và trách nhiệm mỗi bên.
- Trình bày đánh giá cùng ngữ cảnh, số lượng và độ mới; không biến một điểm số ít dữ liệu thành bảo đảm chất lượng.

Xác minh danh tính không đồng nghĩa xác minh chuyên môn, và cả hai cũng không bảo đảm mọi giao dịch sẽ an toàn. Một nhãn quá rộng có thể làm người dùng tin vượt quá bằng chứng thật sự.

### Trong giao dịch: giảm bất định và lưu được bằng chứng phù hợp

- Trạng thái xác nhận và thông báo thay đổi phải nhất quán cho cả hai phía.
- Kênh trao đổi giúp thống nhất phạm vi và các thay đổi quan trọng.
- Có cách báo sự cố hoặc yêu cầu hỗ trợ dễ tìm.
- Nếu nền tảng có vai trò trong thanh toán, mô tả rõ thời điểm thu, hoàn và chi trả; không hứa cơ chế giữ tiền mà hệ thống không có.

Chỉ thu thập và lưu thông tin cần thiết cho mục đích đã thông báo. Truy cập hồ sơ, tài liệu nhận diện hoặc nội dung nhạy cảm phải được giới hạn theo vai trò và nhu cầu xử lý, không để lộ cho bên không liên quan.

### Sau giao dịch: sửa sai đáng tin hơn chỉ xin thêm đánh giá

Một luồng xử lý tranh chấp nên có:

1. Cách tiếp nhận và phân loại mức độ nghiêm trọng.
2. Thông tin cần thu từ hai bên và người có quyền xem.
3. Thời hạn phản hồi dự kiến và người chịu trách nhiệm.
4. Tiêu chí ra quyết định được áp dụng nhất quán.
5. Cách thông báo, thực hiện biện pháp khắc phục và kháng nghị.
6. Vòng phản hồi để sửa nguyên nhân gây sự cố lặp lại.

Đánh giá có thể bị thiên lệch, bị thao túng hoặc bị trả đũa. Nên phân biệt đánh giá gắn với giao dịch quan sát được, có kênh báo cáo và cơ chế xem xét. Không xóa mọi đánh giá tiêu cực chỉ vì nó làm giảm chuyển đổi.

### Niềm tin cũng bao gồm đối xử công bằng với bên cung

Bên cung cần biết vì sao khoản thanh toán bị giữ, vì sao tài khoản bị hạn chế hoặc vì sao một đơn bị hủy. Với các quyết định ảnh hưởng lớn, cần lộ trình xem xét và kháng nghị phù hợp. Một quy trình bảo vệ khách nhưng tùy tiện với bên cung có thể làm mất nguồn cung tốt.

Số khiếu nại giảm chưa chắc chất lượng tăng: nút báo cáo có thể khó tìm hơn. Cần đọc cùng tỷ lệ báo cáo được tiếp nhận, kết quả xử lý, phản hồi sau hỗ trợ và hành vi rời bỏ.

## 10. Bền vững kinh tế: tách giá trị giao dịch khỏi doanh thu và lợi nhuận

**GMV** là tổng giá trị giao dịch theo định nghĩa nền tảng chọn. Cần nói rõ tính lúc đặt hay hoàn tất, trước hay sau hoàn tiền và gồm những khoản nào. GMV không phải toàn bộ doanh thu của marketplace.

**Take rate** thường được dùng để chỉ tỷ lệ doanh thu nền tảng so với giá trị giao dịch tương ứng. Có thể có nhiều cách tính doanh thu và mẫu số; hãy công bố cách dùng thay vì so sánh các con số không cùng cơ sở.

**Lãi đóng góp** là số còn lại sau khi trừ những chi phí biến đổi được quy định trong mô hình phân tích. Đây không mặc nhiên là lợi nhuận ròng vì còn chi phí cố định, thuế và các khoản khác.

### Ví dụ tính theo một nhóm đơn đã có kết quả

Giả sử mọi buổi trong ví dụ dài một giờ, giá 250.000 đồng/buổi. Trong cùng nhóm theo dõi:

- Có 120 buổi được xác nhận, giá trị lúc xác nhận là 30.000.000 đồng.
- 20 buổi bị hủy và hoàn đủ, không thu hoa hồng.
- 100 buổi hoàn tất, không có hoàn tiền một phần hoặc giao dịch đang chờ xử lý.
- Giá trị hoàn tất sau phần hủy là 25.000.000 đồng.
- Nền tảng thu hoa hồng 12% trên giá trị hoàn tất: 3.000.000 đồng.
- Chi phí xử lý thanh toán thực tế của cả nhóm, gồm tác động hoàn tiền, là 600.000 đồng.
- Chi phí hỗ trợ biến đổi là 500.000 đồng; ưu đãi do nền tảng tài trợ là 1.200.000 đồng.

```text
Lãi đóng góp theo phạm vi chi phí của ví dụ
= 3.000.000 − 600.000 − 500.000 − 1.200.000
= 700.000 đồng

Lãi đóng góp trên mỗi buổi hoàn tất
= 700.000 ÷ 100
= 7.000 đồng/buổi
```

Kết quả này chưa trừ chi phí phát triển sản phẩm, nhân sự cố định và các khoản ngoài phạm vi giả định. Khoản chuyển cho gia sư không được trừ thêm lần nữa nếu doanh thu đang được ghi nhận là phần hoa hồng, không phải toàn bộ giá trị buổi học.

Nếu cần thêm 1.000.000 đồng ưu đãi để có đúng cùng kết quả giao dịch, lãi đóng góp của nhóm trở thành âm 300.000 đồng. Vì vậy, “GMV tăng” không đủ để kết luận một chương trình tăng trưởng thành công.

### Giao dịch ra ngoài nền tảng và tham gia nhiều nền tảng

Người dùng có thể gặp nhau trên nền tảng rồi giao dịch ở nơi khác; bên cung cũng có thể hoạt động trên nhiều nền tảng. Không nên suy ra mọi trường hợp ngừng giao dịch đều là hành vi né phí.

Cần tìm hiểu giá trị còn thiếu: đặt lại có tiện không, phí có tương xứng không, hỗ trợ có hữu ích không, thanh toán có đáng tin không? Ưu tiên tạo lý do thật để giao dịch tiếp tục trên nền tảng thay vì tăng rào cản hoặc thu thập thông tin quá mức. Nếu chỉ quan sát được lượt liên hệ, phải công bố giới hạn khi ước tính giá trị giao dịch sau đó.

## 11. Chọn mục tiêu và ưu tiên lộ trình theo nút thắt

Một chỉ số kết quả trung tâm có thể là **số giao dịch hoàn tất đáp ứng tiêu chí chất lượng** trong ô thị trường mục tiêu. “Đáp ứng tiêu chí chất lượng” phải có định nghĩa quan sát được và thời hạn ổn định, chẳng hạn không có sự cố đã được xác nhận thuộc nhóm nghiêm trọng trong cửa sổ theo dõi đã chọn. Không nên tùy ý đổi tiêu chí để làm số đẹp hơn.

Chỉ số trung tâm cần được đọc cùng các chỉ số bảo vệ:

| Mục tiêu | Chỉ số dẫn dắt hoặc chẩn đoán | Chỉ số bảo vệ |
|---|---|---|
| Khách tìm được bên cung | Lựa chọn khả dụng, ghép trong thời hạn | Hủy, khiếu nại, chi phí khách phải trả |
| Bên cung nhận giá trị | Thời gian đến đơn đầu, mức sử dụng | Thu nhập sau phí, công sức xử lý đầu mối không phù hợp |
| Giao dịch đáng tin | Phản hồi đúng hạn, lịch chính xác | Sự cố chất lượng, tranh chấp, khả năng kháng nghị |
| Tăng trưởng bền vững | Giao dịch lặp lại, quay lại không ưu đãi | Lãi đóng góp, trợ giá, chi phí hỗ trợ |

### Một bản ghi quyết định ưu tiên ngắn

Thay vì ghi “làm AI matching”, hãy ghi:

> Trong ô Toán lớp 9 buổi tối, nhiều yêu cầu bị từ chối vì lịch không còn đúng. Giả thuyết: yêu cầu gia sư xác nhận lại lịch sắp tới và tạm ngừng hiển thị lịch quá hạn sẽ tăng tỷ lệ ghép trong thời hạn. Thử trong phạm vi nhỏ; đo cả số yêu cầu thành công, lượng cung còn hiển thị và tỷ lệ gia sư rời bỏ. Chưa ưu tiên gợi ý thông minh cho đến khi lịch đủ đáng tin.

So sánh giải pháp bằng giá trị cho người dùng ở nút thắt, bằng chứng hiện có, rủi ro và chi phí triển khai. Không cộng cơ học hai phía thành một điểm “hài lòng chung”: một cải tiến cho khách có thể chuyển toàn bộ chi phí sang bên cung.

### Lộ trình theo điều kiện mở khóa

1. **Khởi động:** chứng minh có giao dịch thật trong một ngách và biết chi phí hỗ trợ.
2. **Tạo độ tin cậy:** sửa lịch, phản hồi, hủy và xử lý sự cố đủ để hai phía muốn quay lại.
3. **Tăng hiệu quả:** tự động hóa bước lặp lại, cải thiện ghép và giảm chi phí biến đổi.
4. **Mở rộng:** sang ô thị trường lân cận khi mô hình cung, cầu và vận hành có thể tái tạo.

Đây là trình tự suy nghĩ, không phải lịch cố định. Vấn đề an toàn nghiêm trọng phải xử lý ngay, không chờ đến một giai đoạn trên lộ trình. Mỗi bước cần điều kiện tiếp tục, điều kiện tạm dừng và người chịu trách nhiệm.

## 12. Thử nghiệm marketplace: chú ý tác động chéo giữa người dùng

Thử nghiệm A/B ngẫu nhiên theo từng người dùng có thể khó diễn giải khi hai nhóm dùng chung nguồn cung. Nếu nhóm thử nghiệm được xếp lịch ưu tiên và chiếm các khung giờ tốt, nhóm đối chứng có thể tệ đi. Chênh lệch quan sát được không nhất thiết là phần tăng thêm mà toàn thị trường nhận được.

### Thiết kế thử nghiệm theo cơ chế tác động

- **Ngẫu nhiên theo người dùng:** phù hợp hơn khi thay đổi ít ảnh hưởng đến năng lực chung, nhưng vẫn phải kiểm tra tác động chéo.
- **Theo cụm thị trường:** có thể tách theo khu vực hoặc danh mục khi các cụm ít chia sẻ cung cầu. Cần đủ cụm và chú ý khác biệt ban đầu.
- **Luân phiên theo thời gian:** cả thị trường chuyển qua lại giữa các điều kiện trong các khoảng được thiết kế trước. Phải xử lý mùa vụ, giờ cao điểm và hiệu ứng còn kéo dài từ khoảng trước.
- **Thí điểm vận hành:** dùng khi lượng giao dịch còn thấp; giúp tìm lỗi và học cơ chế nhưng không nên trình bày như bằng chứng nhân quả mạnh nếu thiếu đối chứng phù hợp.

Không có lựa chọn nào tự động loại hết sai lệch. Với thay đổi giá, phân phối cơ hội hoặc can thiệp rộng vào năng lực chung, cần phối hợp người có chuyên môn phân tích để thiết kế và ước lượng phù hợp.

### Phiếu giả thuyết mẫu

```text
Vấn đề: nhiều lịch được hiển thị nhưng không còn khả dụng.
Đối tượng: gia sư mở lịch trong ô thị trường mục tiêu.
Can thiệp: nhắc xác nhận lịch; lịch quá hạn không tiếp tục được hiển thị.
Giả thuyết: giảm yêu cầu bị từ chối vì lịch cũ, tăng ghép đúng hạn.
Kết quả chính: yêu cầu hợp lệ được ghép trong thời hạn.
Chẩn đoán: độ mới lịch, số giờ cung hiển thị, lý do từ chối.
Bảo vệ: hủy sau xác nhận, gia sư ngừng mở lịch, chi phí hỗ trợ.
Quy tắc: xác định trước thời gian, mức bằng chứng và điều kiện dừng.
```

Trước khi chạy, kiểm tra sự kiện dữ liệu, tổ chức hỗ trợ, khả năng quay lui và cách thông báo cần thiết cho hai phía. Khi đánh giá, đọc cả số lượng giao dịch tuyệt đối và tỷ lệ: một tỷ lệ có thể tăng chỉ vì mẫu số hoặc cơ cấu người dùng thay đổi.

## 13. Sản phẩm mẫu: quyết định sửa lịch trước khi tăng cung

### Dữ kiện để tự phân tích

Nền tảng giả định theo dõi hai ô thị trường trong một nhóm yêu cầu đã đủ thời gian quan sát. Mỗi yêu cầu có thể tạo tối đa một buổi học một giờ. Các giờ cung được phân bổ riêng cho từng ô, không bị đếm trùng. Mọi buổi hoàn tất đều có giá 250.000 đồng. Không có buổi hoàn tất từ nhóm yêu cầu khác trong các số liệu dưới đây.

| Chỉ số | Ô A: Toán lớp 9 buổi tối | Ô B: tiếng Anh buổi sáng |
|---|---:|---:|
| Yêu cầu hợp lệ | 200 | 100 |
| Yêu cầu được xác nhận trong 24 giờ | 120 | 90 |
| Buổi hoàn tất từ các xác nhận trên | 100 | 72 |
| Buổi bị hủy sau xác nhận | 20 | 18 |
| Giờ cung thực sự mở bán | 160 | 300 |
| Xác nhận sau thời hạn 24 giờ | 0 | 0 |

Bổ sung từ dữ liệu vận hành:

- Trong 80 yêu cầu không được xác nhận của ô A, 50 trường hợp ghi nhận không có lựa chọn đáp ứng lịch mong muốn; 30 trường hợp còn lại chưa rõ nguyên nhân.
- Trong 20 buổi hủy của ô A, 12 do gia sư hủy, 8 do phụ huynh hủy.
- Trong 18 buổi hủy của ô B, 12 do phụ huynh hủy, 6 do gia sư hủy.
- Lý do được ghi nhận cần được kiểm tra mẫu vì người dùng có thể chọn mục gần đúng thay vì nguyên nhân thật.
- Chưa có dữ liệu đủ về thu nhập ròng, quay lại và chi phí thu hút của hai ô.

Hãy trả lời trước khi xem phần đối chiếu:

1. Tính tỷ lệ ghép trong thời hạn, tỷ lệ hoàn tất trên yêu cầu, tỷ lệ hoàn tất trên xác nhận và mức sử dụng cung của từng ô.
2. Tổng số hồ sơ hoặc tổng tỷ lệ ghép có đủ để quyết định tuyển thêm gia sư trên toàn nền tảng không?
3. Chọn một giả thuyết ưu tiên cho mỗi ô và nêu bằng chứng cần bổ sung.
4. Đề xuất một can thiệp nhỏ cùng ít nhất hai chỉ số bảo vệ.
5. Có thể kết luận ô B có lợi nhuận tốt hơn ô A không? Vì sao?

<details>
<summary>Đối chiếu năm quyết định của tình huống mẫu</summary>

| Phép tính | Ô A | Ô B |
|---|---:|---:|
| Ghép trong 24 giờ | 120 / 200 = 60% | 90 / 100 = 90% |
| Hoàn tất trên yêu cầu | 100 / 200 = 50% | 72 / 100 = 72% |
| Hoàn tất trên xác nhận | 100 / 120 ≈ 83,3% | 72 / 90 = 80% |
| Sử dụng giờ cung | 100 / 160 = 62,5% | 72 / 300 = 24% |

Toàn nhóm có 210/300 = 70% yêu cầu được ghép trong thời hạn. Con số này che đi khác biệt lớn giữa hai ô. Mức sử dụng cung chung là 172/460 ≈ 37,4%, nhưng không thể chuyển ngay các giờ dạy tiếng Anh buổi sáng sang dạy Toán buổi tối.

**Ô A:** có bằng chứng ban đầu về thiếu lựa chọn đúng lịch, nhưng chưa biết là thiếu cung thật, lịch không chính xác hay điều kiện giá và chuyên môn không khớp. Nên kiểm tra lại các trường hợp thất bại và lịch khả dụng trước khi chọn tuyển thêm hay sửa lịch. Tỷ lệ hoàn tất sau xác nhận cũng cho thấy cần tìm hiểu việc gia sư hủy.

**Ô B:** ghép tương đối tốt nhưng năng lực mở bán được sử dụng thấp. Chưa có cơ sở để tiếp tục tuyển cung đại trà. Có thể thử tiếp cận nhóm khách có nhu cầu buổi sáng hoặc giúp bên cung điều chỉnh lịch, sau khi kiểm chứng nhu cầu có thể dịch chuyển. Đồng thời cần hiểu nguyên nhân khách hủy sau xác nhận.

Một can thiệp hợp lý cho ô A là thí điểm xác nhận lại lịch tối với nhóm gia sư hiện có. Theo dõi ghép đúng hạn, số yêu cầu hoàn tất, lượng giờ cung hiển thị và gia sư ngừng mở lịch. Nếu lịch đã chính xác nhưng vẫn thiếu khung giờ phù hợp, bằng chứng sẽ hỗ trợ tuyển thêm đúng khung thay vì tuyển tràn lan.

Giá trị hoàn tất của ô A là 25.000.000 đồng, ô B là 18.000.000 đồng. Chưa thể kết luận bên nào có lợi nhuận tốt hơn vì thiếu doanh thu thực nhận, ưu đãi, chi phí thanh toán, hỗ trợ, thu hút và giữ chân. Tỷ lệ chuyển đổi cao hơn không tự động đồng nghĩa lợi nhuận cao hơn.

Các tỷ lệ trên là mô tả của nhóm đã cho. Chưa có thiết kế đối chứng hoặc thông tin về độ ổn định qua thời gian để quy nguyên nhân hay dự báo chắc chắn hiệu quả của can thiệp.

</details>

### Đầu ra hoàn chỉnh: đặc tả thí điểm xác nhận lại lịch

Từ dữ kiện ô A, PM chọn **kiểm chứng độ chính xác lịch trước khi tuyển cung đại trà**. Đây là quyết định thí điểm, chưa phải kết luận lịch cũ là nguyên nhân của cả 50 trường hợp thiếu lựa chọn. Đặc tả dưới đây bổ sung các quy ước giả định để đội sản phẩm, dữ liệu và vận hành cùng thực thi; không thay đổi số liệu đầu vào.

**Phạm vi và lời hứa:** Chỉ áp dụng ô Toán lớp 9, trực tuyến, buổi tối. Phụ huynh thấy lịch đáp ứng điều kiện bắt buộc và được gia sư xác nhận trong 24 giờ gần nhất; việc xuất hiện trong tìm kiếm chưa bảo đảm đặt thành công. Mốc làm mới 24 giờ và thời hạn ghép 24 giờ là hai đồng hồ khác nhau: một tính từ lần cập nhật lịch, một tính từ lúc gửi yêu cầu.

| Điều kiện tại thời điểm thao tác | Quyết định sản phẩm | Kết quả hiển thị và dữ liệu |
|---|---|---|
| Gia sư đủ điều kiện, lịch còn trống, xác nhận cách đây không quá 24 giờ | Cho lịch xuất hiện nếu khớp môn, giờ và khoảng giá | Hiển thị thời điểm cập nhật cùng tổng giá trước khi gửi yêu cầu |
| Lịch chưa xác nhận hoặc lần xác nhận đã quá 24 giờ | Tạm ẩn đúng lịch đó khỏi kết quả đặt mới; nhắc gia sư cập nhật | Ghi lý do ẩn; không tự khóa tài khoản và không hủy đơn đã xác nhận |
| Gia sư xác nhận lại lịch vẫn trống và còn đủ điều kiện | Đưa lịch trở lại kết quả | Lưu thời điểm mới để đo độ mới lịch; không tạo thêm một giờ cung trùng |
| Hai yêu cầu cùng được gia sư chấp nhận cho một lịch một giờ | Chỉ một yêu cầu được xác nhận thành công; yêu cầu còn lại nhận thông báo hết chỗ | Kiểm tra khả dụng và chiếm lịch trong cùng một thao tác nhất quán; không thu tiền như thể đã đặt thành công cho yêu cầu thất bại |
| Gia sư cập nhật lịch không còn trống sau khi đã có đơn xác nhận | Giữ dấu vết đơn, mở luồng thay đổi hoặc hủy theo chính sách đã công bố | Thông báo cho hai bên; ghi bên hủy và lý do; không xóa lịch sử để làm đẹp số liệu |
| Không còn lựa chọn sau bộ lọc | Nói rõ chưa có lịch phù hợp; cho phụ huynh tự chọn giờ khác hoặc nhận hỗ trợ | Không tự đổi môn, giờ hay giá; vẫn giữ yêu cầu hợp lệ trong nhóm đo theo quy tắc ban đầu |

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Given** lịch trống được xác nhận cách đây đúng 24 giờ và gia sư đủ điều kiện, **When** phụ huynh tìm đúng ô, **Then** lịch còn đủ điều kiện hiển thị; khi vượt 24 giờ thì bị ẩn khỏi đặt mới. Kiểm tra cả hai phía của ngưỡng để tránh cách hiểu mơ hồ về chữ “quá hạn”.
2. **Given** lịch đã xuất hiện trong kết quả nhưng vừa được người khác đặt, **When** gia sư chấp nhận yêu cầu tiếp theo, **Then** hệ thống không xác nhận trùng và báo trạng thái thật cho phụ huynh thứ hai. Tính mới lúc tìm không thay được kiểm tra lúc cam kết.
3. **Given** một đơn đã được xác nhận, **When** bộ đếm làm mới lịch vượt ngưỡng, **Then** đơn không bị hủy tự động và hai bên vẫn thấy cùng trạng thái. Quy tắc khám phá nguồn cung không được thay đổi cam kết đã có.
4. **Given** phụ huynh báo gia sư vắng mặt, **When** hỗ trợ tiếp nhận, **Then** hồ sơ có mã đơn, hai bên liên quan, người xử lý và bước phản hồi tiếp theo; chỉ người có nhiệm vụ xử lý được xem bằng chứng cần thiết. Không mặc định kết luận bên nào sai trước khi xác minh.

**Kế hoạch đo và ra quyết định:** Dữ liệu phải nối được mã yêu cầu, ô thị trường tại lúc gửi, thời điểm gửi, thời điểm xác nhận, mã lịch và trạng thái kết quả. Chỉ số ghép dùng yêu cầu hợp lệ đã đủ 24 giờ; hoàn tất dùng cùng nhóm nhưng đợi buổi học có kết quả. Tách giờ cung đủ điều kiện hiển thị khỏi tổng giờ đang mở bán để không báo mức sử dụng tăng chỉ vì ẩn lịch. Phân tích riêng lý do từ chối vì lịch cũ, lượng giờ còn hiển thị, tỷ lệ hủy và số gia sư ngừng mở lịch.

PM chịu trách nhiệm quyết định; phân tích dữ liệu kiểm tra mẫu số và sự kiện; vận hành rà mẫu lý do thất bại, thông báo và xử lý sự cố. Thí điểm vận hành hai tuần trong ô A để học cơ chế, sau đó chờ nhóm buổi học của thí điểm có kết quả trước khi đánh giá hoàn tất. Không suy diễn hiệu quả nhân quả từ so sánh trước–sau đơn giản. Tạm dừng ngay nếu có xác nhận trùng do luồng mới hoặc trạng thái hai phía không nhất quán; sửa lỗi rồi mới mở lại. Chưa mở rộng nếu dữ liệu chưa nối được hoặc chỉ số ghép tăng trong khi số buổi hoàn tất giảm mà chưa giải thích được. Khi lịch đã đáng tin nhưng vẫn thiếu năng lực đúng giờ, bước tiếp theo là tuyển thêm đúng khung thiếu.

**Vì sao chọn thiết kế này?**

- **Đúng nút thắt và có thể bác bỏ:** 50/80 yêu cầu thất bại ở ô A thiếu lựa chọn đúng lịch là tín hiệu để kiểm tra, không phải bằng chứng đủ cho tuyển thêm hay làm thuật toán phức tạp. Làm mới lịch giúp phân biệt cung không chính xác với thiếu cung thật.
- **Bảo vệ cả hai phía:** Ẩn một lịch cũ không tương đương phạt cả gia sư; đơn đã xác nhận được giữ nguyên. Điều này hạn chế việc cải thiện tìm kiếm bằng cách phá cam kết hiện có.
- **Ngăn tối ưu số đẹp:** Giữ nhóm yêu cầu và tách hai loại giờ cung khiến đội ngũ thấy cả nhu cầu chưa đáp ứng lẫn lượng cung bị ẩn. Không được bỏ yêu cầu khó chỉ để nâng tỷ lệ ghép.
- **Có lối thoát cho ngoại lệ:** Kiểm tra lúc xác nhận xử lý tranh chấp một lịch; nhánh không còn lựa chọn cho người dùng quyền đổi yêu cầu; quy trình hỗ trợ giữ bằng chứng và quyền giải trình khi có sự cố.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo “có 500 gia sư nên không thiếu cung” | Đếm hồ sơ thay cho năng lực còn khả dụng; tuyển dụng và quảng cáo có thể đi sai ô | Đổi thành số giờ đủ điều kiện, còn trống theo môn và khung giờ; khử trùng một lịch xuất hiện ở nhiều ô |
| Đặt mục tiêu số người mua bằng số người bán | Tần suất mua và năng lực mỗi người khác nhau; tỷ lệ đầu người không cho biết ghép được bao nhiêu buổi | Quy đổi về buổi cần đặt và buổi có thể bán trong cùng tuần, rồi xem phân bố thời gian |
| Mua thêm quảng cáo dù nhiều yêu cầu không có giờ phù hợp | Cầu tăng vào nút thắt cung khiến nhiều người thất bại và tăng hỗ trợ | Rà mẫu nhu cầu bị bỏ lỡ; sửa lịch hoặc bổ sung đúng khung giờ trước khi tăng cầu |
| Tuyên bố thành công vì xác nhận tăng | Bỏ qua hủy và vắng mặt; người dùng chưa nhận kết quả cuối | Theo dõi hoàn tất trên yêu cầu cùng nhóm và tách bên hủy; chỉ nghiệm thu sau cửa sổ kết quả |
| Dùng tỷ lệ ghép toàn nền tảng để quyết định mọi danh mục | Ô khỏe che ô yếu; cung ở ô này có thể không thay thế được ô khác | Báo cả số tuyệt đối, mẫu số và tỷ lệ từng ô; chỉ gộp khi có lý do về khả năng thay thế |
| Ghi mọi lượt liên hệ thành đơn hoàn tất | Không quan sát được trao đổi sau liên hệ; GMV và thanh khoản bị thổi phồng | Đặt tên chỉ số là đầu mối/liên hệ; chỉ ghi hoàn tất khi có bằng chứng phù hợp, công bố phần chưa quan sát |
| Thưởng đăng ký mãi vì lượng tài khoản tăng | Trợ giá mua được tín hiệu đầu phễu nhưng chưa tạo giá trị bền vững | Gắn ưu đãi với giao dịch có ích, giới hạn ngân sách và kiểm tra quay lại sau khi dừng ưu đãi |
| Tăng hoa hồng rồi chỉ báo doanh thu tăng | Phần giá trị của bên cung giảm; giao dịch có thể rời đi hoặc chi phí hỗ trợ tăng | Đọc cùng thu nhập sau phí, giữ chân, giao dịch lặp lại và lãi đóng góp; thử trong phạm vi có thể quay lui |
| Dùng nhãn “đã xác minh” và điểm sao như bảo đảm mọi chất lượng | Danh tính, chuyên môn và thực hiện cam kết là các bằng chứng khác nhau; người dùng tin quá mức | Ghi rõ đã xác minh điều gì, ngày cập nhật và giới hạn; bổ sung tổng giá, lịch đúng, xử lý sự cố và kháng nghị |
| Tuyên bố A/B thắng khi nhóm mới giành hết lịch tốt | Hai nhóm chia sẻ cung; chênh lệch có thể chỉ là chuyển cơ hội khỏi đối chứng | Kiểm tra tác động chéo; thiết kế theo cụm hoặc luân phiên phù hợp và xem kết quả toàn thị trường |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, không cộng dồn số liệu với nhau hoặc với sản phẩm mẫu.

### Bài 1. Đọc sức khỏe một ô thị trường

**Đầu vào:** Ô Văn lớp 8 trực tuyến cuối tuần có 80 yêu cầu hợp lệ đã đủ thời gian quan sát; 60 yêu cầu xác nhận trong 24 giờ, không có xác nhận muộn. Trong 60 buổi đó, 54 buổi hoàn tất và 6 buổi hủy. Có 120 giờ thực sự mở bán được khử trùng; mỗi buổi dài một giờ và mọi buổi hoàn tất thuộc nhóm yêu cầu trên.

**Đầu ra:** Tính bốn tỷ lệ: ghép đúng hạn, hoàn tất trên yêu cầu, hoàn tất trên xác nhận và sử dụng cung. Viết hai câu nêu kết luận có thể rút ra và điều chưa đủ bằng chứng để kết luận.

### Bài 2. Sửa mẫu số khi nhóm quan sát chưa trưởng thành

**Đầu vào:** Báo cáo nhận 50 bản ghi gửi yêu cầu trong ngày. Trong đó có 10 bản ghi thử nghiệm và 5 bản ghi gửi lặp bị loại; hai nhóm loại trừ không giao nhau. Còn 35 yêu cầu hợp lệ duy nhất, nhưng 8 yêu cầu chưa đủ 24 giờ tại thời điểm chốt báo cáo. Trong 27 yêu cầu đã đủ 24 giờ, có 18 yêu cầu được xác nhận trong 24 giờ, 9 yêu cầu không được xác nhận trong thời hạn. Quy tắc báo cáo chỉ tính nhóm đã đủ 24 giờ, kể cả khi một số yêu cầu mới đã có kết quả sớm.

**Đầu ra:** Lập bảng đối soát các nhóm, tính tỷ lệ ghép đúng hạn và viết chú thích cho 8 yêu cầu chưa trưởng thành. Giải thích vì sao không dùng 18/50 và không tùy ý loại 9 yêu cầu khó ghép.

### Bài 3. Nghiệm thu niềm tin và xử lý tranh chấp lịch

**Đầu vào:** Nền tảng chỉ kiểm tra danh tính, chưa kiểm tra bằng cấp gia sư. Một gia sư còn đúng một lịch 19–20 giờ; hai phụ huynh đồng thời gửi yêu cầu. Sau khi một yêu cầu đã xác nhận, gia sư báo không dạy được. Chính sách giả định của bài: bên cung hủy thì phụ huynh được chọn hoàn đủ khoản đã trả hoặc nhận đề nghị lịch thay thế; chỉ đổi lịch khi phụ huynh đồng ý.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then, lần lượt bao phủ nhãn xác minh, xác nhận đồng thời, hủy sau xác nhận và xử lý lựa chọn của phụ huynh. Nêu tối thiểu hai trường dữ liệu cần lưu và ai được xem bằng chứng tranh chấp.

### Bài 4. Ưu tiên một thử nghiệm trong giới hạn nguồn lực

**Đầu vào:** Ô Khoa học lớp 7 buổi tối có 120 yêu cầu hợp lệ đã trưởng thành, 60 xác nhận đúng hạn, 48 buổi một giờ hoàn tất, 12 hủy và 90 giờ mở bán đã khử trùng. Trong 60 yêu cầu chưa ghép, 40 ghi “không còn lịch phù hợp”, 20 chưa rõ lý do. Nhãn lý do chưa được rà mẫu. Đội chỉ được chọn một phương án trong 30 giờ làm sản phẩm: A) xác nhận lại lịch, 18 giờ; B) chiến dịch tuyển gia sư mọi môn mọi giờ, 25 giờ; C) làm rõ tổng giá, 16 giờ. Chưa có dữ liệu đủ về độ mới lịch, giá hoặc chi phí thu hút.

**Đầu ra:** Viết bản ghi quyết định gồm một lựa chọn ưu tiên, bằng chứng cần kiểm tra, giả thuyết có thể bác bỏ, chỉ số chính với mẫu số, ít nhất ba chỉ số bảo vệ, cách thí điểm và một điều kiện dừng. Không tự dự báo phần trăm tăng trưởng khi chưa có bằng chứng.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** Ghép đúng hạn = 60/80 = **75%**; hoàn tất trên yêu cầu = 54/80 = **67,5%**; hoàn tất trên xác nhận = 54/60 = **90%**; sử dụng cung = 54/120 = **45%**. Kết luận: vẫn có 20 yêu cầu chưa ghép và 6 buổi hủy, nên không thể chỉ tối ưu gửi yêu cầu. Chưa thể kết luận cần tuyển thêm hay giảm giá vì thiếu phân bố lịch, lý do thất bại và giá; mức sử dụng 45% không chứng minh mọi khung giờ đều thừa.

**Bài 2:** Bảng đối soát hợp lệ là:

| Nhóm | Số lượng | Xử lý trong báo cáo ghép đúng hạn |
|---|---:|---|
| Bản ghi thử nghiệm | 10 | Loại khỏi nhu cầu hợp lệ |
| Bản ghi trùng | 5 | Loại bản sao, không tạo thêm nhu cầu |
| Hợp lệ nhưng chưa đủ 24 giờ | 8 | Báo đang chờ trưởng thành, chưa vào tử số hoặc mẫu số kỳ này |
| Đã trưởng thành, ghép trong hạn | 18 | Vào tử số và mẫu số |
| Đã trưởng thành, không ghép trong hạn | 9 | Chỉ vào mẫu số |
| Tổng bản ghi đối soát | 50 | 10 + 5 + 8 + 18 + 9 |

Tỷ lệ = 18/27 ≈ **66,7%**. Chú thích: “Còn 8 yêu cầu hợp lệ chưa đủ 24 giờ, sẽ được đưa vào nhóm trưởng thành ở lần cập nhật sau theo cùng quy tắc.” Dùng 18/50 trộn dữ liệu thử nghiệm, bản sao và nhóm chưa đủ cửa sổ. Loại 9 yêu cầu khó sẽ đổi câu hỏi đo thành tỷ lệ trên người đã thành công, làm mất khả năng phản ánh thanh khoản.

**Bài 3:** Một bộ tiêu chí chấp nhận được:

1. **Given** chỉ danh tính được kiểm tra, **When** mở hồ sơ, **Then** nhãn ghi “Đã xác minh danh tính”, không ghi “Đã chứng nhận chuyên môn”, vì bằng chứng không bao phủ năng lực dạy.
2. **Given** hai yêu cầu cạnh tranh một lịch 19–20 giờ, **When** xử lý chấp nhận, **Then** tối đa một đơn được xác nhận và phụ huynh còn lại được báo hết lịch, vì một giờ không thể tạo hai năng lực độc lập.
3. **Given** gia sư hủy đơn đã xác nhận, **When** cập nhật trạng thái, **Then** giữ mã đơn, bên hủy, thời điểm và lý do, đồng thời thông báo hai bên, vì xóa đơn sẽ làm sai số hủy và mất bằng chứng hỗ trợ.
4. **Given** phụ huynh được đề nghị lịch thay thế, **When** họ từ chối hoặc chọn hoàn tiền, **Then** không tự đổi lịch và thực hiện hoàn đủ theo chính sách giả định; nếu họ đồng ý thì xác nhận lịch mới với hai phía. Sự thuận tiện của nền tảng không thay thế quyền lựa chọn đã hứa.

Tối thiểu lưu mã yêu cầu/đơn, mã lịch, trạng thái và thời điểm chuyển trạng thái; khi có sự cố thêm bên khởi tạo, lý do và lựa chọn của phụ huynh. Người dùng chỉ thấy thông tin cần cho giao dịch của mình; bằng chứng tranh chấp chỉ cho nhân sự hỗ trợ được phân quyền xử lý ca đó, không công khai giấy tờ nhận diện.

**Bài 4:** Ưu tiên **A**, sau khi rà mẫu lý do và độ mới lịch; 18 giờ nằm trong giới hạn 30 giờ và kiểm tra trực tiếp một giả thuyết phù hợp tín hiệu 40/60 thất bại. B tuyển quá rộng so với ô đang thiếu; C có thể hữu ích nhưng chưa có bằng chứng nút thắt giá. Giả thuyết: lịch cũ làm người dùng gửi yêu cầu vào khung không còn nhận; xác nhận lại lịch sẽ giảm từ chối vì lịch cũ và tăng ghép trong 24 giờ. Giả thuyết bị suy yếu nếu lịch vốn mới, từ chối vì lịch cũ không giảm hoặc giao dịch chỉ bị chuyển giữa nhóm người dùng.

Chỉ số chính: yêu cầu hợp lệ xác nhận trong 24 giờ / tất cả yêu cầu hợp lệ của ô đã đủ 24 giờ; mốc ban đầu 60/120 = 50%. Đọc thêm hoàn tất trên yêu cầu 48/120 = 40%, không đổi mẫu số khi lịch bị ẩn. Bảo vệ: số buổi hoàn tất tuyệt đối, hủy sau xác nhận, giờ cung còn hiển thị, gia sư ngừng mở lịch và công hỗ trợ. Thí điểm giới hạn ô và thời gian, kiểm tra dữ liệu trước, đợi kết quả buổi học sau, báo là học cơ chế nếu thiếu đối chứng. Dừng nếu luồng mới tạo xác nhận trùng hoặc sai trạng thái; chưa mở rộng khi chỉ ghép đẹp hơn nhưng hoàn tất giảm không giải thích được. Không thể hứa mức tăng vì dữ liệu hiện có chưa chứng minh quan hệ nhân quả.

</details>

## Câu hỏi tự kiểm tra

1. Cân bằng cung cầu khác thanh khoản như thế nào khi tổng số giờ mở bán đã bằng số giờ khách muốn mua?
2. Vì sao đẩy sử dụng cung lên sát 100% không luôn là mục tiêu tốt?
3. Vì sao p90 thời gian ghép của nhóm ghép thành công phải đi cùng tỷ lệ chưa ghép?
4. Nếu ẩn lịch cũ khiến mẫu số giờ cung hiển thị giảm, mức sử dụng tăng có đủ chứng minh tạo thêm giá trị không?
5. Điều gì làm một thử nghiệm ngẫu nhiên theo phụ huynh có thể đánh giá quá cao cải tiến ghép lịch?
6. Nhãn xác minh danh tính và điểm sao cao có đủ để cam kết chất lượng mọi buổi học không? Cần bổ sung cơ chế gì?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Cân bằng nói về mức phù hợp giữa nhu cầu và năng lực trong phạm vi đã chọn; thanh khoản nói về khả năng tìm được đối tác trong thời hạn.** Tổng giờ bằng nhau vẫn có thể lệch môn, giá hoặc giờ, nên không suy ra mọi yêu cầu ghép được.
2. **Nguồn cung cần khoảng linh hoạt cho nhu cầu biến động.** Sát 100% có thể khiến khách mới không có lựa chọn, chờ lâu hoặc phải nhận người kém phù hợp; phải đọc cùng thời gian chờ, chất lượng và giá trị bên cung.
3. **Phân vị đó chỉ mô tả nhóm đã thành công.** Bỏ lại nhiều yêu cầu khó có thể làm p90 của nhóm còn lại đẹp hơn trong khi thanh khoản toàn ô xấu đi; tỷ lệ chưa ghép cho thấy phần bị bỏ ngoài phép tính.
4. **Không.** Tỷ lệ có thể tăng chỉ vì mẫu số bị thu hẹp. Cần giữ rõ định nghĩa giờ mở bán so với giờ đủ điều kiện hiển thị, kiểm tra số hoàn tất, yêu cầu chưa đáp ứng và tác động lên hai phía.
5. **Hai nhóm có thể chia sẻ cùng lịch gia sư.** Nếu nhóm thử nghiệm chiếm các lịch tốt, đối chứng mất cơ hội; chênh lệch giữa nhóm không bằng số giao dịch tăng thêm toàn thị trường. Cần kiểm tra tác động chéo và chọn thiết kế phù hợp cơ chế.
6. **Không.** Danh tính không xác nhận chuyên môn; sao phản ánh một tập giao dịch có thể ít hoặc thiên lệch. Cần thông tin lịch và tổng giá đúng, cam kết rõ, đánh giá có ngữ cảnh, báo sự cố, xử lý tranh chấp và kháng nghị nhất quán.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ ô thị trường bằng những chiều có ảnh hưởng đến khả năng thay thế cung cầu, không chỉ theo tổng tài khoản.
- [ ] Quy đổi nhu cầu và cung về buổi hoặc giờ tương thích; một lịch chung không được tính hai lần cho hai môn.
- [ ] Ghi điều kiện hợp lệ, loại trừ, mã khử trùng, mẫu số và cửa sổ quan sát của từng chỉ số.
- [ ] Tách ghép đúng hạn, hoàn tất trên yêu cầu và hoàn tất trên xác nhận; không gọi lượt liên hệ là giao dịch đã hoàn tất.
- [ ] Có quy tắc cho lịch mới, lịch quá hạn, ngưỡng đúng 24 giờ và trường hợp không còn lựa chọn phù hợp.
- [ ] Kiểm tra lại năng lực lúc xác nhận; kiểm thử hai yêu cầu cùng một lịch và bảo đảm tối đa một đơn xác nhận.
- [ ] Không tự hủy đơn đã xác nhận do quy tắc làm mới lịch; thay đổi và hủy có thông báo cùng lịch sử đối soát.
- [ ] Nhãn xác minh nói đúng phạm vi bằng chứng; tổng giá, hủy, hỗ trợ và quyền lựa chọn được nêu trước cam kết.
- [ ] Thí điểm có giả thuyết, người chịu trách nhiệm, thời hạn, chỉ số bảo vệ hai phía và điều kiện dừng/khôi phục.
- [ ] Báo số tuyệt đối cùng tỷ lệ từng ô, giới hạn tác động chéo và giới hạn dữ liệu; không suy lợi nhuận chỉ từ GMV hoặc chuyển đổi.
- [ ] Quyền xem bằng chứng tranh chấp được giới hạn theo nhiệm vụ, có người xử lý và đường xem xét lại quyết định.

## Ghi nhớ

Trước mỗi đề xuất, hãy khoanh vùng nút thắt theo ô và bước giao dịch; chỉ rõ chi phí mà vấn đề của một phía tạo cho phía còn lại. Sau đó ghi giả thuyết cùng bằng chứng còn thiếu, xác định kết quả với mẫu số và thời hạn, rồi nêu dấu hiệu khiến đội ngũ phải dừng dù chỉ số chính tăng. Quản trị marketplace tốt là làm cho nhu cầu đúng gặp năng lực đúng, giao dịch hoàn tất đáng tin và giá trị còn đủ để cả hai phía lẫn nền tảng tiếp tục tham gia.

## Tài liệu tham khảo

- [OECD — An Introduction to Online Platforms and Their Role in the Digital Transformation (2019)](https://www.oecd.org/en/publications/an-introduction-to-online-platforms-and-their-role-in-the-digital-transformation_53e5f593-en.html). Báo cáo nền tảng để tra cứu mô hình kinh doanh nền tảng trực tuyến và sự khác nhau giữa các loại nền tảng; không dùng như bảng định mức thanh khoản chung.
- [Stripe Docs — Connect](https://docs.stripe.com/connect). Tài liệu chính thức để tra cứu tài khoản nhiều bên, tiếp nhận bên cung, thông tin xác minh và luồng thu/chi tiền trong marketplace; khả năng áp dụng phụ thuộc thiết kế và thị trường hỗ trợ.
- [eBay — Seller standards policy](https://www.ebay.com/help/policies/selling-policies/seller-standards-policy?id=4347). Ví dụ chính sách vận hành thực tế về kỳ đánh giá, lỗi giao dịch và xử lý vấn đề ảnh hưởng trải nghiệm; dùng để học cách định nghĩa quy tắc, không sao chép ngưỡng của eBay thành chuẩn cho marketplace gia sư.
