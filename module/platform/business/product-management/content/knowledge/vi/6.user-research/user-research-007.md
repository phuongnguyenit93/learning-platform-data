# Thiết kế khảo sát, lựa chọn mẫu và nhận diện sai lệch phản hồi

> **Trọng tâm bài học:** Thiết kế khảo sát nối được quyết định sản phẩm với câu hỏi trung tính, đối tượng phù hợp và mẫu số rõ ràng. **Nguyên tắc cốt lõi:** Nhiều phản hồi không tự tạo ra tính đại diện; luôn kiểm tra ai bị bỏ sót, ai không phản hồi và bằng chứng thực sự cho phép kết luận đến đâu.

## Mục tiêu học tập

- Chuyển một quyết định sản phẩm thành câu hỏi nghiên cứu, biến cần đo và bảng hỏi có rẽ nhánh.
- Phân biệt tổng thể mục tiêu, khung chọn mẫu, mẫu được mời và mẫu phân tích trong một kế hoạch khảo sát.
- Lựa chọn giữa lấy mẫu xác suất và phi xác suất, đồng thời ghi đúng giới hạn suy rộng.
- Tính tỷ lệ theo đúng tử số, mẫu số và phân biệt dữ liệu thiếu với câu không được hỏi.
- Nhận diện sai lệch bao phủ, tự lựa chọn, không phản hồi và lỗi đo lường để đề xuất cách giảm rủi ro.
- Viết bản kết luận kèm giới hạn, ngoại lệ và hành động khám phá tiếp theo thay vì cam kết tính năng quá sớm.

Khảo sát giúp người làm quản lý sản phẩm thu thập câu trả lời có cấu trúc từ nhiều người để mô tả nhu cầu, hành vi tự khai báo hoặc mức độ gặp một vấn đề. Giá trị của khảo sát nằm ở việc hỗ trợ một quyết định cụ thể: kiểm chứng giả thuyết nào, cần nghiên cứu sâu nhóm nào, hay có đủ căn cứ để thử một hướng cải tiến hay chưa.

Một biểu đồ đẹp không làm cho dữ liệu trở nên đáng tin. Nếu chỉ hỏi người đang hài lòng, đặt câu hỏi dẫn dắt hoặc bỏ qua người không phản hồi, nhóm sản phẩm có thể ưu tiên sai tính năng dù đã thu được hàng nghìn câu trả lời.

Bài học này hướng dẫn cách đi từ quyết định sản phẩm đến bảng hỏi, kế hoạch lấy mẫu, kiểm tra sai lệch và cách diễn giải kết quả. Các tình huống và số liệu dưới đây đều là ví dụ học tập giả định, không phải kết quả nghiên cứu thị trường thực tế.

## 1. Bắt đầu từ quyết định, không bắt đầu từ danh sách câu hỏi

Trước khi mở công cụ tạo biểu mẫu, hãy viết rõ chuỗi liên kết:

```mermaid
flowchart TD
    A["Quyết định sản phẩm"] --> B["Điều chưa biết và giả thuyết"]
    B --> C["Biến cần đo và đối tượng có trải nghiệm"]
    C --> D["Khung mẫu và quyền liên hệ"]
    D --> E["Bảng hỏi và kế hoạch phân tích"]
    E --> F["Thử cách hiểu và chạy thử luồng"]
    F --> G{"Câu hỏi và rẽ nhánh đạt yêu cầu?"}
    G -->|Chưa| E
    G -->|Đạt| H["Thu thập và theo dõi từng nhóm"]
    H --> I["Kiểm tra sai lệch và mẫu số"]
    I --> J["Kết luận có giới hạn và hành động tiếp"]
```

Vòng quay lại từ chạy thử về bảng hỏi giúp sửa lỗi trước khi phát rộng. Nếu khung mẫu thiếu một nhóm liên quan, phải xử lý hoặc ghi rõ giới hạn ngay từ bước thiết kế, không chờ tăng số câu trả lời để bù.

Ví dụ, nhóm phát triển ứng dụng lập kế hoạch cá nhân đang cân nhắc cải thiện khả năng sử dụng lại kế hoạch cũ.

| Thành phần | Cách xác định |
|---|---|
| Quyết định | Có nên đưa việc thử nghiệm một cách tái sử dụng kế hoạch vào vòng khám phá tiếp theo? |
| Điều chưa biết | Người dùng có thường phải nhập lại công việc đã có không, và việc đó gây trở ngại đến mức nào? |
| Giả thuyết | Việc nhập lại công việc là một trở ngại đáng tìm hiểu, đặc biệt ở nhóm ít hoạt động gần đây. |
| Bằng chứng khảo sát | Tỷ lệ tự khai báo đã gặp tình huống, mức ảnh hưởng, cách xử lý hiện tại, khác biệt giữa các nhóm. |
| Bằng chứng bổ sung | Phỏng vấn về lần gặp vấn đề gần nhất, dữ liệu sử dụng và thử nghiệm nguyên mẫu. |
| Điều chưa thể kết luận | Thêm một nút sao chép kế hoạch sẽ làm tăng giữ chân hoặc người dùng sẽ trả tiền cho nó. |

Một bản mô tả nghiên cứu ngắn nên nêu được:

- Người sẽ dùng kết quả và thời điểm cần ra quyết định.
- Phạm vi người dùng, hành vi và khoảng thời gian cần tìm hiểu.
- Những giả thuyết có thể được dữ liệu ủng hộ hoặc làm suy yếu.
- Các nhóm cần so sánh và độ chính xác thực sự cần thiết.
- Hành động tương ứng với từng kiểu kết quả, kể cả trường hợp chưa đủ bằng chứng.

Không nên đặt ngưỡng sau khi đã xem kết quả để làm một phương án trông thuyết phục hơn. Nếu dùng ngưỡng để chọn hướng nghiên cứu, hãy ghi trước đó là ngưỡng vận hành do nhóm lựa chọn, không phải quy luật phổ quát của sản phẩm.

### Khi nào nên dùng khảo sát?

Khảo sát phù hợp khi nhóm đã hiểu đủ về vấn đề để tạo những lựa chọn có nghĩa và muốn mô tả sự phân bố của câu trả lời. Nếu chưa biết người dùng gọi vấn đề là gì hoặc chưa biết các cách xử lý hiện tại, một số cuộc phỏng vấn khám phá có thể hữu ích trước khi thiết kế bảng hỏi.

| Cần biết | Phương pháp thường phù hợp hơn |
|---|---|
| Có bao nhiêu người trong mẫu nói rằng họ gặp một trở ngại? | Khảo sát có câu hỏi và mẫu được xác định rõ. |
| Trở ngại diễn ra như thế nào trong một tình huống thực? | Phỏng vấn, quan sát hoặc nghiên cứu nhật ký. |
| Người dùng có tìm thấy và hoàn thành một thao tác không? | Kiểm thử khả dụng. |
| Thao tác đã thực sự xảy ra bao nhiêu lần trên sản phẩm? | Dữ liệu sự kiện, sau khi kiểm tra chất lượng đo lường. |
| Thay đổi sản phẩm có gây ra cải thiện không? | Thiết kế thử nghiệm hoặc phương pháp đánh giá nhân quả phù hợp. |

Khảo sát về ý định không thay thế bằng chứng hành vi. Câu trả lời “sẽ dùng” có thể chỉ phản ánh thiện cảm trong lúc trả lời, chưa bao gồm công sức chuyển đổi, thời điểm sử dụng hay đánh đổi với lựa chọn khác.

## 2. Xác định đúng tổng thể, khung chọn mẫu và đơn vị phân tích

Bốn khái niệm cần tách biệt:

- **Tổng thể mục tiêu:** tập người hoặc tổ chức mà nhóm muốn đưa ra kết luận.
- **Khung chọn mẫu:** danh sách hoặc cơ chế thực tế dùng để tiếp cận thành viên của tổng thể.
- **Mẫu được mời:** những đơn vị được chọn và nhận lời mời khảo sát.
- **Mẫu phân tích:** những phản hồi đáp ứng tiêu chí chất lượng và được dùng để tính kết quả.

Ví dụ: tổng thể mục tiêu là tất cả người dùng đã lập kế hoạch ít nhất một lần trong 30 ngày qua. Danh sách email được phép liên hệ chỉ bao phủ một phần tổng thể này. Người thấy một biểu mẫu trong ứng dụng lại là một tập khác, vì người không mở ứng dụng sẽ không thấy lời mời.

### Viết tiêu chí có thể kiểm tra

Không nên chỉ ghi “người dùng ứng dụng”. Hãy mô tả cụ thể:

```text
Tổng thể mục tiêu:
Người dùng đã có ít nhất một lần lập kế hoạch trong ứng dụng
trong 30 ngày tính đến ngày chốt danh sách nghiên cứu.

Đơn vị phân tích:
Một người dùng, không phải một phiên sử dụng hay một tài khoản phụ.

Phạm vi kết luận:
Trải nghiệm tự khai báo khi lập kế hoạch trong khoảng thời gian này.

Ngoài phạm vi:
Người chưa từng lập kế hoạch, khách hàng tiềm năng chưa dùng sản phẩm,
và hành vi không nằm trong khoảng thời gian nghiên cứu.
```

Nếu nghiên cứu sản phẩm cho doanh nghiệp, cần xác định đang khảo sát người sử dụng, người mua, quản trị viên hay tổ chức. Mười nhân viên từ cùng một doanh nghiệp không nhất thiết tương đương mười khách hàng doanh nghiệp độc lập. Các câu trả lời có thể giống nhau vì cùng quy trình, chính sách và cách triển khai.

### Kiểm tra khoảng trống bao phủ

Hãy hỏi trước khi tuyển mẫu:

- Có bỏ sót người đã ngừng sử dụng, người dùng miễn phí hoặc người dùng thiết bị cũ không?
- Ngôn ngữ, kênh liên hệ và khả năng tiếp cận có loại một nhóm nào ra ngoài không?
- Một người có thể xuất hiện nhiều lần do nhiều tài khoản không?
- Danh sách có chứa tài khoản nội bộ, tài khoản thử nghiệm hay địa chỉ không còn hoạt động không?
- Ai được phép nhận lời mời theo lựa chọn riêng tư và mục đích sử dụng dữ liệu đã thông báo?

Đây là các câu hỏi về chất lượng khung mẫu và quyền riêng tư, không phải lý do để tự ý tìm thêm thông tin liên hệ ở nguồn khác.

## 3. Chọn phương pháp lấy mẫu theo mục đích

### Lấy mẫu xác suất

Với lấy mẫu xác suất, mỗi đơn vị trong khung mẫu có xác suất được chọn đã biết và khác không. Cách này tạo cơ sở để ước lượng sai số lấy mẫu khi phân tích đúng thiết kế.

| Phương pháp | Cách thực hiện | Điều cần lưu ý |
|---|---|---|
| Ngẫu nhiên đơn | Chọn ngẫu nhiên từ danh sách đủ điều kiện. | Chất lượng danh sách và tình trạng không phản hồi vẫn ảnh hưởng kết quả. |
| Phân tầng | Chia thành nhóm như gói dịch vụ hoặc mức hoạt động, rồi chọn ngẫu nhiên trong từng nhóm. | Nếu lấy không theo tỷ trọng tổng thể, cần dùng trọng số phù hợp khi ước lượng chung. |
| Theo cụm | Chọn một số cụm như doanh nghiệp hoặc địa bàn, rồi khảo sát trong cụm. | Các phản hồi trong cùng cụm có thể tương quan; không phân tích như mẫu ngẫu nhiên đơn. |

Chọn ngẫu nhiên từ một danh sách chỉ có người dùng trả phí không làm mẫu trở thành đại diện cho toàn bộ người dùng. Tính ngẫu nhiên của bước chọn không sửa được khoảng trống của khung mẫu.

### Lấy mẫu phi xác suất

Với lấy mẫu phi xác suất, xác suất tham gia của từng đơn vị không được biết đầy đủ. Cách này thường dễ triển khai hơn nhưng cần giới hạn phạm vi suy luận.

| Phương pháp | Ví dụ | Rủi ro chính |
|---|---|---|
| Thuận tiện | Hỏi những người dễ liên hệ trong cộng đồng sản phẩm. | Có thể tập trung vào nhóm nhiệt tình và nhiều kinh nghiệm. |
| Tự nguyện | Đăng đường dẫn khảo sát công khai. | Người có động lực trả lời khác người không tham gia. |
| Có chủ đích | Tuyển người từng gặp một tình huống cụ thể. | Tốt cho tìm hiểu tình huống, không tự cho biết mức phổ biến trong tổng thể. |
| Hạn ngạch | Tuyển đủ số người cho từng nhóm đã định. | Đủ tỷ lệ nhóm không có nghĩa các thành viên trong nhóm được chọn ngẫu nhiên. |

**Phân tầng và hạn ngạch không phải hai tên gọi của cùng một cách lấy mẫu.** Phân tầng xác suất có bước chọn ngẫu nhiên trong từng tầng; tuyển theo hạn ngạch có thể vẫn dựa vào sự thuận tiện hoặc tự nguyện.

Một mẫu phi xác suất vẫn có giá trị để phát hiện tín hiệu, chuẩn bị phỏng vấn hoặc kiểm tra cách diễn đạt câu hỏi. Cần báo cáo đúng rằng kết quả mô tả những người đã tham gia, thay vì chuyển thành kết luận chắc chắn về toàn bộ thị trường.

### Tỷ trọng mẫu tùy vào mục tiêu phân tích

Nếu chỉ muốn ước lượng một tỷ lệ chung, lấy mẫu gần với cơ cấu tổng thể có thể thuận tiện. Nếu cần so sánh một nhóm nhỏ, có thể chủ động lấy nhiều người từ nhóm đó để đủ dữ liệu phân tích riêng.

Ví dụ: người dùng một gói dịch vụ chỉ chiếm 10% tổng thể. Lấy đúng tỷ lệ trong 100 phản hồi chỉ tạo ra khoảng 10 người thuộc nhóm này, thường quá ít cho so sánh chi tiết. Lấy vượt tỷ trọng là một lựa chọn thiết kế, nhưng phải phân biệt kết quả từng nhóm với kết quả chung đã điều chỉnh theo thiết kế.

Không áp dụng máy móc quy tắc “mỗi nhóm cần 30 người”. Cỡ mẫu phụ thuộc câu hỏi, độ biến thiên, mức chênh lệch cần nhận ra, thiết kế lấy mẫu và độ chính xác chấp nhận được.

## 4. Lập cỡ mẫu và hiểu đúng sai số

Nhiều câu trả lời làm giảm bất định ngẫu nhiên trong những điều kiện phù hợp. Chúng không tự loại bỏ câu hỏi sai, khung mẫu thiếu hay tự lựa chọn tham gia.

Với một tỷ lệ và giả định mẫu ngẫu nhiên đơn, công thức lập kế hoạch gần đúng cho tổng thể lớn là:

```text
n₀ = z² × p × (1 − p) / e²

n₀: số phản hồi hữu dụng cần đạt
z: hệ số của mức tin cậy lựa chọn, ví dụ 1,96 cho mức 95%
p: tỷ lệ dự kiến; dùng 0,5 khi chưa biết để lập kế hoạch bảo thủ
e: độ lệch cho phép theo tỷ lệ, ví dụ 0,05 = 5 điểm phần trăm
```

Với `z = 1,96`, `p = 0,5` và `e = 0,05`, kết quả xấp xỉ `384,16`, làm tròn lên thành **385 phản hồi hữu dụng**. Đây là minh họa dưới các giả định đã nêu, không phải số lượng tối thiểu bắt buộc cho mọi khảo sát.

Cần hiểu các giới hạn sau:

- “5 điểm phần trăm” khác với “5% của tỷ lệ”. Tỷ lệ 40% cộng trừ 5 điểm phần trăm tương ứng khoảng 35% đến 45%.
- Một khoảng tin cậy 95% nói về độ bao phủ của quy trình ước lượng qua những lần lấy mẫu lặp lại theo giả định, không có nghĩa 95% cá nhân đồng ý hoặc 95% kết quả không bị sai lệch.
- Công thức trên không tính sẵn hiệu chỉnh tổng thể hữu hạn, cấu trúc cụm, trọng số hay sai lệch không phản hồi.
- Không gắn nhãn “sai số ±5%” cho một biểu mẫu tự nguyện chỉ vì thu được 385 câu trả lời.
- Một tỷ lệ hiếm, một nhóm con nhỏ hoặc phép so sánh hai nhóm có yêu cầu cỡ mẫu khác với ước lượng tỷ lệ chung.
- Tăng cỡ mẫu không biến một tương quan thành bằng chứng nhân quả.

Nếu dự kiến chỉ 30% người được mời tạo ra phản hồi hữu dụng, để đạt 385 phản hồi cần lập kế hoạch mời khoảng `385 / 0,30`, làm tròn lên là **1.284 người**. Đây là dự báo vận hành. Hãy cập nhật bằng kết quả thử nghiệm nhỏ, không bảo đảm rằng tỷ lệ phản hồi thực tế sẽ đúng dự kiến.

Khi việc báo cáo thống kê có ảnh hưởng lớn đến quyết định, nên có người phù hợp rà soát thiết kế và phương pháp ước lượng trước khi thu thập. Không chờ tới lúc đã có dữ liệu mới tìm cách tạo ra độ chính xác mong muốn.

## 5. Biến khái niệm cần đo thành câu hỏi rõ ràng

Các khái niệm như “hài lòng”, “tiện lợi” hay “giá trị” quá rộng nếu không xác định ngữ cảnh. Hãy chỉ rõ đang hỏi về trải nghiệm nào, trong thời gian nào và dùng thước đo nào.

### Tách hành vi, cảm nhận và ý định

| Loại dữ liệu | Ví dụ câu hỏi | Giới hạn |
|---|---|---|
| Hành vi tự khai báo | Trong 30 ngày qua, bạn có lần nào phải nhập lại công việc đã có trong kế hoạch trước không? | Có thể nhớ thiếu hoặc hiểu khác nhau. |
| Cảm nhận về trải nghiệm | Trong lần gần nhất đó, việc nhập lại ảnh hưởng đến việc lập kế hoạch của bạn đến mức nào? | Phụ thuộc tình huống và cách đặt thang đo. |
| Ý định | Nếu có một cách dùng lại kế hoạch, bạn nghĩ mình có thử không? | Chưa chứng minh sẽ dùng khi có lựa chọn thật. |
| Hành vi quan sát được | Sự kiện tạo kế hoạch và thao tác sao chép đã được ghi nhận. | Chỉ phản ánh những gì hệ thống đo được, chưa giải thích đầy đủ động cơ. |

Không gộp các loại dữ liệu này thành một chỉ số “nhu cầu” nếu chưa có cơ sở. Tỷ lệ muốn thử và tỷ lệ đã thực sự gặp vấn đề trả lời những câu hỏi khác nhau.

### Những lỗi câu hỏi thường gặp

| Câu hỏi có vấn đề | Vì sao khó tin cậy? | Cách sửa |
|---|---|---|
| Bạn có thích tính năng thông minh giúp tiết kiệm rất nhiều thời gian không? | Gợi ý lợi ích và mong muốn đồng ý. | Hỏi về lần làm công việc gần nhất trước khi giới thiệu giải pháp. |
| Ứng dụng có nhanh và dễ dùng không? | Hai thuộc tính trong một câu. | Tách tốc độ cảm nhận và mức dễ thực hiện thao tác. |
| Bạn có thường xuyên dùng ứng dụng không? | “Thường xuyên” không có nghĩa cố định. | Nêu khoảng thời gian và các nhóm số ngày không chồng lấn. |
| Bạn khó chịu thế nào khi ứng dụng không cho sao chép? | Mặc định người trả lời đã khó chịu. | Hỏi có gặp tình huống hay không, rồi mới hỏi ảnh hưởng với thang có mức không ảnh hưởng. |
| Bạn sẽ trả bao nhiêu cho tính năng này? | Có thể tạo con số giả định thiếu ràng buộc mua thật. | Xác định ngữ cảnh, người quyết định chi trả và kiểm tra thêm bằng phương pháp phù hợp. |
| Vì sao bạn không dùng ứng dụng nữa? | Giả định người dùng đã bỏ hẳn. | Xác nhận tình trạng sử dụng và hỏi về lần gần nhất trước. |

### Nguyên tắc diễn đạt

1. Mỗi câu chỉ đo một nội dung chính.
2. Dùng từ người dùng hiểu, tránh thuật ngữ nội bộ như “activation” nếu chưa giải thích bằng hành vi cụ thể.
3. Đặt khoảng thời gian đủ ngắn để nhớ và đủ dài để có cơ hội xảy ra hành vi. Không có một cửa sổ chung phù hợp mọi sản phẩm.
4. Không yêu cầu nhớ con số chính xác khi người trả lời khó biết. Có thể dùng khoảng số lượng rõ ràng.
5. Không đặt câu hỏi dựa trên một giả định chưa được xác nhận.
6. Giữ lựa chọn “không nhớ”, “không áp dụng” hoặc “không muốn trả lời” khi chúng có ý nghĩa khác với câu trả lời tiêu cực.
7. Hạn chế câu bắt buộc, đặc biệt với nội dung riêng tư hoặc câu mở cần nhiều công sức.

## 6. Thiết kế lựa chọn trả lời và luồng bảng hỏi

### Lựa chọn phải phù hợp với câu hỏi

Với câu chọn một, các khoảng cần không chồng lấn và đủ bao phủ. Ví dụ, số ngày sử dụng trong 7 ngày qua có thể là `0`, `1–2`, `3–4`, `5–7`, `không nhớ`. Không dùng `1–3` và `3–5` vì người sử dụng đúng 3 ngày không biết nên chọn đâu.

Với câu chọn nhiều, phải nói rõ được chọn nhiều đáp án và báo cáo theo số người trả lời hợp lệ. Tổng phần trăm có thể lớn hơn 100%. Nếu thêm “không có mục nào”, không để người dùng chọn đồng thời với các mục nội dung.

Với thang mức độ, nên giữ trật tự nhất quán và nhãn đủ rõ. Ví dụ:

```text
Trong lần gần nhất, việc nhập lại công việc ảnh hưởng đến
khả năng hoàn tất kế hoạch của bạn ở mức nào?

1. Không ảnh hưởng
2. Ảnh hưởng ít
3. Ảnh hưởng vừa
4. Ảnh hưởng nhiều
5. Ảnh hưởng rất nhiều
Không nhớ / Không thể đánh giá
```

“Không nhớ” không phải điểm giữa và không được mã hóa thành điểm 3. Nếu dùng thang hài lòng, cần có nhãn cân bằng từ không hài lòng đến hài lòng, thay vì chỉ có các mức tích cực.

Đảo thứ tự ngẫu nhiên có thể giảm ảnh hưởng vị trí với một danh sách lựa chọn không có thứ bậc. Không đảo ngẫu nhiên các mức của thang đo có thứ tự, các bước thời gian hay những lựa chọn cần đi cùng nhau.

### Một luồng khảo sát tham khảo

```text
Giới thiệu và lựa chọn tham gia
    → Sàng lọc đúng đối tượng
    → Hành vi và trải nghiệm gần đây
    → Vấn đề đã gặp
    → Mức ảnh hưởng và cách xử lý
    → Thông tin phân nhóm cần thiết
    → Ý kiến thêm, nếu có
    → Xin phép liên hệ tiếp, nếu cần và tách riêng
```

Hỏi về trải nghiệm trước khi trình bày một giải pháp để giảm tác động gợi ý. Câu nhạy cảm hoặc cần suy nghĩ nhiều thường nên đặt sau khi người trả lời đã hiểu mục đích, nhưng không kéo dài khảo sát đến mức họ mệt và trả lời cho xong.

Logic rẽ nhánh cần loại bỏ câu không áp dụng. Người nói chưa gặp việc nhập lại không nên bị bắt buộc đánh giá mức khó chịu của việc đó. Cũng không được coi câu bị bỏ qua do rẽ nhánh là dữ liệu thiếu bất thường.

## 7. Bộ câu hỏi minh họa cho một quyết định sản phẩm

Sau đây là một bảng hỏi rút gọn cho ứng dụng lập kế hoạch cá nhân. Nó phục vụ tìm hiểu vấn đề, chưa phải khảo sát định giá hoặc kiểm chứng một giải pháp hoàn chỉnh.

**Phần mở đầu tham khảo:**

> Chúng tôi muốn tìm hiểu trải nghiệm lập kế hoạch của bạn để xác định nội dung cần cải thiện. Việc tham gia là tự nguyện. Bạn có thể bỏ qua câu không muốn trả lời hoặc dừng bất cứ lúc nào. Phần mô tả dữ liệu cần cho biết thông tin nào được thu thập, ai được truy cập và thời gian lưu giữ trước khi triển khai thực tế.

Không tự ghi “ẩn danh” nếu đường dẫn khảo sát, mã người dùng hoặc dữ liệu kết hợp vẫn có thể nhận diện người trả lời. Nếu cần nối với lịch sử sử dụng, phải mô tả việc đó phù hợp với cách thu thập và quyền truy cập thực tế.

| Mã | Câu hỏi | Định dạng và rẽ nhánh |
|---|---|---|
| Q1 | Trong 30 ngày qua, bạn có dùng ứng dụng này để lập kế hoạch ít nhất một lần không? | Có / Không / Không nhớ. Chỉ “Có” đi vào phần đo trải nghiệm; các trường hợp còn lại kết thúc phù hợp hoặc xử lý theo kế hoạch sàng lọc. |
| Q2 | Trong 30 ngày qua, bạn đã dùng ứng dụng để lập kế hoạch vào khoảng bao nhiêu ngày? | 1–2 / 3–5 / 6–10 / 11–20 / 21–30 / Không nhớ. |
| Q3 | Trong 30 ngày qua, khi lập kế hoạch bằng ứng dụng, bạn có phải nhập lại bằng tay công việc đã có trong một kế hoạch trước đó không? | Có / Không / Không nhớ. Chỉ “Có” trả lời Q4 và Q5. |
| Q4 | Trong lần gần nhất phải nhập lại như vậy, việc đó ảnh hưởng đến khả năng hoàn tất kế hoạch của bạn ở mức nào? | Thang 5 mức từ không ảnh hưởng đến ảnh hưởng rất nhiều; thêm không nhớ / không thể đánh giá. |
| Q5 | Trong lần đó, bạn đã xử lý như thế nào? | Chọn nhiều: nhập lại toàn bộ; chỉ nhập lại một phần; ghi ở công cụ khác; dừng lập kế hoạch; cách khác kèm ô nhập; không nhớ. Lựa chọn không nhớ được tách khỏi các lựa chọn nội dung. |
| Q6 | Nếu muốn, hãy kể ngắn gọn điều bạn đang cố hoàn thành trong lần đó. | Chỉ hiện khi Q3 = Có; câu mở, không bắt buộc; nhắc không đưa thông tin riêng tư không cần thiết. Q3 = Không hoặc Không nhớ đi thẳng Q7. |
| Q7 | Bạn có đồng ý để nhóm liên hệ về một cuộc trao đổi tiếp theo không? | Có / Không. Chỉ thu thông tin liên hệ khi cần và giải thích mục đích; tách khỏi câu trả lời trải nghiệm nếu thiết kế cho phép. |

Các lựa chọn ở Q5 là bản dự thảo cần kiểm tra qua thử nghiệm nhỏ. Nếu nhiều người chọn “cách khác”, có thể nhóm nghiên cứu chưa hiểu đủ cách người dùng xử lý vấn đề. Không tự gộp mọi câu trả lời khác thành một nhu cầu tính năng duy nhất.

Thông tin phân nhóm như mức hoạt động có thể đã có trong dữ liệu sản phẩm. Chỉ kết nối hoặc sử dụng khi phù hợp với mục đích đã thông báo; không hỏi lại một cách không cần thiết, cũng không âm thầm bổ sung dữ liệu ngoài phạm vi.

## 8. Thử nghiệm bảng hỏi trước khi phát rộng

Một bảng hỏi không chỉ cần đúng ngữ pháp. Người trả lời phải hiểu nội dung theo cùng một cách đủ để so sánh được.

### Hai vòng thử nghiệm khác nhau

**Kiểm tra cách hiểu:** mời một số người thuộc các nhóm mục tiêu đọc và giải thích họ hiểu từng câu như thế nào. Hỏi họ đang nhớ đến tình huống nào, vì sao chọn đáp án, có thiếu lựa chọn nào và có thấy câu nào gây áp lực không. Mục đích là tìm lỗi đo lường, không dùng số người này để ước lượng tỷ lệ của tổng thể.

**Chạy thử quy trình:** phát bản nháp ở quy mô nhỏ để kiểm tra thời gian hoàn thành, rẽ nhánh, hiển thị trên điện thoại, khả năng tiếp cận, lưu dữ liệu, lỗi gửi và các điểm bỏ dở.

Những việc cần kiểm tra gồm:

- Người không đủ điều kiện có kết thúc đúng luồng không?
- Người dùng trình đọc màn hình có hiểu nhãn câu hỏi và trạng thái lỗi không?
- Câu chọn nhiều có được xuất thành dữ liệu dễ phân tích không?
- Có bắt buộc nhập dữ liệu nhạy cảm không cần thiết không?
- Thời lượng hứa trong lời mời có phù hợp với quan sát thực tế không?
- Các lựa chọn “khác”, “không nhớ” hoặc bỏ trống có xuất hiện bất thường không?
- Có câu nào bị hiểu theo hai ý nghĩa khác nhau không?

Nếu sửa nội dung hoặc đáp án làm thay đổi ý nghĩa đo lường, cần đánh dấu phiên bản và cân nhắc không gộp phản hồi thử với phản hồi chính. Không sửa âm thầm giữa đợt thu thập rồi coi mọi câu trả lời là hoàn toàn tương đương.

## 9. Tuyển người và quản lý quá trình phản hồi

Lời mời cần mô tả trung tính mục đích, đối tượng, thời gian dự kiến, sự tự nguyện và cách xử lý dữ liệu. Tránh lời mời như “Hãy xác nhận tính năng mới tuyệt vời của chúng tôi” vì nó tuyển những người thích ý tưởng và định hướng cách trả lời ngay từ đầu.

### Kênh tuyển ảnh hưởng đến mẫu

- Khảo sát trong ứng dụng dễ tiếp cận người đang hoạt động, khó thấy người đã không quay lại.
- Email có thể tiếp cận nhóm không mở ứng dụng nhưng phụ thuộc địa chỉ hợp lệ, quyền liên hệ và khả năng thư được nhìn thấy.
- Cộng đồng công khai thường thu hút người gắn bó hoặc có quan điểm mạnh.
- Nhân viên chăm sóc khách hàng có thể tiếp cận người đang gặp vấn đề, nhưng nhóm này không đại diện cho mọi người dùng.

Có thể phối hợp nhiều kênh nếu được phép, nhưng cần ghi nguồn tuyển, tránh đếm trùng và xem xét liệu cách thu thập có làm câu trả lời khác nhau hay không.

### Khuyến khích tham gia mà không dẫn dắt

Nếu có quà cảm ơn, thông báo điều kiện rõ ràng và không gắn thưởng với mức độ hài lòng hay việc đồng ý với một phương án. Quà có thể làm thay đổi thành phần người tham gia hoặc thu hút phản hồi không có trải nghiệm thật. Vì vậy, cần kết hợp kiểm tra đủ điều kiện và chất lượng, không mặc định có thưởng là dữ liệu tốt hoặc dữ liệu xấu.

Nhắc lại lời mời có thể giúp tăng phản hồi, nhưng cần có giới hạn và tôn trọng từ chối. Nếu phải liên hệ lại, hãy dùng cách được phép và không gây áp lực cho người đã chọn không tham gia.

### Theo dõi đúng các mẫu số

Nên lưu các số lượng tách biệt:

```text
Đơn vị được chọn để mời
    → Lời mời gửi được
    → Người bắt đầu
    → Người đủ điều kiện
    → Người gửi câu trả lời
    → Phản hồi đủ tiêu chí phân tích
```

Tỷ lệ hoàn thành trong số người bắt đầu khác với tỷ lệ phản hồi trong số người được mời. Với đường dẫn công khai không biết bao nhiêu người đủ điều kiện đã nhìn thấy, không nên báo một “tỷ lệ phản hồi” chính xác bằng cách dùng lượt xem trang làm mẫu số tùy tiện.

Trong báo cáo nội bộ, có thể dùng chỉ số vận hành đơn giản nhưng phải viết rõ tử số và mẫu số. Với báo cáo nghiên cứu chính thức, định nghĩa tỷ lệ phản hồi còn cần xử lý tình trạng đủ điều kiện chưa biết, lời mời không gửi được và các trường hợp phản hồi một phần theo quy tắc đã chọn.

## 10. Nhận diện các nguồn sai lệch thay vì chỉ đếm phản hồi

Sai lệch là sự lệch có hệ thống giữa kết quả thu được và điều cần biết. Nó khác với biến động ngẫu nhiên do lấy mẫu. Một khảo sát có thể rất nhất quán mà vẫn sai một cách có hệ thống.

| Nguồn sai lệch | Dấu hiệu hoặc tình huống | Cách giảm rủi ro |
|---|---|---|
| Bao phủ | Chỉ mời người mở ứng dụng trong khi muốn hiểu cả người ngừng dùng. | Rà khung mẫu, bổ sung kênh hợp lệ, giới hạn phạm vi kết luận nếu không thể bao phủ. |
| Tự lựa chọn | Đường dẫn được chia sẻ trong nhóm người hâm mộ sản phẩm. | Theo dõi nguồn tuyển, chủ động tuyển các nhóm thiếu, tránh suy rộng quá mức. |
| Không phản hồi | Nhóm ít hoạt động nhận lời mời nhưng trả lời ít hơn. | So sánh đặc điểm đã biết của người phản hồi và người không phản hồi; điều chỉnh kế hoạch tuyển nếu phù hợp. |
| Sống sót | Chỉ nghe người còn sử dụng lâu dài. | Xem xét cả nhóm rời đi hoặc không hoàn thành hành trình trong đúng phạm vi nghiên cứu. |
| Ghi nhớ | Yêu cầu nhớ chính xác số lần gặp lỗi trong thời gian dài. | Thu hẹp cửa sổ, neo vào lần gần nhất, đối chiếu dữ liệu hành vi khi được phép. |
| Mong muốn được nhìn nhận tốt | Người trả lời né thừa nhận thao tác sai hoặc việc bỏ dở. | Ngôn ngữ không phán xét, bảo vệ riêng tư, không để người có quyền đánh giá gây áp lực. |
| Đồng ý theo quán tính | Người dùng chọn đồng ý với hầu hết phát biểu. | Ưu tiên câu hỏi trải nghiệm cụ thể, tránh chuỗi phát biểu dẫn dắt. |
| Thứ tự và đóng khung | Mô tả lợi ích tính năng trước khi hỏi vấn đề. | Hỏi hành vi trước, kiểm tra thứ tự, dùng diễn đạt trung tính. |
| Mệt mỏi và trả lời qua loa | Bỏ dở ở một cụm câu dài, trả lời quá nhanh hoặc lặp mẫu. | Rút ngắn, rẽ nhánh, thử trước; xem xét nhiều dấu hiệu trước khi loại dữ liệu. |
| Kênh và bối cảnh trả lời | Người được hỏi trước nhân viên hỗ trợ đưa câu trả lời khác khảo sát riêng tư. | Ghi nhận kênh và bối cảnh, tránh gộp mà không kiểm tra. |

Một tỷ lệ phản hồi thấp là tín hiệu cần điều tra, không tự chứng minh mức sai lệch lớn đến đâu. Tỷ lệ cao cũng không bảo đảm không có sai lệch. Điều quan trọng là sự khác biệt liên quan đến nội dung nghiên cứu giữa người có và không có mặt trong dữ liệu.

Không thể khẳng định đã “loại hết sai lệch”. Có thể giảm rủi ro, ghi nhận giới hạn và đánh giá kết luận nhạy thế nào với các giả định.

## 11. Làm sạch và phân tích mà không bóp méo dữ liệu

### Xác định tiêu chí trước khi xem kết quả thuận hay nghịch

Các quy tắc có thể bao gồm:

- Loại người không thuộc đối tượng theo tiêu chí sàng lọc đã định.
- Xử lý phản hồi trùng theo quy tắc rõ ràng, có cách bảo vệ dữ liệu nhận diện.
- Xác định mức độ hoàn thành cần thiết cho từng phân tích.
- Kiểm tra dấu hiệu trả lời không có nghĩa, mâu thuẫn nghiêm trọng hoặc không có trải nghiệm thật.
- Ghi số phản hồi bị loại và lý do, không xóa bản gốc tùy tiện.

Không loại một phản hồi chỉ vì người đó chê sản phẩm, chọn cùng một cột, có thời gian làm ngắn hoặc viết khác kỳ vọng. Những dấu hiệu này cần được đánh giá theo ngữ cảnh và quy tắc thống nhất, không dùng làm cớ để giữ lại câu trả lời mong muốn.

### Giữ đúng mẫu số cho từng câu

Giả sử 120 phản hồi hợp lệ, nhưng chỉ 32 người chọn đã gặp một tình huống và đi tới câu hỏi mức ảnh hưởng. Khi đó:

- Tỷ lệ đã gặp tình huống dùng mẫu số những người có câu trả lời hợp lệ cho câu sàng lọc tình huống.
- Phân bố mức ảnh hưởng chỉ mô tả những người đã gặp và trả lời được câu hỏi đó.
- Không lấy số người chọn “ảnh hưởng nhiều” chia cho 32 rồi diễn đạt thành tỷ lệ của toàn bộ 120 người.
- “Không nhớ”, bỏ trống và không được hỏi do rẽ nhánh phải phân biệt trong dữ liệu.

Với thang mức độ, báo phân bố từng mức thường dễ hiểu hơn chỉ báo một điểm trung bình. Nếu gộp hai mức cao nhất, cần ghi rõ quy tắc gộp và mẫu số. Không tự coi khoảng cách giữa mọi mức bằng nhau trong mọi cách phân tích.

### Phân tích theo nhóm nhưng tránh tìm khác biệt bằng mọi giá

Ưu tiên các nhóm đã dự kiến trong kế hoạch. Với mỗi bảng, ghi số người thực tế. Khi chia liên tục theo gói dịch vụ, thiết bị, độ tuổi và kênh tuyển, các ô có thể quá nhỏ để diễn giải ổn định và có nguy cơ làm lộ danh tính.

Nếu so sánh rất nhiều nhóm, có thể xuất hiện chênh lệch do ngẫu nhiên. Phân tích phát hiện sau khi xem dữ liệu nên được gắn nhãn khám phá và kiểm tra lại trước khi dùng làm căn cứ mạnh cho lộ trình.

### Mã hóa câu trả lời mở

Đọc các câu trả lời để xây dựng nhóm chủ đề và định nghĩa mỗi nhóm. Một câu có thể mang nhiều chủ đề nếu quy tắc cho phép. Có thể cho hai người cùng mã hóa một phần dữ liệu rồi trao đổi những trường hợp không nhất quán.

Trích dẫn giúp diễn tả trải nghiệm, nhưng một câu chuyện nổi bật không chứng minh chủ đề đó phổ biến. Khi báo số lượng, nói rõ đang đếm người, câu trả lời hay lượt nhắc. Khử thông tin nhận diện không cần thiết trước khi chia sẻ trích dẫn.

## 12. Sản phẩm mẫu: hồ sơ khảo sát và quyết định khám phá

### Bối cảnh và dữ liệu

Trong ví dụ giả định, nhóm sản phẩm muốn tìm hiểu việc phải nhập lại công việc khi lập kế hoạch. Tổng thể mục tiêu gồm **2.000 người** đã lập kế hoạch ít nhất một lần trong 30 ngày trước ngày chốt danh sách:

- **1.400 người**, tương ứng **70%**, có hoạt động trong 7 ngày gần nhất.
- **600 người**, tương ứng **30%**, không có hoạt động trong 7 ngày gần nhất nhưng có lập kế hoạch trong cửa sổ 30 ngày.

Nhóm thứ hai chưa được gọi là “đã bỏ sản phẩm”, vì việc không hoạt động trong 7 ngày chưa chứng minh họ đã rời đi.

Khung liên hệ được phép chỉ bao phủ **1.800 trong 2.000 người**. Nhóm nghiên cứu tuyển theo hạn ngạch, chọn người thuận tiện liên hệ trong từng nhóm, không chọn ngẫu nhiên. Các lời mời gửi được được ghi nhận như sau:

| Chỉ tiêu | Có hoạt động 7 ngày gần nhất | Không hoạt động 7 ngày gần nhất | Tổng |
|---|---:|---:|---:|
| Quy mô tổng thể mục tiêu | 1.400 | 600 | 2.000 |
| Người được mời, lời mời gửi được | 120 | 120 | 240 |
| Người gửi phản hồi | 110 | 25 | 135 |
| Phản hồi hợp lệ sau sàng lọc và kiểm tra | 100 | 20 | 120 |
| Người chọn “Có” tại câu đã phải nhập lại công việc | 20 | 12 | 32 |

Tất cả 120 phản hồi hợp lệ đều có câu trả lời dùng được cho câu về nhập lại công việc. Các phản hồi còn lại bị loại theo quy tắc đã xác định trước, không dựa trên mức độ khen chê.

### Tính các chỉ số vận hành

```text
Người gửi phản hồi / người được mời:
135 / 240 = 56,25%

Phản hồi hợp lệ / người được mời:
120 / 240 = 50%

Phản hồi hợp lệ trong nhóm có hoạt động gần đây:
100 / 120 ≈ 83,3%

Phản hồi hợp lệ trong nhóm không hoạt động gần đây:
20 / 120 ≈ 16,7%
```

Các phép tính này có mẫu số rõ ràng trong ví dụ, không mặc định là một định nghĩa tỷ lệ phản hồi chuẩn cho mọi thiết kế khảo sát. Chênh lệch giữa hai nhóm cho thấy cơ cấu phản hồi đã thay đổi mạnh so với kế hoạch mời.

### Đọc tỷ lệ trải nghiệm đã gặp

```text
Nhóm có hoạt động gần đây:
20 / 100 = 20%

Nhóm không hoạt động gần đây:
12 / 20 = 60%

Toàn bộ mẫu, chưa điều chỉnh:
32 / 120 ≈ 26,7%
```

Trong mẫu phân tích, nhóm có hoạt động gần đây chiếm `100 / 120 ≈ 83,3%`, trong khi chỉ chiếm 70% tổng thể mục tiêu. Nhóm không hoạt động gần đây vừa ít người trả lời hơn vừa có tỷ lệ báo gặp vấn đề cao hơn trong dữ liệu thu được.

Một phép tính theo cơ cấu tổng thể đã biết là:

```text
Tỷ lệ điều chỉnh theo hai nhóm:
0,70 × 0,20 + 0,30 × 0,60
= 0,14 + 0,18
= 0,32 = 32%
```

Đây là một phép điều chỉnh cơ cấu minh họa, **không phải bằng chứng mẫu đã đại diện**. Nó dựa trên giả định rằng người phản hồi trong mỗi nhóm phản ánh đủ tốt trải nghiệm của toàn bộ nhóm. Giả định đó có thể sai: trong nhóm không hoạt động gần đây, người rất bức xúc có thể dễ trả lời hơn, hoặc người gặp trở ngại nhiều nhất lại không muốn tham gia.

Phép điều chỉnh cũng không tự sửa việc khung liên hệ bỏ sót 200 người, tuyển mẫu thuận tiện, cách hiểu câu hỏi hoặc sai lệch ghi nhớ. Trọng số có thể làm ước lượng biến động hơn; không tính độ chính xác như thể đã có một mẫu ngẫu nhiên đơn với cơ cấu lý tưởng.

### Hai cách trình bày kết quả

**Kết luận không phù hợp:**

> 32% người dùng chắc chắn cần nút sao chép kế hoạch. Đây là nguyên nhân khiến người dùng rời đi, nên cần đưa tính năng vào lộ trình phát triển ngay.

Câu này chuyển từ trải nghiệm tự khai báo sang nhu cầu giải pháp, từ khác biệt giữa nhóm sang nguyên nhân rời đi, và bỏ qua giới hạn lấy mẫu.

**Kết luận phù hợp hơn:**

> Trong 120 phản hồi hợp lệ được tuyển phi xác suất, 32 người, tương ứng 26,7%, cho biết đã phải nhập lại công việc trong 30 ngày qua. Tỷ lệ trong nhóm không hoạt động 7 ngày gần nhất cao hơn trong nhóm có hoạt động, nhưng nhóm này chỉ có 20 phản hồi. Điều chỉnh mô tả theo cơ cấu hai nhóm cho kết quả 32%, phụ thuộc giả định về người không phản hồi và khoảng trống bao phủ. Đây là tín hiệu để tìm hiểu sâu vấn đề nhập lại, chưa chứng minh một giải pháp cụ thể hoặc quan hệ nhân quả với việc ngừng sử dụng.

### Chuyển kết quả thành hành động

Các bước hợp lý có thể là:

1. Xem xét khả năng tiếp cận và đặc điểm đã biết của nhóm không phản hồi trong phạm vi dữ liệu được phép sử dụng.
2. Mời người đã đồng ý liên hệ tiếp để tìm hiểu lần nhập lại gần nhất, bao gồm cả người có và không có hoạt động gần đây.
3. Đối chiếu với dữ liệu hành vi phù hợp để kiểm tra cách hiểu về nhập lại và sử dụng lại kế hoạch.
4. Xác định nhiều hướng giải quyết, chẳng hạn tái sử dụng mẫu, cải thiện cách tìm kế hoạch cũ hoặc thay đổi luồng lập kế hoạch.
5. Thử nghiệm giải pháp có triển vọng rồi đo hành vi thực tế trước khi đưa ra cam kết lớn trong lộ trình.

Không cần chờ một khảo sát “hoàn hảo” để học tiếp. Cần biết kết luận nào đã có căn cứ và kết luận nào vẫn chỉ là giả thuyết.

### Sản phẩm đầu ra hoàn chỉnh: phiếu quyết định nghiên cứu

Phiếu dưới đây dùng cùng bối cảnh, bảng hỏi Q1–Q7 và số liệu giả định ở trên. Đây là kết quả của một vòng nghiên cứu, không phải đề xuất đã được phê duyệt để triển khai tính năng.

| Trường | Nội dung đã điền |
|---|---|
| Quyết định cần hỗ trợ | Có nên dành vòng khám phá tiếp theo cho trở ngại nhập lại công việc khi lập kế hoạch? |
| Tổng thể và đơn vị | 2.000 người đã lập kế hoạch trong 30 ngày trước ngày chốt danh sách; một người là một đơn vị. Mức hoạt động 7 ngày gần nhất được chốt cùng thời điểm. |
| Tuyển mẫu | Khung liên hệ hợp lệ bao phủ 1.800/2.000 người; mời 120 người mỗi nhóm theo hạn ngạch và thuận tiện, không chọn ngẫu nhiên. |
| Công cụ và xử lý | Dùng bảng hỏi Q1–Q7; chỉ Q1 = Có vào phần trải nghiệm. Q3 = Có mở Q4–Q6; nhánh còn lại đến Q7. Dùng quy tắc loại đã định trước, không loại vì ý kiến tiêu cực. |
| Kết quả chính | 135/240 người được mời gửi phản hồi; 120 hợp lệ. Trong 120 người trả lời dùng được ở Q3, có 32 người báo nhập lại, tương ứng 26,7%; từng nhóm là 20/100 và 12/20. |
| Phân tích độ nhạy | Điều chỉnh cơ cấu 70% và 30% cho kết quả mô tả 32%. Chỉ trình bày song song với 26,7%, ghi rõ giả định trong nhóm và không công bố sai số như mẫu ngẫu nhiên. |
| Giới hạn | Chưa biết trải nghiệm của 200 người ngoài khung; tự lựa chọn và không phản hồi có thể khác nhau trong mỗi nhóm; trải nghiệm tự khai báo chưa chứng minh nguyên nhân ngừng sử dụng. |
| Quyết định hiện tại | Ưu tiên tìm hiểu sâu trở ngại nhập lại, chưa cam kết xây nút sao chép và chưa kết luận tác động giữ chân. |
| Hành động và bằng chứng cần thêm | Người phụ trách nghiên cứu chọn người đã đồng ý liên hệ tiếp ở cả hai nhóm để tìm hiểu lần nhập lại gần nhất; phối hợp người phụ trách phân tích đối chiếu dữ liệu hành vi được phép. Cập nhật phiếu sau khi có bằng chứng đồng thuận hoặc mâu thuẫn. |

**Bảng quy tắc nghiệm thu trước khi chia sẻ phiếu:**

| Given: điều kiện | When: kiểm tra | Then: xử lý bắt buộc |
|---|---|---|
| Có 32 người chọn Có trên 120 câu trả lời dùng được ở Q3 | Viết tỷ lệ chung của mẫu | Ghi 32/120 = 26,7% và nêu tuyển phi xác suất; không ghi 26,7% toàn bộ người dùng. |
| Người chọn Không hoặc Không nhớ ở Q3 | Xuất Q4–Q6 để phân tích | Ghi không được hỏi do rẽ nhánh; không điền mức ảnh hưởng bằng 0 và không hỏi về “lần đó”. |
| Có tỷ trọng tổng thể nhưng một nhóm không có câu trả lời hợp lệ | Tính tỷ lệ điều chỉnh | Dừng phép tính chung, ghi chưa ước lượng được nhóm đó; không coi tỷ lệ của nhóm là 0 hoặc lấy nhóm khác thay thế. |
| Có trích dẫn trải nghiệm hoặc người đồng ý liên hệ tiếp | Chuẩn bị chia sẻ và tuyển tiếp | Bỏ thông tin nhận diện không cần thiết; chỉ dùng kênh và mục đích được phép, tôn trọng từ chối. |

**Ba lựa chọn thiết kế và lý do:**

1. Giữ cả nhóm có và không có hoạt động gần đây vì chỉ khảo sát người mở ứng dụng sẽ thiếu trải nghiệm liên quan. Hai nhóm được gọi theo hành vi đã quan sát, không gán nhãn người đã rời bỏ.
2. Tách tỷ lệ trải nghiệm Q3 khỏi mức ảnh hưởng Q4 vì chúng có mẫu số khác nhau. Người không gặp tình huống không thể cung cấp mức ảnh hưởng của một lần nhập lại chưa xảy ra.
3. Đặt giới hạn ngay cạnh kết quả và giữ hai tỷ lệ mô tả vì thay đổi cơ cấu mẫu có thể thay đổi cách đọc. Trọng số không khắc phục được mọi sai lệch trong nhóm hay khoảng trống khung mẫu.

**Nhánh ngoại lệ:** Nếu không có người thuộc nhóm không hoạt động đồng ý liên hệ tiếp, không tự tìm số điện thoại hoặc dùng người hoạt động để đại diện thay. Ghi thiếu bằng chứng cho nhóm đó, kiểm tra khả năng mời lại trong phạm vi được phép và giữ quyết định tính năng ở trạng thái chưa đủ căn cứ.

## 13. Báo cáo đủ thông tin để người khác đánh giá kết quả

Một bản tóm tắt khảo sát phục vụ quản lý sản phẩm nên có:

| Nội dung | Thông tin cần ghi |
|---|---|
| Quyết định và câu hỏi nghiên cứu | Kết quả dùng cho quyết định nào, không dùng cho việc gì. |
| Phạm vi | Tổng thể mục tiêu, điều kiện tham gia, đơn vị phân tích và khoảng thời gian hành vi. |
| Thu thập | Thời gian khảo sát, kênh tuyển, khung mẫu và cách chọn người. |
| Mẫu | Số người được mời, phản hồi, hợp lệ và số lượng theo nhóm quan trọng. |
| Công cụ đo | Câu hỏi, lựa chọn trả lời, rẽ nhánh, phiên bản bảng hỏi. |
| Xử lý | Quy tắc loại phản hồi, dữ liệu thiếu, trùng lặp, trọng số nếu có. |
| Kết quả | Tử số, mẫu số, tỷ lệ và bất định phù hợp với thiết kế. |
| Giới hạn | Bao phủ, không phản hồi, tự khai báo và các giả định chưa kiểm tra. |
| Hành động | Điều sẽ làm tiếp, điều chưa nên cam kết, bằng chứng còn thiếu. |

Khi chuyển kết quả thành ưu tiên tính năng, không dùng tỷ lệ đồng ý như phiếu bầu quyết định toàn bộ lộ trình. Cần kết hợp mức nghiêm trọng của vấn đề, phân khúc phục vụ, giá trị sản phẩm, chi phí, rủi ro và mức chắc chắn của bằng chứng.

Nếu dùng kết quả để truyền thông định vị hoặc ra mắt, càng cần giữ nguyên phạm vi và cách đo. “60% trong 20 người thuộc một nhóm phản hồi” không được đổi thành “60% khách hàng của chúng tôi gặp vấn đề”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Khảo sát cộng đồng có 500 người nên đại diện cho mọi khách hàng.” | Nhầm số lượng với cơ chế chọn mẫu; người không ở cộng đồng không có cùng cơ hội xuất hiện. | Sai: suy rộng toàn bộ khách hàng → Đúng: nêu phạm vi thành viên tự nguyện, bổ sung khung tiếp cận phù hợp nếu cần suy rộng. |
| Gọi tuyển thuận tiện đủ mỗi nhóm 100 người là lấy mẫu phân tầng xác suất. | Nhầm hạn ngạch với chọn ngẫu nhiên; báo sai độ chắc chắn thống kê. | Ghi “hạn ngạch, phi xác suất”; chỉ dùng tên phân tầng xác suất khi có chọn ngẫu nhiên và xác suất chọn biết được trong từng tầng. |
| Hỏi “Tính năng mới tiện lợi và nhanh có giúp bạn học đều không?” | Dẫn dắt và gộp nhiều thuộc tính; không biết câu trả lời phản ánh nội dung nào. | Hỏi hành vi gần nhất trước; tách tốc độ, mức dễ dùng và tần suất học thành câu riêng nếu thực sự cần đo. |
| Ép người chưa gặp lỗi chọn mức ảnh hưởng; mã hóa “không nhớ” thành điểm giữa. | Lẫn không áp dụng với cường độ cảm nhận; tạo dữ liệu không có nghĩa. | Rẽ nhánh theo tình huống; lưu riêng câu không được hỏi, không nhớ và bỏ trống, chỉ tính phân bố trên câu trả lời hợp lệ. |
| Chia người chọn ảnh hưởng nhiều cho số người tới Q4 rồi gọi là tỷ lệ toàn bộ mẫu. | Đánh tráo mẫu số nhánh với mẫu số tổng; phóng đại mức phổ biến của trở ngại. | Ghi rõ “x/y người gặp tình huống và trả lời được Q4”; muốn mô tả toàn mẫu cần dữ liệu và mẫu số thích hợp, không suy bằng cách đổi nhãn. |
| Gắn sai số ±5 điểm phần trăm cho 385 phản hồi từ đường dẫn mở. | Áp công thức mẫu ngẫu nhiên đơn cho mẫu tự chọn; che khuất sai lệch hệ thống. | Bỏ nhãn sai số đó; công bố cách tuyển và giới hạn, hoặc lập thiết kế xác suất và phương pháp ước lượng phù hợp trước khi thu thập. |
| Loại ý kiến chê hoặc đổi câu hỏi giữa đợt rồi gộp dữ liệu. | Chọn lọc kết quả thuận ý và thay đổi phép đo; kết luận không còn so sánh được. | Khóa tiêu chí loại trước khi phân tích, ghi nhật ký xử lý; gắn phiên bản bảng hỏi và đánh giá tính tương đương trước khi gộp. |

## Bài thực hành

Các bài độc lập, đều dùng dữ kiện giả định. Không cộng dữ liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Sửa câu hỏi dẫn dắt

**Đầu vào:** Nhóm ứng dụng ghi chú muốn chọn trở ngại cần khám phá trong luồng tìm ghi chú cũ. Câu dự thảo là “Bạn có thích công cụ tìm kiếm thông minh nhanh và chính xác của chúng tôi không?”.

**Yêu cầu đầu ra:** Viết hai lỗi của câu dự thảo, một câu sàng lọc hành vi trong 7 ngày qua, một câu đo mức hoàn thành ở lần tìm gần nhất và luồng cho người không có lần tìm nào. Cung cấp đủ lựa chọn trả lời, không giới thiệu giải pháp mới.

### Bài 2. Phân loại mẫu và giới hạn kết luận

**Đầu vào:** Một công cụ làm việc nhóm có 800 người dùng trả phí và 200 người miễn phí, đều đã dùng ít nhất một lần trong 30 ngày. Phương án A chọn ngẫu nhiên 80 người trả phí và 20 người miễn phí từ danh sách liên hệ hợp lệ bao phủ toàn bộ hai nhóm. Phương án B đăng đường dẫn công khai rồi nhận người tự nguyện đến khi đủ hai hạn ngạch 80 và 20.

**Yêu cầu đầu ra:** Gọi tên hai phương pháp; chỉ ra điều kiện A còn phải kiểm tra khi đã có phản hồi; viết một câu giới hạn cho B và giải thích vì sao cùng cơ cấu 80/20 không làm hai phương án tương đương.

### Bài 3. Xử lý mẫu số và câu không được hỏi

**Đầu vào:** Có 90 người đủ điều kiện gửi phản hồi. Q3 về gặp lỗi xuất báo cáo có 24 Có, 50 Không, 10 Không nhớ và 6 bỏ trống. Chỉ 24 người chọn Có được tới Q4: 20 người trả lời thang ảnh hưởng dùng được (8 trong số này chọn hai mức cao nhất), 3 người chọn Không nhớ và 1 người bỏ trống. Quy tắc phân tích đã định: tỷ lệ đã gặp lỗi chỉ tính trên Có/Không; phân bố ảnh hưởng chỉ tính trên thang dùng được.

**Yêu cầu đầu ra:** Tính hai tỷ lệ theo quy tắc, ghi đúng tử/mẫu và số bị loại khỏi mỗi phép tính. Phân biệt cách lưu Q4 của người chọn Không ở Q3 với người chọn Có nhưng bỏ trống Q4; viết một câu báo cáo không suy rộng cả 90 người.

### Bài 4. Ra quyết định khi thiếu một nhóm

**Đầu vào:** Khảo sát một ứng dụng quản lý chi tiêu có hai nhóm mục tiêu: 700 người hoạt động tuần qua và 300 người chỉ hoạt động trong 30 ngày nhưng không trong tuần qua. Khung liên hệ được phép bao phủ đủ hai nhóm. Mẫu phi xác suất hiện có 80 phản hồi hợp lệ ở nhóm đầu, 16 người báo nhập liệu lặp; nhóm sau có 0 phản hồi hợp lệ. Người quản lý đề nghị ghi tỷ lệ chung là `70% × 20% + 30% × 0% = 14%` và chốt xây tự động nhập liệu. Không có quyền dùng kênh liên hệ ngoài khung đã cho.

**Yêu cầu đầu ra:** Chỉ ra lỗi của 14%; viết bảng quyết định ba nhánh cho trường hợp nhóm sau tiếp tục bằng 0, có thêm phản hồi hợp lệ hoặc từ chối tham gia. Kèm cách báo cáo hiện tại và điều kiện trước khi cân nhắc giải pháp, không tự đặt một cỡ mẫu “đủ” phổ quát.

### Bài 5. Thiết kế khảo sát tổng hợp cho ứng dụng học ngoại ngữ

Bạn phụ trách một ứng dụng học ngoại ngữ. Nhóm muốn biết vì sao một số người dừng học sau giai đoạn đầu. Một đồng nghiệp đề xuất đăng khảo sát trong nhóm cộng đồng với hai câu:

1. “Bạn có đồng ý rằng bài học thông minh và nhắc học cá nhân hóa sẽ giúp bạn học đều hơn không?”
2. “Bạn sẽ trả bao nhiêu mỗi tháng cho tính năng này?”

Nhóm dự kiến lấy 500 câu trả lời và công bố kết quả là đại diện cho tất cả người đã thử ứng dụng. Đây là tình huống giả định; chưa có dữ liệu thực tế nào được thu thập.

Hãy thực hiện:

1. Viết một quyết định sản phẩm cần hỗ trợ và hai điều chưa biết, chưa gắn với giải pháp.
2. Định nghĩa tổng thể mục tiêu, đơn vị phân tích và khung tuyển mẫu khả thi.
3. Chỉ ra ít nhất bốn nguồn sai lệch trong đề xuất ban đầu.
4. Viết lại một luồng từ bốn đến sáu câu hỏi, có câu sàng lọc và rẽ nhánh phù hợp.
5. Đề xuất cách đưa người đã ít hoặc không còn hoạt động vào kế hoạch tuyển mà không tự ý sử dụng thông tin liên hệ ngoài phạm vi được phép.
6. Viết một câu mô tả đúng phạm vi nếu cuối cùng vẫn chỉ thu được phản hồi tự nguyện trong cộng đồng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Hai lỗi chính là dẫn dắt bằng từ “thông minh” và gộp tốc độ với độ chính xác. Một luồng thay thế:

- S1: “Trong 7 ngày qua, bạn có tìm một ghi chú đã tạo trước đó trong ứng dụng không?” Có / Không / Không nhớ. Chỉ Có tới S2; hai nhánh còn lại kết thúc phần trải nghiệm, không bị xem là tìm thất bại.
- S2: “Trong lần tìm gần nhất đó, kết quả nào mô tả đúng nhất điều bạn đã làm được?” Tìm được đúng ghi chú cần tìm / Chỉ tìm được một phần nội dung cần tìm / Không tìm được / Không nhớ / Không muốn trả lời.

S1 xác nhận có tình huống thật; S2 đo kết quả của một lần cụ thể, không trộn với đánh giá một giải pháp hoặc giả định mọi người đã dùng chức năng tìm kiếm hiện tại.

### Bài 2

A là lấy mẫu phân tầng xác suất theo loại gói vì chọn ngẫu nhiên trong hai tầng với khung bao phủ đủ. B là tuyển tự nguyện theo hạn ngạch, phi xác suất. Với A vẫn cần kiểm tra việc gửi lời mời, không phản hồi theo tầng, trùng đơn vị và chất lượng câu hỏi; tính ngẫu nhiên lúc chọn không bảo đảm mẫu phản hồi cuối cùng không lệch.

Câu giới hạn cho B: “Kết quả mô tả những người tự nguyện tham gia theo hạn ngạch 80 trả phí và 20 miễn phí, chưa chứng minh tỷ lệ trải nghiệm của toàn bộ 1.000 người dùng.” Cơ cấu khớp chỉ cân bằng một biến đã biết, không kiểm soát khác biệt trong từng nhóm giữa người trả lời và người không trả lời.

### Bài 3

- Tỷ lệ đã gặp lỗi trong số trả lời Có/Không: `24 / (24 + 50) = 24/74 ≈ 32,4%`. Không tính 10 Không nhớ và 6 bỏ trống; vẫn báo riêng 16 trường hợp này, không biến thành Không.
- Tỷ lệ hai mức ảnh hưởng cao nhất trong số trả lời thang dùng được: `8/20 = 40%`. Trong 24 người được hỏi Q4, không tính 3 Không nhớ và 1 bỏ trống vào phân bố thang.
- Q4 của người chọn Không ở Q3 là “không được hỏi do rẽ nhánh”; Q4 bỏ trống sau Q3 = Có là “được hỏi nhưng không trả lời”. Hai trạng thái phục vụ kiểm tra luồng và chất lượng khác nhau nên không gộp thành điểm 0.
- Câu báo cáo: “Trong 20 người đã báo gặp lỗi và trả lời được thang ảnh hưởng, 8 người, tương ứng 40%, chọn hai mức cao nhất; chưa thể gọi đó là 40% của cả 90 người.”

### Bài 4

Không có phản hồi không đồng nghĩa không gặp vấn đề. Tỷ lệ của nhóm sau chưa xác định nên phép cộng ra 14% không hợp lệ; hiện chỉ mô tả được 16/80 = 20% trong mẫu phản hồi của nhóm hoạt động tuần qua.

| Điều kiện | Hành động tuyển và phân tích | Quyết định được phép rút ra |
|---|---|---|
| Nhóm sau vẫn có 0 phản hồi hợp lệ | Kiểm tra lời mời và khả năng tiếp cận trong khung được phép; báo thiếu nhóm, không điền 0%. | Chưa có tỷ lệ chung theo hai nhóm; chưa chốt giải pháp từ số liệu hiện tại. |
| Có thêm phản hồi hợp lệ | Báo riêng tử/mẫu của nhóm sau; đánh giá chất lượng, quy mô nhóm và giả định trong nhóm trước khi tính mô tả điều chỉnh. | Có thể cập nhật tín hiệu khám phá, nhưng mẫu phi xác suất vẫn không tự trở thành đại diện. |
| Người được mời từ chối | Ghi tình trạng từ chối theo quy tắc, dừng gây áp lực và không chuyển kênh ngoài phạm vi. | Chấp nhận giới hạn hoặc thu hẹp câu hỏi; không thay nhóm này bằng người dễ liên hệ. |

Trước khi cân nhắc tự động nhập liệu, cần làm rõ lần nhập lặp, mức ảnh hưởng và giải pháp thay thế qua bằng chứng bổ sung phù hợp. Tỷ lệ khai báo không chứng minh giải pháp đó hiệu quả hoặc là lựa chọn tốt nhất.

### Bài 5

Đối chiếu lần lượt sáu yêu cầu của đề:

1. **Quyết định:** chọn trở ngại cần khám phá để cải thiện giai đoạn đầu. Hai điều chưa biết là người dùng cố hoàn thành điều gì ở lần học gần nhất và trở ngại nào ngăn họ tiếp tục; chưa giả định thiếu nhắc nhở.
2. **Phạm vi:** minh họa chọn người hoàn thành bài đầu tiên từ 1–7/4 của cùng một năm nghiên cứu; chốt danh sách vào 8/5 để mọi người đều đã qua cửa sổ quan sát 30 ngày tính từ ngày hoàn thành bài đầu, kể cả ngày đó. Một người là một đơn vị. Khung tuyển là danh sách liên hệ hợp lệ được phép; báo phần bao phủ thay vì mặc định toàn bộ người từng dùng.
3. **Sai lệch:** tự lựa chọn ở cộng đồng, thiếu bao phủ người không tham gia cộng đồng, sống sót nếu người đã ngừng học rời nhóm, câu hỏi dẫn dắt và gộp hai giải pháp. Câu hỏi tiền còn thiếu bối cảnh và người quyết định chi trả. 500 phản hồi không tự sửa các lỗi đó.
4. **Bảng hỏi:** có thể dùng sáu câu dưới đây, thử cách hiểu trước khi phát rộng.

| Mã | Câu hỏi và lựa chọn | Rẽ nhánh |
|---|---|---|
| L1 | Bạn có hoàn thành bài đầu tiên từ 1–7/4 trong năm nghiên cứu không? Có / Không / Không nhớ. | Chỉ Có vào phần trải nghiệm; thông tin thời gian phải được giải thích rõ trong bản triển khai. |
| L2 | Trong 30 ngày tính từ ngày hoàn thành bài đầu, kể cả ngày đó, bạn có học thêm bài nào trong ứng dụng không? Có / Không / Không nhớ. | Tất cả người qua L1 đi L3. |
| L3 | Trong lần học gần nhất thuộc cửa sổ 30 ngày đó, bạn muốn hoàn thành điều gì? Ô mở tùy chọn, nhắc không ghi thông tin riêng tư. | Nếu không học thêm thì nhớ lại lần hoàn thành bài đầu. Sau đó đi L4. |
| L4 | Lần đó có điều gì cản trở bạn tiếp tục học như dự định không? Có / Không / Không nhớ / Không có dự định học tiếp khi đó. | Chỉ Có đi L5; các lựa chọn khác đi L6. |
| L5 | Điều cản trở chính là gì? Thiếu thời gian / Nội dung không phù hợp mức học / Khó thao tác / Lỗi kỹ thuật / Cách khác kèm ô nhập / Không nhớ / Không muốn trả lời. | Chọn một; danh sách là dự thảo cần thử trước. |
| L6 | Bạn có đồng ý để nhóm liên hệ về cuộc trao đổi tiếp theo không? Có / Không. | Chỉ xin kênh liên hệ khi cần, theo mục đích đã mô tả; tách khỏi việc đồng ý trả lời khảo sát. |

5. **Tiếp cận nhóm ít hoạt động:** dùng hành vi quan sát trong cùng cửa sổ 30 ngày tính từ ngày hoàn thành bài đầu để chia nhóm rồi tuyển qua danh sách được phép, không chỉ qua cộng đồng. Nếu không thể tiếp cận người đã ngừng học, ghi khoảng trống; không tìm thông tin cá nhân ở nguồn khác để bù.
6. **Báo cáo:** “Kết quả chỉ mô tả những thành viên cộng đồng tự nguyện trả lời khảo sát trong đợt này; chưa đại diện cho mọi người đã thử ứng dụng.” Khi có dữ liệu, thêm tử số, mẫu số và thời gian thu thập thực tế. Chưa có dữ liệu thì không điền một tỷ lệ tưởng tượng.

</details>

## Câu hỏi tự kiểm tra

1. Khung chọn mẫu khác tổng thể mục tiêu ở điểm nào, và chọn ngẫu nhiên có sửa được khung bị thiếu nhóm không?
2. Vì sao tỷ lệ phản hồi cao chưa đủ để khẳng định khảo sát không có sai lệch?
3. “Không nhớ”, bỏ trống và không được hỏi do rẽ nhánh có nên dùng chung một mã không? Vì sao?
4. Khi nào thứ tự lựa chọn nên được giữ nguyên thay vì đảo ngẫu nhiên?
5. Vì sao tỷ lệ nói “sẽ dùng” không tương đương tác động giữ chân của một tính năng?
6. Nếu sửa cách diễn đạt câu hỏi giữa đợt thu thập, cần làm gì trước khi gộp phản hồi?
7. Khi nào điều chỉnh theo cơ cấu nhóm vẫn không giải quyết được sai lệch của khảo sát?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Tổng thể là tập cần kết luận; khung là danh sách hoặc cơ chế tiếp cận thực tế. Chọn ngẫu nhiên chỉ trong khung không đưa được nhóm nằm ngoài khung vào mẫu, nên vẫn phải đánh giá bao phủ.
2. Tỷ lệ cao chỉ cho biết kết quả tham gia theo định nghĩa đã dùng. Khung có thể thiếu người hoặc câu hỏi có thể dẫn dắt; cần đánh giá sự khác biệt liên quan đến chủ đề, không chỉ nhìn một tỷ lệ.
3. Không nên gộp. Không nhớ là thông tin về khả năng hồi tưởng, bỏ trống là không có câu trả lời dù được hỏi, còn rẽ nhánh nghĩa là câu không áp dụng trong luồng; gộp chúng sẽ làm sai mẫu số và che lỗi bảng hỏi.
4. Giữ nguyên các thang có thứ bậc, trình tự thời gian và nhóm lựa chọn cần đi cùng nhau để người trả lời hiểu đúng quan hệ. Đảo ngẫu nhiên phù hợp hơn với danh sách không thứ bậc khi muốn kiểm tra hoặc giảm ảnh hưởng vị trí.
5. Ý định là câu trả lời giả định, chưa chịu đánh đổi và điều kiện sử dụng thực tế. Tác động giữ chân cần dữ liệu hành vi và thiết kế đánh giá phù hợp, không thể suy nhân quả từ thiện cảm với ý tưởng.
6. Ghi phiên bản và thời điểm đổi, xem ý nghĩa đo lường có thay đổi không, thử lại cách hiểu và luồng nếu cần. Khi không tương đương, phân tích riêng thay vì coi chênh lệch do sản phẩm hoặc người dùng thay đổi.
7. Khi người phản hồi khác người không phản hồi ngay trong từng nhóm, khung bỏ sót người hoặc câu hỏi đo sai. Cân lại tỷ trọng chỉ xử lý cơ cấu của biến đã dùng, không tự làm đúng những phần chưa quan sát hoặc đo lường sai.

</details>

## Checklist nghiệm thu

- [ ] Quyết định sản phẩm, điều chưa biết và kết luận ngoài phạm vi đã được viết riêng trước khi thu thập.
- [ ] Tổng thể mục tiêu, đơn vị phân tích, ngày chốt danh sách và cửa sổ hành vi có tiêu chí kiểm tra được.
- [ ] Khung mẫu và khoảng trống bao phủ được ghi rõ; việc liên hệ và nối dữ liệu đúng phạm vi được phép.
- [ ] Phương pháp chọn người được gọi đúng tên; hạn ngạch không bị mô tả thành phân tầng xác suất khi thiếu chọn ngẫu nhiên.
- [ ] Câu hỏi đã bỏ từ dẫn dắt, tách nội dung kép và có lựa chọn bao phủ, không chồng lấn.
- [ ] Luồng đã thử cho người đủ điều kiện, không đủ điều kiện, không gặp tình huống và không nhớ; không bắt đánh giá trải nghiệm chưa có.
- [ ] Kiểm tra cách hiểu và chạy thử đã xác nhận hiển thị trên điện thoại, khả năng tiếp cận và dữ liệu xuất đúng.
- [ ] Quy tắc loại, xử lý trùng, dữ liệu thiếu và phiên bản bảng hỏi được khóa, ghi lại trước khi xem kết quả thuận hay nghịch.
- [ ] Mọi tỷ lệ có tử/mẫu và nhóm phân tích; không nhớ, bỏ trống và không được hỏi được tách biệt.
- [ ] Nếu một nhóm không có dữ liệu, báo chưa ước lượng được; không gán 0%, không điều chỉnh trọng số để che nhóm thiếu.
- [ ] Bản kết luận giữ cách tuyển, giới hạn và giả định cạnh số liệu; không suy đại diện, nhân quả hoặc hiệu quả tính năng từ ý định.
- [ ] Hành động tiếp theo có người phụ trách và bằng chứng cần thêm; trích dẫn đã bỏ thông tin nhận diện không cần thiết, liên hệ tiếp chỉ dùng sự đồng ý phù hợp.

## Kết luận

Một khảo sát hữu ích nối được quyết định sản phẩm với câu hỏi đo lường, đối tượng phù hợp và cách phân tích đã dự kiến. Ba việc cần đi cùng nhau là thiết kế câu hỏi trung tính, hiểu rõ ai có hoặc không có mặt trong mẫu, và giữ đúng giới hạn khi diễn giải.

Kết quả khảo sát tốt không buộc nhóm phải chọn ngay một tính năng. Nó giúp nhóm biết nên tin điều gì, cần kiểm chứng thêm điều gì và bước học tiếp theo nào đáng đầu tư.

## Tài liệu tham khảo

1. [AAPOR — Best Practices for Survey Research](https://aapor.org/standards-and-ethics/best-practices/)
   Tra cứu hướng dẫn của hiệp hội nghiên cứu dư luận về lập kế hoạch, thiết kế mẫu, bảng hỏi, thử trước và báo cáo khảo sát.
2. [AAPOR — Standard Definitions](https://aapor.org/standards-and-ethics/standard-definitions/)
   Tra cứu hệ thống trạng thái trường hợp và định nghĩa tỷ lệ kết quả, đặc biệt khi có phản hồi một phần hoặc chưa biết điều kiện tham gia.
3. [Pew Research Center — Writing Survey Questions](https://www.pewresearch.org/writing-survey-questions/)
   Tra cứu hướng dẫn phương pháp từ tổ chức trực tiếp thực hiện khảo sát về diễn đạt câu hỏi, định dạng đáp án, thứ tự và thử nghiệm bảng hỏi.
