# Định nghĩa chất lượng theo trải nghiệm, độ tin cậy và nhu cầu sử dụng

> **Trọng tâm bài học:** Định nghĩa chất lượng qua kết quả người dùng cần đạt, trải nghiệm thực hiện và độ tin cậy trong bối cảnh sử dụng cụ thể. **Nguyên tắc cốt lõi:** Chuyển mỗi kỳ vọng thành tiêu chí có bằng chứng và điều kiện ra quyết định; không lấy tính năng nhiều hay số trung bình tốt để che việc người dùng làm sai hoặc không làm được công việc quan trọng.

## Mục tiêu học tập

- Phân biệt ba góc nhìn và giải thích vì sao một chỉ số riêng lẻ không đại diện cho toàn bộ chất lượng.
- Chuyển nhu cầu của một nhóm người dùng trong bối cảnh cụ thể thành tiêu chí chất lượng có thể kiểm chứng.
- Chọn chỉ số, mẫu số, cách phân nhóm và ngưỡng chấp nhận phù hợp với hành trình quan trọng.
- Dùng bằng chứng chất lượng để quyết định ưu tiên tính năng, phạm vi ra mắt và việc cần kiểm chứng tiếp.

Một ứng dụng có giao diện đẹp, nhiều tính năng và ít lần bị thoát đột ngột vẫn có thể khiến người dùng bỏ cuộc. Họ không biết thao tác đã thành công hay chưa, không tìm được việc cần làm, hoặc phải nhập lại dữ liệu mỗi khi mạng yếu. Ngược lại, một sản phẩm ít tính năng nhưng giúp đúng nhóm người dùng hoàn thành công việc quan trọng một cách rõ ràng, nhất quán có thể được đánh giá rất cao về chất lượng.

Trong quản lý sản phẩm, cần biến từ “chất lượng” thành một định nghĩa đủ cụ thể để nghiên cứu, thiết kế, phát triển, kiểm thử và ra quyết định. Bài học này dùng ba góc nhìn bổ sung cho nhau: **trải nghiệm thực hiện công việc, độ tin cậy của kết quả và mức phù hợp với nhu cầu sử dụng**.

## 1. Chất lượng bắt đầu từ công việc người dùng cần hoàn thành

### 1.1. Một định nghĩa làm việc

Có thể dùng định nghĩa sau trong nhóm sản phẩm:

> Chất lượng sản phẩm là mức độ sản phẩm giúp đúng nhóm người dùng đạt kết quả có giá trị, trong những điều kiện sử dụng đã xác định, với nỗ lực và rủi ro chấp nhận được, một cách đủ nhất quán.

Định nghĩa này có năm phần cần làm rõ:

| Thành phần | Câu hỏi cần trả lời | Ví dụ với ứng dụng tạo yêu cầu nhập hàng |
|---|---|---|
| Đúng nhóm người dùng | Ai sử dụng và họ có giới hạn gì? | Nhân viên cửa hàng thao tác trên điện thoại, không có người hướng dẫn bên cạnh |
| Kết quả có giá trị | Sau thao tác, việc gì trong đời thực đã tiến triển? | Một yêu cầu đúng mặt hàng, số lượng và cửa hàng được ghi nhận để bộ phận cung ứng xử lý |
| Điều kiện sử dụng | Sản phẩm phải hoạt động trong bối cảnh nào? | Mạng chập chờn, có cuộc gọi ngắt ngang, người dùng chuyển ứng dụng |
| Nỗ lực và rủi ro chấp nhận được | Người dùng phải bỏ ra bao nhiêu công sức, có thể mất gì? | Không nhập lại toàn bộ phiếu; không vô tình tạo hai yêu cầu cho cùng một lần đặt |
| Đủ nhất quán | Kết quả này có lặp lại được không? | Không chỉ thành công trong buổi trình diễn hoặc trên một thiết bị tốt |

“Đủ” không có nghĩa là tùy tiện. Nhóm phải nói được đủ cho ai, cho công việc nào và dựa vào bằng chứng nào. Một công cụ khám phá ý tưởng có thể cho phép người dùng thử lại sau lỗi hiển thị. Một chức năng ghi nhận giao dịch cần chú trọng hơn đến tính đúng đắn và khả năng xác định trạng thái cuối cùng.

### 1.2. Chất lượng không đồng nghĩa với số lượng tính năng

Phạm vi tính năng trả lời “sản phẩm làm được những gì”. Chất lượng trả lời “những việc đó có giải quyết đúng nhu cầu, dễ thực hiện và đáng tin cậy trong thực tế không”. Hai mặt liên quan nhưng không thay thế nhau.

Ví dụ, thêm xuất báo cáo có thể mở rộng phạm vi. Tuy nhiên, nếu công việc ưu tiên của nhân viên là gửi một yêu cầu nhập hàng mà không bị trùng, tính năng báo cáo không bù được việc gửi sai hoặc gửi không rõ kết quả.

Tương tự, chất lượng không thể chỉ được định nghĩa là “không còn lỗi kiểm thử”. Một sản phẩm có thể làm đúng đặc tả nhưng đặc tả lại bỏ sót nhu cầu quan trọng. Ngược lại, một tính năng có ý tưởng đúng vẫn chưa đủ chất lượng nếu thường làm mất dữ liệu.

### 1.3. Phân biệt chất lượng kỳ vọng và chất lượng quan sát được

- **Chất lượng kỳ vọng:** điều nhóm cam kết hoặc giả thuyết người dùng cần, như không mất bản nháp khi bị ngắt ngang.
- **Chất lượng quan sát được:** kết quả thực tế từ thử nghiệm, vận hành và phản hồi, như số bản nháp khôi phục được trong các tình huống đã kiểm tra.

Khoảng cách giữa hai mặt là đầu vào cho quyết định sản phẩm. Không nên đổi cách định nghĩa “thành công” sau khi đã xem số liệu chỉ để báo cáo đạt mục tiêu. Nếu phát hiện định nghĩa cũ sai, cần ghi rõ thay đổi và giữ khả năng so sánh hợp lý.

## 2. Ba góc nhìn cần được xem cùng nhau

### 2.1. Chất lượng trải nghiệm: người dùng thực hiện công việc như thế nào?

Chất lượng trải nghiệm liên quan đến khả năng hiểu, thao tác, nhận phản hồi và phục hồi khi gặp vấn đề. Giao diện đẹp có ích nhưng chỉ là một phần.

Những câu hỏi quan trọng gồm:

- Người dùng có nhận ra nơi bắt đầu và bước tiếp theo không?
- Nhãn, thông báo và trạng thái có dùng ngôn ngữ họ hiểu không?
- Họ có hoàn thành công việc mà không cần người hỗ trợ chỉ dẫn không?
- Sản phẩm có đòi hỏi nhập lại thông tin, ghi nhớ dữ liệu hoặc làm lại thao tác không cần thiết không?
- Khi có lỗi, họ có biết điều gì đã xảy ra, dữ liệu còn không và nên làm gì tiếp không?
- Người dùng có nhu cầu tiếp cận khác nhau có thực hiện được hành trình quan trọng không?

Với ứng dụng nhập hàng, một màn hình chờ không có thông báo có thể khiến người dùng bấm gửi nhiều lần. Đây không chỉ là vấn đề thẩm mỹ: cách phản hồi kém có thể dẫn đến lỗi dữ liệu hoặc tăng số cuộc gọi hỗ trợ.

Trải nghiệm cũng không phải lúc nào càng ít bước càng tốt. Bước xem lại mặt hàng và số lượng trước khi gửi có thể thêm thao tác nhưng giảm sai sót. Cần đánh giá tổng nỗ lực và chất lượng kết quả, thay vì chỉ đếm số lần chạm.

### 2.2. Độ tin cậy: sản phẩm có tạo và giữ đúng kết quả không?

Độ tin cậy là khả năng thực hiện chức năng cần thiết một cách nhất quán trong các điều kiện đã xác định. Từ góc nhìn người dùng, điều này bao gồm:

- Có thể bắt đầu và tiếp tục công việc khi cần.
- Kết quả đúng với ý định đã xác nhận.
- Dữ liệu không biến mất hoặc thay đổi sai sau khi sản phẩm báo hoàn tất.
- Sự cố không khiến trạng thái trở nên không thể xác định.
- Sau gián đoạn, người dùng có đường phục hồi phù hợp.

Một dịch vụ trả lời yêu cầu thành công về mặt kỹ thuật vẫn có thể ghi sai số lượng. Một ứng dụng không bị thoát đột ngột vẫn có thể bỏ mất phiếu vừa gửi. Vì vậy, các chỉ số như thời gian hệ thống hoạt động hoặc tỷ lệ không gặp sự cố ứng dụng chưa đủ chứng minh hành trình đáng tin cậy.

Cần phân biệt:

| Khái niệm | Điều được xem xét | Điều chưa thể kết luận riêng từ nó |
|---|---|---|
| Tính sẵn sàng | Người dùng có tiếp cận được chức năng khi cần không? | Kết quả tạo ra có đúng hay không |
| Tính đúng đắn và toàn vẹn | Dữ liệu, quy tắc và kết quả có đúng, đầy đủ không? | Người dùng có hiểu cách thao tác hay không |
| Khả năng phục hồi | Sau gián đoạn, trạng thái và công việc có được khôi phục phù hợp không? | Sản phẩm có đáp ứng đúng nhu cầu ban đầu hay không |
| Tính nhất quán | Cùng một ý định và điều kiện có dẫn đến kết quả có thể dự đoán không? | Trải nghiệm có nhanh, dễ học hoặc dễ tiếp cận không |

Với thao tác gửi phiếu, có ba trạng thái cần được diễn đạt trung thực: **đã lưu nháp trên thiết bị**, **đang chờ xác nhận** và **đã được hệ thống ghi nhận**. Nếu sản phẩm chưa hỗ trợ lưu nháp khi mất mạng, nhóm không được xem đó là khả năng đã có. Khi đã có lưu nháp, cũng không được gọi bản nháp là yêu cầu đã gửi thành công.

### 2.3. Phù hợp với nhu cầu sử dụng: sản phẩm có giải quyết đúng việc không?

Góc nhìn này kiểm tra điều cơ bản hơn khả năng sử dụng: người dùng có đạt kết quả thực sự cần không?

Một nhân viên có thể tạo yêu cầu rất nhanh, nhưng nếu người quản lý vẫn phải gọi điện xác nhận từng phiếu vì không biết trạng thái xử lý, nhu cầu phối hợp chưa được giải quyết đầy đủ. Một công cụ tối ưu cho đặt nhiều mặt hàng theo danh mục có thể rất phù hợp với cửa hàng lớn nhưng gây nặng nề cho cửa hàng chỉ đặt lại vài món quen thuộc.

Để hiểu mức phù hợp, cần tìm hiểu:

1. Công việc nào người dùng đang cố hoàn thành?
2. Vì sao công việc đó quan trọng ở thời điểm sử dụng?
3. Họ đang dùng giải pháp thay thế nào, kể cả giấy, điện thoại hoặc bảng tính?
4. Họ đánh đổi điều gì để chấp nhận chuyển sang sản phẩm?
5. Kết quả nào khiến họ xem công việc là hoàn tất trong thực tế?

Một phát biểu nhu cầu hữu ích có cấu trúc:

> Khi **[bối cảnh]**, **[nhóm người dùng]** cần **[tiến triển mong muốn]**, để **[giá trị hoặc kết quả]**.

Ví dụ:

> Khi kiểm tra hàng sắp hết và đường truyền không ổn định, nhân viên cửa hàng cần giữ lại nội dung yêu cầu và biết chắc phiếu nào đã được ghi nhận, để bổ sung hàng mà không bỏ sót hoặc đặt trùng.

Phát biểu này chưa ép nhóm phải xây một giải pháp cụ thể. Nó tạo cơ sở để so sánh các giải pháp và xác định những đặc tính chất lượng không được bỏ qua.

### 2.4. Không lấy điểm mạnh của một mặt để che điểm yếu nghiêm trọng của mặt khác

| Tình huống | Đánh giá chưa đầy đủ | Cách nhìn đầy đủ hơn |
|---|---|---|
| Thao tác nhanh nhưng hay tạo phiếu trùng | “Trải nghiệm rất tốt vì thời gian hoàn thành thấp” | Nhanh chưa đủ nếu kết quả sai và phải sửa lại |
| Dữ liệu chính xác nhưng người mới không biết gửi ở đâu | “Hệ thống không có lỗi nên chất lượng tốt” | Khả năng sử dụng đang cản trở giá trị |
| Dễ dùng, hoạt động ổn nhưng không hỗ trợ công việc cần nhất | “Khảo sát giao diện rất tích cực” | Cần kiểm chứng lại nhu cầu và phạm vi giải pháp |
| Nhu cầu đúng, hành trình chính tốt nhưng không dùng được với trình đọc màn hình | “Đa số người thử đều thành công” | Kết quả trung bình đang che một nhóm người dùng bị loại khỏi hành trình |

Ba góc nhìn là một khung để phát hiện thiếu sót, không phải công thức lấy ba điểm số rồi tính trung bình.

## 3. Chọn bối cảnh trước khi chọn tiêu chuẩn chất lượng

### 3.1. Một tiêu chuẩn chung có thể bỏ sót khác biệt quan trọng

Không phải mọi nhóm người dùng đều có cùng điều kiện, kỳ vọng và hậu quả khi gặp lỗi. Trước khi đặt ngưỡng, hãy mô tả ít nhất:

- **Nhóm người dùng:** người mới hay người quen việc, vai trò và nhu cầu tiếp cận.
- **Công việc:** việc trọng yếu hay việc phụ, tần suất và độ phức tạp.
- **Thiết bị và môi trường:** kích thước màn hình, chất lượng kết nối, tình huống bị gián đoạn.
- **Hậu quả thất bại:** phải thử lại, mất công nhập liệu, sai quyết định hay phát sinh chi phí.
- **Ranh giới hỗ trợ:** điều kiện nào được hỗ trợ, điều kiện nào có hạn chế và sản phẩm thông báo ra sao.

Ví dụ về bản đồ bối cảnh:

| Bối cảnh | Điều người dùng cần | Tiêu chí đáng chú ý |
|---|---|---|
| Người mới tạo phiếu đầu tiên | Hiểu quy trình mà không cần huấn luyện trực tiếp | Hoàn thành độc lập, hiểu trạng thái sau khi gửi |
| Người dùng quen đặt lại nhiều lần | Thao tác lặp lại ít tốn công nhưng vẫn chính xác | Thời gian hoàn thành, tỷ lệ sửa sai, xác nhận nội dung |
| Mạng chập chờn | Không mất nội dung và không tạo trùng khi thử lại | Khôi phục bản nháp, xác định trạng thái cuối, số phiếu trùng |
| Bị ngắt ngang rồi quay lại | Tiếp tục được công việc | Nội dung được giữ đúng, điểm tiếp tục rõ ràng |
| Dùng trình đọc màn hình | Truy cập được thông tin và hoàn tất thao tác | Nhãn có nghĩa, thứ tự thao tác hợp lý, lỗi được thông báo có thể nhận biết |

Không cần đưa mọi trường hợp có thể tưởng tượng vào lần phát hành đầu. Tuy nhiên, việc loại một điều kiện khỏi phạm vi phải dựa trên người dùng mục tiêu và mức độ ảnh hưởng, không phải để làm đẹp số liệu. Các điều kiện bất lợi phổ biến trong nhóm mục tiêu cần được coi là đầu vào thiết kế.

### 3.2. Kỳ vọng đến từ nhiều nguồn

Có thể dùng phỏng vấn, quan sát công việc, kiểm thử khả năng sử dụng, dữ liệu hành vi, phản hồi hỗ trợ và phân tích sự cố để hiểu chất lượng mong đợi. Mỗi nguồn có giới hạn:

- Người dùng nói “muốn nhanh hơn” chưa cho biết bước nào đang chậm hoặc thời gian nào là chấp nhận được.
- Dữ liệu cho thấy bỏ dở chưa giải thích nguyên nhân: thiếu nhu cầu, khó thao tác hay lỗi kỹ thuật.
- Một phản ánh nghiêm trọng đáng điều tra nhưng chưa phản ánh được tần suất trong toàn bộ người dùng.
- Việc đối thủ có một tính năng chưa chứng minh nhóm người dùng mục tiêu cần tính năng đó.

Khi chưa có bằng chứng, hãy ghi tiêu chí là **giả thuyết cần kiểm chứng**, kèm cách và thời điểm kiểm chứng. Không trình bày ngưỡng do nhóm tự chọn như một quy luật chung của thị trường.

## 4. Chuyển nhu cầu thành tiêu chí chất lượng kiểm chứng được

### 4.1. Chuỗi liên kết từ nhu cầu đến quyết định

Một tiêu chí tốt giữ được mối liên hệ sau:

```mermaid
flowchart TD
    A["Nhóm người dùng, bối cảnh và kết quả cần đạt"] --> B["Xác định điều phải đúng để công việc có giá trị"]
    B --> C["Viết tiêu chí chất lượng và điều kiện đánh giá"]
    C --> D["Thu bằng chứng theo chỉ số, mẫu số và nhóm phụ"]
    D --> E{"Đủ bằng chứng và đạt điều kiện chấp nhận?"}
    E -- "Chưa" --> F["Sửa giải pháp, thu hẹp hoặc kiểm chứng thêm"]
    F --> C
    E -- "Đạt" --> G["Ra mắt trong phạm vi đã kiểm chứng"]
    G --> H["Theo dõi kết quả thực tế và tín hiệu bất lợi"]
    H --> A
```

Ví dụ:

| Nhu cầu | Tiêu chí cụ thể | Cách kiểm chứng |
|---|---|---|
| Biết yêu cầu đã được tiếp nhận | Chỉ hiển thị trạng thái đã ghi nhận khi có mã phiếu và dữ liệu đã lưu đúng | Đối chiếu trạng thái hiển thị với bản ghi thực tế trong các tình huống kiểm tra |
| Không mất công khi bị ngắt ngang | Các trường đã lưu nháp khôi phục đúng khi quay lại theo điều kiện được hỗ trợ | Chạy các tình huống gián đoạn và kiểm tra lại nội dung |
| Không đặt trùng vì thử lại | Một ý định gửi hợp lệ chỉ tạo một phiếu, kể cả khi có nhiều lần thử gửi | Theo dõi mã định danh của ý định gửi, đối chiếu số phiếu thực tạo |
| Người mới tự hoàn thành | Người dùng phù hợp mẫu tuyển hoàn tất nhiệm vụ mà không được chỉ dẫn thao tác | Quan sát kiểm thử nhiệm vụ, ghi nguyên nhân cần trợ giúp |
| Hiểu lỗi và biết cách tiếp tục | Thông báo nêu trạng thái dữ liệu và hành động khắc phục phù hợp | Quan sát người dùng giải thích trạng thái và thực hiện bước tiếp theo |

Các tiêu chí này không quy định trước kiến trúc kỹ thuật. Nhóm kỹ thuật đề xuất cách bảo đảm kết quả; nhóm sản phẩm và thiết kế làm rõ kết quả nào quan trọng và trạng thái nào người dùng cần hiểu.

### 4.2. Một mẫu yêu cầu chất lượng gọn

```text
Hành trình / khả năng:
Nhóm người dùng và điều kiện hỗ trợ:
Kết quả cần bảo đảm:
Điều không được xảy ra:
Chỉ số hoặc phép kiểm tra:
Quy tắc tính và nguồn bằng chứng:
Ngưỡng / điều kiện chấp nhận:
Thời gian hoặc quy mô quan sát:
Nhóm phụ cần xem riêng:
Hành động khi không đạt:
Người chịu trách nhiệm theo dõi:
```

Không phải tiêu chí nào cũng cần tỷ lệ phần trăm. “Không hiển thị đã gửi thành công khi thực tế mới lưu trên thiết bị” có thể được kiểm tra bằng các kịch bản trạng thái. “Phần lớn người dùng mới hoàn thành nhanh” lại cần định nghĩa mẫu tuyển, nhiệm vụ, thời gian và cách ghi nhận thành công.

### 4.3. Tiêu chí chấp nhận và quan sát sau phát hành bổ sung cho nhau

Tiêu chí chấp nhận của một thay đổi giúp nhóm kiểm tra các tình huống đã biết trước khi phát hành. Chẳng hạn:

```text
Cho trước: Người dùng đã nhập phiếu hợp lệ và lần gửi đầu chưa có kết quả xác nhận.
Khi: Người dùng thử gửi lại cùng ý định tạo phiếu.
Thì: Sản phẩm không tạo thêm một phiếu thứ hai cho ý định đó;
      trạng thái hiển thị phản ánh đúng kết quả đã được xác định;
      nội dung không bị xóa khi chưa biết kết quả cuối cùng.
```

Tình huống này cần được kiểm tra cùng những trường hợp liên quan như mất kết nối, phản hồi đến muộn và đóng rồi mở lại ứng dụng. Tuy vậy, vượt qua bộ kiểm thử không chứng minh mọi người dùng ngoài thực tế đều có kết quả tốt. Sau phát hành vẫn cần quan sát các chỉ số và phản hồi theo bối cảnh.

### 4.4. Phân tầng yêu cầu để xử lý đánh đổi

Một cách thực dụng là chia yêu cầu thành ba tầng:

1. **Điều kiện nền tảng phải đạt:** bảo vệ tính đúng đắn, dữ liệu và khả năng thực hiện công việc cốt lõi. Vi phạm có thể buộc nhóm dừng mở rộng hoặc xử lý ngay.
2. **Mức mục tiêu vận hành:** mức trải nghiệm và độ tin cậy mà nhóm muốn duy trì cho hành trình, trong phạm vi và giai đoạn đã định.
3. **Cải tiến tạo khác biệt:** tiện ích, cá nhân hóa hoặc độ trau chuốt giúp người dùng thích sản phẩm hơn sau khi nền tảng đã đáp ứng.

Ví dụ, bảo đảm không tạo phiếu trùng có thể là điều kiện nền tảng. Rút ngắn thời gian tạo phiếu là mục tiêu cải thiện. Thêm hiệu ứng chuyển cảnh là cải tiến có giá trị thấp hơn nếu không giúp công việc chính.

Một điều kiện “không được có lỗi dữ liệu” là quy tắc ra quyết định, không phải bằng chứng rằng rủi ro bằng không. Nhóm vẫn phải nêu phạm vi kiểm tra, giới hạn quan sát và cách phát hiện, khắc phục khi có sự cố.

## 5. Đo chất lượng mà không để chỉ số đánh lừa

### 5.1. Bắt đầu từ đơn vị công việc, tử số và mẫu số

Một tỷ lệ chỉ có ý nghĩa khi biết đơn vị đang đếm. Với hành trình gửi phiếu, có thể đếm người dùng, phiên thao tác, ý định tạo phiếu hoặc từng lần gọi mạng. Những đơn vị này không tương đương.

Giả sử một người dùng bấm gửi rồi thử lại hai lần cho cùng một phiếu. Nếu đo độ tin cậy của kết quả công việc, đây có thể là **một ý định tạo phiếu với ba lần thử**, không phải ba công việc độc lập. Đếm từng lần thử có thể làm sai cách hiểu về thành công và số lỗi.

Ví dụ về định nghĩa chỉ số:

```text
Tỷ lệ hoàn tất đúng và kịp thời =
  Số ý định tạo phiếu hợp lệ có đúng một phiếu đúng nội dung
  và người dùng nhận được xác nhận trong thời hạn quy định
  / Tổng số ý định tạo phiếu hợp lệ trong phạm vi đo
```

Nhóm cần định nghĩa tiếp: “hợp lệ” là gì, bắt đầu tính thời gian khi nào, kiểm tra đúng nội dung ở đâu, xử lý trường hợp chưa xác định kết quả ra sao. Không được tự loại những lần không có xác nhận hoặc không có dữ liệu theo dõi khỏi mẫu số rồi xem phần còn lại là toàn bộ kết quả.

### 5.2. Dùng một bộ tín hiệu nhỏ nhưng cân bằng

| Góc nhìn | Chỉ số hoặc bằng chứng phù hợp | Lưu ý diễn giải |
|---|---|---|
| Phù hợp nhu cầu | Quan sát hoàn thành công việc thực tế; lý do dùng hoặc bỏ dùng; mức giảm công việc thủ công | Tần suất mở ứng dụng cao có thể do phải thử lại nhiều lần |
| Trải nghiệm | Hoàn thành nhiệm vụ không trợ giúp; thời gian hoàn thành; số lỗi thao tác; mức hiểu trạng thái | Thời gian ngắn chỉ tốt khi kết quả đúng và không bị đánh đổi bằng bỏ sót |
| Độ tin cậy | Hoàn tất đúng theo ý định; lỗi dữ liệu; phiếu trùng; phục hồi sau gián đoạn | Hệ thống còn truy cập được không đồng nghĩa dữ liệu luôn đúng |
| Hệ quả kinh doanh | Tiếp tục sử dụng, chi phí hỗ trợ, tỷ lệ xử lý công việc thành công | Có nhiều yếu tố khác tác động, không thể quy mọi thay đổi cho chất lượng |

Một bộ tín hiệu tối thiểu có thể gồm một chỉ số kết quả công việc, một chỉ số trải nghiệm, một chỉ số độ tin cậy và một vài điều kiện bảo vệ. Mục đích là đưa ra quyết định, không phải xây bảng điều khiển thật lớn.

### 5.3. Nhìn phân bố và nhóm phụ, không chỉ trung bình

Trung bình thời gian hoàn thành có thể tốt trong khi một nhóm đáng kể chờ rất lâu. Có thể xem trung vị cùng các phân vị cao, chẳng hạn p95 là mức mà ít nhất khoảng 95% quan sát không vượt quá theo cách tính đã chọn. Cần thống nhất cách tính, kích thước mẫu và điều kiện đo; p95 trên mẫu nhỏ dễ dao động.

Bên cạnh số tổng, hãy phân nhóm khi có lý do liên quan đến hành trình:

- Người mới và người đã quen.
- Điều kiện kết nối bình thường và không ổn định.
- Thiết bị hoặc phiên bản được hỗ trợ.
- Hành trình có hoặc không có gián đoạn.
- Cách tiếp cận giao diện có ảnh hưởng đến khả năng hoàn thành nhiệm vụ.

Không thu thập thêm dữ liệu cá nhân chỉ vì có thể. Dùng lượng thông tin cần thiết để hiểu chất lượng, kiểm soát quyền truy cập và không đưa nội dung nhạy cảm của người dùng vào dữ liệu phân tích không cần thiết.

### 5.4. Xác định thời gian quan sát và độ chắc chắn

“Đạt 99%” chưa đủ nếu không biết mẫu gồm bao nhiêu quan sát và diễn ra trong điều kiện nào. Mười lần thử thành công không chứng minh xác suất lỗi bằng không. Một bản thử nghiệm ít người dùng cũng có thể chưa bộc lộ vấn đề tải cao hoặc hành trình hiếm.

Cần nêu rõ:

- Cửa sổ quan sát và lượng dữ liệu.
- Cách tuyển người hoặc lấy mẫu.
- Điều kiện có trong mẫu và điều kiện chưa được kiểm tra.
- Trường hợp thiếu dữ liệu hoặc chưa xác định được kết quả.
- Mức độ kết luận mà bằng chứng hiện có cho phép.

Có thể đặt mục tiêu mức dịch vụ nội bộ, thường gọi là SLO, cho một chỉ số vận hành đã định nghĩa. Đây là mục tiêu để nhóm ra quyết định; không tự động trở thành cam kết hợp đồng với khách hàng. Không gắn nhãn SLO cho một con số rồi bỏ qua ranh giới đo lường và hành động khi không đạt.

## 6. Dùng định nghĩa chất lượng để quản lý sản phẩm

### 6.1. Chất lượng cần xuất hiện từ giai đoạn xác định vấn đề

Nếu chỉ hỏi về chất lượng sau khi xây xong, nhóm có thể sửa giao diện trong khi vấn đề thật là chọn sai công việc cần giải quyết. Hãy đưa ba góc nhìn vào các bước làm sản phẩm:

| Thời điểm | Việc cần làm rõ | Đầu ra hữu ích |
|---|---|---|
| Tìm hiểu vấn đề | Người dùng cần kết quả nào, đang gặp khó ở đâu? | Nhóm mục tiêu, công việc, bối cảnh, giả thuyết giá trị |
| Chọn giải pháp | Giải pháp có giúp đạt kết quả với nỗ lực hợp lý không? | Luồng chính, tình huống gián đoạn, bằng chứng thử nghiệm |
| Lập kế hoạch | Điều gì bắt buộc đạt và điều gì có thể làm sau? | Tiêu chí chất lượng, ưu tiên, ranh giới phạm vi |
| Phát triển và kiểm tra | Các điều kiện quan trọng đã được kiểm chứng chưa? | Kết quả kiểm tra, điểm chưa chắc chắn, khả năng quan sát |
| Ra mắt | Bằng chứng đủ cho nhóm và phạm vi dự kiến chưa? | Quyết định phạm vi phát hành, điều kiện dừng hoặc thu hẹp |
| Theo dõi | Giá trị và chất lượng thực tế có như kỳ vọng không? | Điều chỉnh ưu tiên, mục tiêu và giả thuyết tiếp theo |

### 6.2. Đánh đổi phạm vi thay vì âm thầm hạ nền tảng chất lượng

Khi thời gian có hạn, nhóm có thể giảm số tình huống nâng cao, loại tính năng phụ hoặc ra mắt với nhóm người dùng nhỏ hơn phù hợp với phạm vi đã kiểm chứng. Không nên giữ nguyên thông điệp hứa hẹn nhưng âm thầm chấp nhận mất dữ liệu hoặc trạng thái gây hiểu nhầm.

Ví dụ, nhóm có thể chưa làm chức năng gợi ý mặt hàng trong đợt đầu để tập trung vào xác nhận phiếu và thử lại an toàn. Nếu chưa hỗ trợ tạo phiếu khi mất mạng, phải thể hiện giới hạn đó rõ ràng. Nếu nhu cầu dùng khi mạng yếu là thiết yếu với nhóm mục tiêu, chỉ ghi chú hạn chế chưa đủ: cần giải quyết hoặc điều chỉnh nhóm, phạm vi ra mắt trên cơ sở bằng chứng.

Thứ tự ưu tiên nên xét đồng thời:

- Mức cản trở kết quả cốt lõi.
- Mức ảnh hưởng và khả năng phục hồi khi thất bại.
- Tần suất và nhóm người bị ảnh hưởng.
- Độ chắc chắn của bằng chứng.
- Công sức khắc phục và cơ hội giảm rủi ro.

Một lỗi hiếm nhưng làm sai dữ liệu quan trọng có thể cần xử lý trước một bất tiện phổ biến. Ngược lại, không phải mọi khác biệt hình ảnh nhỏ đều cần chặn phát hành. Nhóm cần nêu lý do, không chỉ gắn tất cả vào nhãn “lỗi chất lượng”.

### 6.3. Phân công trách nhiệm nhưng giữ kết quả chung

- **Quản lý sản phẩm:** làm rõ nhu cầu, nhóm mục tiêu, ưu tiên và tiêu chí ra quyết định.
- **Thiết kế:** làm rõ hành trình, khả năng hiểu, tiếp cận và phục hồi từ góc nhìn người dùng.
- **Kỹ thuật:** đề xuất và thực hiện cách bảo đảm hành vi, dữ liệu, độ tin cậy và khả năng quan sát.
- **Kiểm thử:** xây cách kiểm chứng, tìm điều kiện gây thất bại và mô tả giới hạn bằng chứng.
- **Hỗ trợ và vận hành:** đưa tình huống thực tế, tác động và nhu cầu xử lý sự cố vào vòng phản hồi.

Quy mô nhóm có thể khiến một người đảm nhiệm nhiều vai trò. Dù tổ chức thế nào, không nên xem chất lượng là trách nhiệm riêng của người kiểm thử ở cuối quy trình.

## 7. Sản phẩm mẫu: bản đánh giá chất lượng PhiếuNhập

### 7.1. Bối cảnh và dữ kiện đầu vào

Toàn bộ tên sản phẩm, số liệu và ngưỡng trong tình huống sau là **giả lập phục vụ học tập**, không phải chuẩn áp dụng cho mọi sản phẩm.

Sản phẩm **PhiếuNhập** giúp nhân viên cửa hàng tạo yêu cầu nhập hàng trên điện thoại. Nhóm mục tiêu có cả nhân viên mới, thường gặp mạng không ổn định. Nhu cầu trọng tâm là tạo đúng một phiếu đúng nội dung và biết chắc kết quả, không phải nhập lại khi gián đoạn.

Trước đợt thử nghiệm, nhóm thống nhất:

- Trong phạm vi thử nghiệm, mục tiêu có ít nhất **99,5% ý định tạo phiếu hợp lệ** hoàn tất đúng và được xác nhận trong **30 giây** kể từ lần nhấn gửi đầu tiên.
- Chưa mở rộng nếu còn lỗi đã xác nhận làm tạo phiếu trùng hoặc sai dữ liệu mà chưa có biện pháp khắc phục được kiểm chứng.
- Kiểm thử người mới nhằm kiểm chứng giả thuyết ít nhất **90% người tham gia** hoàn thành nhiệm vụ độc lập trong mẫu thử nghiệm. Mẫu nhỏ chỉ cho tín hiệu ban đầu, không được coi là ước lượng chắc chắn cho toàn bộ người dùng.

Kết quả vận hành thử trong một cửa sổ quan sát:

| Kết quả cuối của ý định tạo phiếu | Số ý định |
|---|---:|
| Đúng một phiếu, đúng nội dung, có xác nhận trong 30 giây | 1.980 |
| Đúng một phiếu, đúng nội dung, nhưng xác nhận muộn hơn 30 giây | 12 |
| Tạo phiếu trùng cho cùng ý định | 5 |
| Chỉ tạo một phiếu nhưng sai nội dung đã xác nhận | 3 |
| **Tổng** | **2.000** |

Các nhóm kết quả trên loại trừ nhau. Đây là 2.000 ý định hợp lệ khác nhau, đã gộp những lần thử lại của cùng một ý định. Tất cả đều có đủ dữ liệu để phân loại kết quả.

Thông tin bổ sung:

- Cả 20 ý định không đạt tiêu chí đúng và kịp thời đều thuộc nhóm mạng không ổn định. Nhóm này có tổng cộng 200 ý định, bao gồm các kết quả nêu trên; không phải một mẫu bổ sung.
- Nhóm còn lại có 1.800 ý định và đều đạt tiêu chí đúng và kịp thời.
- Trong một kiểm thử khả năng sử dụng riêng với 20 người mới, 16 người hoàn thành nhiệm vụ không cần trợ giúp. Bốn người còn lại tưởng trạng thái “đang xử lý” là đã gửi xong và dừng quá sớm.
- Một bên liên quan đề nghị thêm tính năng gợi ý mặt hàng vì cho rằng giao diện hiện tại “chưa có cảm giác cao cấp”.

### 7.2. Quy trình đánh giá từ dữ liệu đến quyết định

1. Tính tỷ lệ hoàn tất đúng và kịp thời của toàn bộ mẫu và của nhóm mạng không ổn định. Tính tỷ lệ hoàn thành không trợ giúp của mẫu người mới.
2. Dùng ba góc nhìn để chỉ ra vấn đề chất lượng. Phân biệt bằng chứng đã có với điều chưa biết.
3. Đề xuất quyết định về mở rộng và ưu tiên, gắn với tiêu chí đã thống nhất.
4. Viết hai tiêu chí chất lượng cụ thể cho vòng tiếp theo và nêu cách kiểm chứng.
5. Giải thích vì sao không nên gộp hai mẫu hoặc lấy điểm trung bình của các tỷ lệ để kết luận sản phẩm “đạt chất lượng”.

### 7.3. Bản phân tích hoàn chỉnh

**Tính toán**

- Toàn bộ mẫu vận hành: `1.980 / 2.000 × 100% = 99%`, thấp hơn mục tiêu 99,5%.
- Nhóm mạng không ổn định: có `200 − 20 = 180` ý định đạt; tỷ lệ là `180 / 200 × 100% = 90%`.
- Nhóm còn lại đạt `1.800 / 1.800 × 100% = 100%` trong mẫu đã quan sát.
- Mẫu người mới: `16 / 20 × 100% = 80%`, chưa đạt giả thuyết 90% trong mẫu thử nghiệm.
- Phiếu trùng chiếm `5 / 2.000 = 0,25%`; sai nội dung chiếm `3 / 2.000 = 0,15%`. Tỷ lệ nhỏ không loại bỏ điều kiện chặn mở rộng đã thống nhất.

**Phân tích theo ba góc nhìn**

- **Trải nghiệm:** người mới hiểu sai trạng thái, nên kết quả chỉ “đang xử lý” nhưng họ đã dừng. Cần quan sát lại câu chữ, phản hồi và cách khôi phục hành trình, không chỉ sửa màu nút.
- **Độ tin cậy:** có phiếu trùng, sai nội dung và xác nhận muộn. Cần điều tra nguyên nhân của từng loại. Việc lỗi tập trung ở mạng không ổn định là tín hiệu theo bối cảnh, chưa tự chứng minh nguyên nhân kỹ thuật cụ thể.
- **Phù hợp nhu cầu:** dữ kiện cho thấy nhu cầu biết chắc kết quả và không đặt trùng chưa được đáp ứng đủ tốt trong một bối cảnh quan trọng. Chưa có đủ bằng chứng để kết luận gợi ý mặt hàng sẽ giải quyết vấn đề chính hoặc giúp sản phẩm phù hợp nhu cầu hơn.

**Quyết định hợp lý với dữ kiện đã cho**

Chưa mở rộng phạm vi theo kế hoạch. Nhóm vừa không đạt mục tiêu vận hành, vừa vi phạm điều kiện về phiếu trùng và sai nội dung. Ưu tiên điều tra, ngăn tái diễn các lỗi này, làm rõ trạng thái và thử lại an toàn trước tính năng gợi ý mặt hàng. Quyết định có tiếp tục thử nghiệm hạn chế hay tạm dừng một luồng cần thêm đánh giá tác động và khả năng bảo vệ người dùng hiện tại; không được suy ra rằng cứ chưa mở rộng là có thể tiếp tục mọi hoạt động như cũ.

**Hai tiêu chí có thể đề xuất**

1. Với cùng một ý định tạo phiếu hợp lệ, kể cả khi thử gửi lại sau mất kết nối hoặc phản hồi đến muộn, chỉ một phiếu đúng nội dung được ghi nhận. Kiểm chứng bằng các tình huống gián đoạn có đối chiếu dữ liệu, sau đó theo dõi riêng số ý định bị trùng hoặc sai trong thử nghiệm có kiểm soát. Giữ điều kiện chặn mở rộng khi còn lỗi đã xác nhận chưa được khắc phục và kiểm chứng.
2. Trạng thái chờ không được diễn đạt như đã hoàn tất; người dùng mới cần xác định đúng phiếu đang chờ hay đã được ghi nhận và biết bước tiếp theo. Kiểm chứng bằng nhiệm vụ có tình huống chờ xác nhận, không gợi ý thao tác; ghi riêng tỷ lệ hoàn thành, mức hiểu trạng thái và loại trợ giúp cần thiết. Cỡ mẫu và ngưỡng cho vòng tiếp theo phải được thống nhất trước khi thử, dựa trên mức chắc chắn cần cho quyết định.

Sau sửa đổi, cần kiểm tra lại cả mục tiêu 99,5% trong cửa sổ quan sát đã định và nhóm mạng không ổn định. Không dùng kết quả tốt của 1.800 ý định còn lại để che nhóm cần hỗ trợ nhiều nhất.

**Vì sao không gộp các tỷ lệ?**

Mẫu 2.000 đo kết quả của ý định tạo phiếu; mẫu 20 đo khả năng người mới hoàn thành nhiệm vụ trong một kiểm thử khác. Đơn vị, điều kiện và câu hỏi khác nhau nên không được cộng tử số, mẫu số hoặc lấy trung bình để tạo một “điểm chất lượng” chung. Cũng không thể nhân hai tỷ lệ để suy ra xác suất thành công từ đầu đến cuối khi chưa có thiết kế đo lường phù hợp và các điều kiện thống kê cần thiết.

### 7.4. Đầu ra dùng được: thẻ quyết định chất lượng

Bản phân tích được chốt thành một thẻ để nhóm sản phẩm, thiết kế, kỹ thuật và kiểm thử cùng sử dụng. Đây là **đề xuất thiết kế cho vòng tiếp theo**, không phải khả năng đã được xác nhận của sản phẩm hiện tại.

| Trường | Nội dung đã điền cho PhiếuNhập |
|---|---|
| Công việc và phạm vi | Nhân viên cửa hàng, gồm người mới và người gặp mạng không ổn định, tạo yêu cầu đúng mặt hàng, số lượng, cửa hàng và xác định được kết quả |
| Điều kiện nền tảng | Một ý định chỉ tạo một phiếu đúng; không hiển thị đã ghi nhận khi mới lưu nháp hoặc chưa xác minh; không xóa nội dung chưa được bảo vệ |
| Thước đo vận hành | Ý định có đúng một phiếu đúng nội dung và được xác nhận trong 30 giây / toàn bộ ý định hợp lệ; gộp thử lại theo cùng ý định, không bỏ ý định chưa rõ kết quả |
| Mục tiêu và bằng chứng hiện tại | Mục tiêu 99,5%; quan sát 1.980/2.000 = 99%; riêng mạng không ổn định 180/200 = 90%; bằng chứng hiện có chưa đạt |
| Thước đo trải nghiệm | Số người mới hoàn thành độc lập / số người tham gia đúng mẫu tuyển; ghi riêng người hiểu sai trạng thái; hiện tại 16/20 = 80%, dưới giả thuyết 90% |
| Kiểm chứng tiếp | Kiểm thử mất mạng, thử lại, phản hồi muộn, đóng/mở ứng dụng và trình đọc màn hình; đối chiếu phiếu thực với nội dung đã xác nhận; quan sát người mới giải thích trạng thái |
| Giới hạn bằng chứng | Chưa biết nguyên nhân kỹ thuật; mẫu 20 chưa đủ kết luận về toàn bộ người mới; chưa có bằng chứng gợi ý mặt hàng giải quyết trở ngại chính |
| Quyết định hiện tại | Chưa mở rộng; ưu tiên tính đúng đắn, chống trùng và trạng thái dễ hiểu; đánh giá bảo vệ người dùng trước khi quyết định tiếp tục thử hạn chế |
| Trách nhiệm và vòng đánh giá lại | PM giữ quyết định phạm vi; kỹ thuật điều tra và cung cấp bằng chứng khắc phục; thiết kế cùng kiểm thử kiểm chứng trạng thái. Trước vòng thử mới, thống nhất cửa sổ quan sát, quy mô và phân nhóm; chỉ đánh giá lại sau khi có đủ bằng chứng theo kế hoạch đó |

Ba tiêu chí chấp nhận cụ thể của đề xuất:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) và cách xác minh |
|---|---|---|---|
| PN-Q1 | Phiếu hợp lệ đã gửi, chưa nhận xác nhận | Người dùng thử lại cùng ý định sau gián đoạn | Chỉ một phiếu đúng được ghi nhận; đối chiếu ý định với bản ghi thực, không chỉ dựa vào thông báo trên màn hình |
| PN-Q2 | Nội dung đã được lưu nháp theo phạm vi hỗ trợ | Ứng dụng bị ngắt rồi mở lại | Khôi phục đúng nội dung đã lưu; hiển thị rõ là nháp, chưa gọi là đã gửi; kiểm tra cả giá trị trường lẫn trạng thái |
| PN-Q3 | Hệ thống đã ghi nhận một phiếu nhưng xác nhận về muộn | Người dùng quay lại kiểm tra | Hiển thị đúng phiếu đã ghi nhận khi xác minh được; không tạo ý định mới chỉ vì hết thời gian chờ; đối chiếu mã phiếu, nội dung và thời điểm xác nhận |

### 7.5. Vì sao thiết kế đánh giá như vậy?

1. **Đơn vị đo là ý định, không phải lần thử gửi:** ba lần bấm cho cùng một yêu cầu vẫn là một công việc. Cách này tránh báo cáo đẹp do đếm sai và làm lộ phiếu trùng.
2. **Tách điều kiện nền tảng khỏi mục tiêu tỷ lệ:** dù tỷ lệ tổng có vượt 99,5%, một lỗi sai dữ liệu đã xác nhận nhưng chưa khắc phục vẫn chặn mở rộng theo quy tắc đã thống nhất. Không dùng thành công ở nơi khác để bù cho lỗi đó.
3. **Giữ riêng bối cảnh mạng và mẫu người mới:** 90% ở mạng không ổn định cho thấy một nhóm quan trọng đang gặp khó; 80% trong kiểm thử người mới trả lời câu hỏi trải nghiệm khác. Gộp hai nguồn sẽ làm mất cả ý nghĩa lẫn hướng xử lý.
4. **Gắn kết quả với quyết định và chủ sở hữu:** thẻ không dừng ở nhận xét chất lượng kém mà nêu sửa gì trước, ai cung cấp bằng chứng và khi nào mới đánh giá lại. Chưa đủ dữ liệu thì ghi là chưa biết, không tự điền một kết luận thuận lợi.

### 7.6. Nhánh ngoại lệ: hết thời gian chờ nhưng chưa rõ kết quả

Nếu hết 30 giây mà không nhận xác nhận, **không tự suy ra hệ thống chưa tạo phiếu**. Với chỉ số đúng và kịp thời, ý định này chưa đạt yêu cầu xác nhận đúng hạn; với điều tra dữ liệu, kết quả cuối vẫn phải được theo dõi riêng đến khi xác minh. Giữ nguyên ý định cũ khi kiểm tra/thử lại và thông báo đang xác minh, không hứa đã gửi hoặc yêu cầu tạo một phiếu mới ngay. Nếu chưa hỗ trợ xử lý an toàn tình huống này, ghi là thiếu năng lực cần khắc phục, không viết tiêu chí như thể sản phẩm đã đáp ứng.

Nếu một trường vừa nhập **chưa từng được lưu**, không thể hứa khôi phục trường đó. Thông báo rõ phạm vi dữ liệu đã lưu và xem xét cải thiện cách lưu dựa trên rủi ro; không dùng nhãn lưu nháp để tạo cảm giác an toàn giả.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Viết “nhanh, đẹp, ổn định” trong yêu cầu | Mỗi vai trò hiểu một cách; khó quyết định đạt hay chưa | Thay “gửi nhanh” bằng “ý định hợp lệ có đúng một phiếu đúng và xác nhận trong 30 giây”, kèm phạm vi đo |
| Dùng số tính năng đã xong làm bằng chứng chất lượng | Có thể giao nhiều nhưng người dùng không hoàn thành công việc | Thay số màn hình đã giao bằng tỷ lệ hoàn thành công việc đúng; phân loại thất bại để chọn việc sửa tiếp |
| Chỉ quan sát hệ thống còn hoạt động | Bỏ sót sai dữ liệu hoặc trạng thái gây hiểu nhầm | Ngoài khả dụng, đối chiếu mã phiếu và nội dung lưu thực tế với ý định đã xác nhận trong tình huống thử lại |
| Chỉ dùng điểm hài lòng | Không biết vấn đề nằm ở nhu cầu, thao tác hay độ tin cậy | Cho người mới làm nhiệm vụ không gợi ý, ghi chỗ hiểu sai trạng thái rồi đối chiếu kết quả thực; dùng khảo sát làm tín hiệu bổ sung |
| Lấy trung bình toàn bộ người dùng | Nhóm dễ gặp khó bị che khuất | Báo cả tỷ lệ tổng lẫn tử số/mẫu số của nhóm mạng không ổn định; không loại nhóm này khỏi báo cáo khi họ thuộc phạm vi hỗ trợ |
| Đặt mọi tiêu chí ở mức tối đa | Tốn nguồn lực, trì hoãn học hỏi nhưng chưa chắc tăng giá trị | Tách chống sai dữ liệu là điều kiện nền tảng, thời gian xác nhận là mục tiêu, hiệu ứng giao diện là cải tiến; cắt cải tiến trước khi hạ nền tảng |
| Chuyển ngưỡng sau khi thấy không đạt | Làm mất ý nghĩa của quyết định và tính so sánh | Giữ báo cáo theo ngưỡng cũ; nếu sửa định nghĩa, ghi phiên bản, lý do, thời điểm áp dụng và đánh giá lại khả năng so sánh |
| Xem không có phản ánh là không có vấn đề | Người gặp lỗi có thể bỏ đi thay vì liên hệ hỗ trợ | Đối chiếu hành trình bỏ dở, trạng thái chưa xác minh và thử tình huống gián đoạn để kiểm tra cả khả năng phát hiện lỗi |
| Giao toàn bộ chất lượng cho khâu kiểm thử | Phát hiện muộn vấn đề nhu cầu và trải nghiệm | PM, thiết kế, kỹ thuật và kiểm thử chốt thẻ tiêu chí trước phát triển; chỉ định người xác nhận từng loại bằng chứng |

## Bài thực hành

Các bối cảnh và số liệu dưới đây là **giả lập, độc lập với nhau và với PhiếuNhập**. Không cộng dồn mẫu giữa các bài. Những ngưỡng cần tự đề xuất phải được ghi rõ là giả thuyết, không phải chuẩn ngành.

### Bài 1. Từ lời khen giao diện đến tiêu chí chất lượng

**Đầu vào:** ChốtCa là ứng dụng bàn giao cuối ca trên điện thoại. Nhân viên cần bàn giao đúng số quỹ và việc chưa xử lý cho người nhận ca, thường bị cuộc gọi ngắt ngang. Sản phẩm dự kiến hỗ trợ lưu nháp; phạm vi nháp chỉ gồm nội dung đã lưu thành công. Nhóm đang viết yêu cầu “đẹp, nhanh, chuyên nghiệp”.

**Đầu ra:** Viết lại một phát biểu nhu cầu không áp đặt giải pháp và một bảng ba tiêu chí, lần lượt cho phù hợp nhu cầu, trải nghiệm, độ tin cậy. Với mỗi tiêu chí, ghi điều kiện, bằng chứng kiểm tra và quy tắc đạt/chưa đạt; phân biệt khả năng dự kiến với bằng chứng đã có.

### Bài 2. Mẫu số và nhóm dễ bị che khuất

**Đầu vào:** Trong bảy ngày thử tính năng đặt phòng họp, có 500 ý định hợp lệ đã gộp lần thử lại: 485 đặt đúng một phòng và xác nhận trong 30 giây; 5 đúng nhưng xác nhận muộn; 4 tạo đặt chỗ trùng; 6 chưa xác minh được kết quả cuối và không có xác nhận đúng hạn. Bốn nhóm loại trừ nhau. Cả 15 ý định không đạt đều nằm trong 100 ý định có mạng không ổn định. Nhóm còn lại có 400 ý định. Mục tiêu đúng và kịp thời là 98%; còn lỗi trùng chưa khắc phục thì chưa mở rộng.

**Đầu ra:** Tính tỷ lệ tổng, tỷ lệ nhóm mạng không ổn định, nhóm còn lại và tỷ lệ chưa rõ kết quả cuối. Kết luận mở rộng hay chưa; giải thích cách xử lý sáu ý định chưa rõ và điều không thể kết luận từ dữ liệu này.

### Bài 3. Thiết kế hành vi ở nhánh phản hồi muộn

**Đầu vào:** BảoTrì hỗ trợ tạo phiếu báo thiết bị hỏng, lưu nháp và thử lại cùng ý định. Một nhân viên gửi ý định BT-42; hệ thống đã ghi nhận phiếu, nhưng phản hồi bị chậm. Ứng dụng vẫn báo đang chờ, người dùng bấm lại rồi đóng/mở ứng dụng. Nội dung nháp trước khi gửi đã được lưu đầy đủ. Chưa có bằng chứng kiểm thử cho chuỗi tình huống này.

**Đầu ra:** Viết ba tiêu chí Given–When–Then: khi thử lại lúc chưa rõ kết quả, khi quay lại mà vẫn chưa xác minh được và khi đã xác minh phiếu được ghi nhận. Ghi bằng chứng cần đối chiếu cho từng tiêu chí và một điều kiện không được hiển thị “thành công”. Không mặc định các tiêu chí đã đạt vì tính năng thử lại tồn tại.

### Bài 4. Tổng hợp kế hoạch chất lượng và quyết định phạm vi

**Đầu vào:** HẹnLịch đã công bố hỗ trợ người mới và người dùng trình đọc màn hình. Trong bảy ngày thử: 597/600 ý định được đặt đúng, xác nhận đúng hạn; ba ý định đúng nhưng muộn; chưa ghi nhận trùng hoặc sai dữ liệu trong mẫu này. Mục tiêu vận hành là 99%. Kiểm thử riêng 20 người mới có 16 người hoàn thành không trợ giúp, dưới giả thuyết 90%. Trong kiểm thử riêng ba nhiệm vụ bằng trình đọc màn hình, chỉ một nhiệm vụ hoàn thành vì nút xác nhận thiếu nhãn. Bên liên quan muốn mở rộng ngay và thêm giao diện theo chủ đề.

**Đầu ra:** Viết thẻ kế hoạch gồm ba dòng, mỗi dòng cho một góc nhìn chất lượng, với tiêu chí, cách kiểm chứng, người phụ trách và hành động khi không đạt. Đưa quyết định mở rộng và thứ tự ưu tiên; nêu ít nhất hai giới hạn bằng chứng và không gộp ba mẫu khác đơn vị.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Nhu cầu: “Khi kết thúc ca và dễ bị ngắt ngang, nhân viên cần bàn giao đúng số quỹ và việc còn lại cho người nhận ca để ca sau tiếp tục mà không bỏ sót trách nhiệm”. Một bảng chấp nhận được:

| Góc nhìn | Tiêu chí và điều kiện | Bằng chứng và quy tắc đạt |
|---|---|---|
| Phù hợp nhu cầu | Người nhận ca xác định được số quỹ và các việc cần tiếp tục từ bản bàn giao, không phải hỏi lại các thông tin đã quy định bắt buộc | Quan sát bàn giao với dữ liệu tình huống có đáp án đối chiếu; chưa đạt nếu thiếu thông tin bắt buộc khiến không tiếp tục được công việc |
| Trải nghiệm | Người bàn giao phân biệt nháp với đã bàn giao và biết thao tác tiếp khi quay lại sau cuộc gọi | Quan sát nhiệm vụ không gợi ý, yêu cầu người dùng giải thích trạng thái; giả thuyết ban đầu: từng tình huống thử không có hiểu sai dẫn tới bỏ dở. Phải xác định mẫu trước khi kiểm tra, không suy rộng thành tỷ lệ thị trường |
| Độ tin cậy | Nội dung đã lưu thành công khôi phục đúng sau gián đoạn, không tự chuyển nháp thành đã bàn giao | Đối chiếu giá trị trường trước và sau trong bộ tình huống gián đoạn đã định; bất kỳ mất/sai nội dung đã lưu nào là chưa đạt trong bộ đó |

Hiện mới có dự kiến hỗ trợ nháp, chưa có bằng chứng ba tiêu chí đạt. Cách viết này chuyển tính từ chủ quan thành kết quả có thể kiểm tra mà không buộc một kiểu giao diện cụ thể.

**Bài 2.** Tổng là 485/500 = **97%**, dưới 98%. Mạng không ổn định có 100 − 15 = 85 ý định đạt, tức **85%**; nhóm còn lại 400/400 = **100%**. Chưa rõ kết quả cuối là 6/500 = **1,2%**. Chưa mở rộng vì vừa dưới mục tiêu vừa còn lỗi trùng. Sáu ý định giữ trong mẫu số, không tính là đạt chỉ số đúng và kịp thời do thiếu xác nhận đúng hạn; tiếp tục đối soát kết quả cuối như một loại chưa xác định, không tự gán thành mất dữ liệu hoặc đặt chỗ thất bại. Chưa thể kết luận mạng là nguyên nhân kỹ thuật hay 100% của nhóm còn lại bảo đảm không bao giờ lỗi.

**Bài 3.** Ba tiêu chí có thể viết:

1. **Given** BT-42 chưa nhận xác nhận, **When** thử gửi lại cùng ý định, **Then** chỉ có một phiếu đúng nội dung và trạng thái vẫn trung thực với điều đã biết. Đối chiếu BT-42 với số phiếu và dữ liệu thực; việc nút bấm phản hồi không đủ chứng minh chống trùng.
2. **Given** nội dung đã lưu và kết quả gửi còn chưa rõ, **When** đóng/mở lại ứng dụng, **Then** giữ nội dung đã lưu, thể hiện đang xác minh và có đường kiểm tra/tiếp tục không tạo ý định mới vô cớ. Đối chiếu nội dung, nhận diện ý định và trạng thái sau mở lại; đây là yêu cầu cần kiểm chứng, không phải khả năng đã được chứng minh.
3. **Given** đã đối chiếu được phiếu thực của BT-42 đúng nội dung, **When** hoàn tất xác minh, **Then** hiển thị đúng một mã phiếu cùng trạng thái đã ghi nhận, không tạo thêm phiếu. So khớp mã và nội dung với dữ liệu thực.

Không được báo thành công chỉ vì nháp đã lưu, đã gửi yêu cầu mạng hoặc hết thời gian chờ. Ba trường hợp này chưa xác nhận kết quả công việc.

**Bài 4.** Tỷ lệ vận hành 597/600 = **99,5%**, vượt mục tiêu 99%; tỷ lệ người mới là **80%**, dưới giả thuyết 90%. Một kế hoạch phù hợp:

| Góc nhìn | Tiêu chí và cách kiểm chứng | Chủ sở hữu và hành động |
|---|---|---|
| Phù hợp nhu cầu | Người dùng mục tiêu hoàn tất đặt đúng lịch và biết kết quả trong công việc thực; quan sát sử dụng, hỏi lý do vẫn phải liên hệ thủ công | PM kiểm chứng nhu cầu còn thiếu; nếu không giải quyết được công việc thì điều chỉnh phạm vi trước khi thêm giao diện chủ đề |
| Trải nghiệm | Người mới đạt giả thuyết 90% theo kế hoạch tuyển mẫu chốt trước; nút xác nhận được nhận biết và thao tác bằng trình đọc màn hình trong các tình huống hỗ trợ | Thiết kế cùng kiểm thử sửa nhãn và kiểm chứng lại hành trình bằng công cụ hỗ trợ thực; nếu chưa đạt thì chưa mở rộng như thể phạm vi hỗ trợ đã bảo đảm |
| Độ tin cậy | Duy trì ít nhất 99% đúng và kịp thời theo cửa sổ, mẫu số đã định; kiểm tra riêng trùng/sai và phản hồi muộn | Kỹ thuật theo dõi và điều tra ba trường hợp muộn; ngừng mở rộng khi vi phạm điều kiện nền tảng hoặc dưới mục tiêu, đánh giá bảo vệ người dùng hiện tại |

Chưa mở rộng đại trà theo đề xuất. Sửa trở ngại tiếp cận và kiểm chứng trải nghiệm người mới trước giao diện chủ đề, đồng thời tiếp tục theo dõi độ tin cậy. Mẫu 600 không chứng minh không có lỗi hiếm; 20 người mới và ba nhiệm vụ tiếp cận chỉ là bằng chứng giới hạn, không đại diện mọi người dùng hoặc mọi công nghệ hỗ trợ. Sản phẩm chưa có dữ kiện chứng minh phù hợp nhu cầu thực chỉ từ các tỷ lệ này. Ba mẫu khác đơn vị nên không tạo một tỷ lệ tổng; đạt vận hành không bù việc không hoàn tất được hành trình đã hứa hỗ trợ.

</details>

## Câu hỏi tự kiểm tra

1. Sản phẩm vượt toàn bộ kiểm thử theo đặc tả có chắc đáp ứng nhu cầu sử dụng không? Vì sao?
2. Vì sao thời gian hệ thống hoạt động cao chưa chứng minh hành trình có độ tin cậy tốt?
3. Một tháng không ghi nhận lỗi có đủ để tuyên bố rủi ro bằng không không? Cần xem thêm gì?
4. Vì sao cần tách một ý định của người dùng khỏi nhiều lần thử gửi?
5. Điều kiện nền tảng phải đạt khác mục tiêu vận hành ở cách ra quyết định như thế nào?
6. Nếu bỏ bước xem lại làm giảm số lần chạm nhưng tăng số yêu cầu sai, có thể kết luận trải nghiệm tốt hơn không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Không.** Đặc tả có thể bỏ sót công việc quan trọng hoặc dựa trên giả thuyết sai. Cần bằng chứng người dùng thực sự đạt kết quả có giá trị trong bối cảnh mục tiêu, ngoài việc làm đúng đặc tả.
2. **Khả dụng chỉ cho biết có thể tiếp cận chức năng.** Hệ thống vẫn hoạt động nhưng ghi sai, tạo trùng hoặc không xác nhận kết quả thì công việc chưa đáng tin cậy; cần đo đúng đắn, toàn vẹn và phục hồi.
3. **Không.** Cần biết quy mô sử dụng, phạm vi và điều kiện quan sát, khả năng phát hiện, báo cáo thiếu và tình huống chưa thử. Không ghi nhận lỗi chỉ là kết quả của quan sát hữu hạn, không bảo đảm lỗi không tồn tại.
4. **Vì đơn vị công việc không thay đổi khi thử lại cùng ý định.** Đếm mỗi lần gửi như một việc có thể làm sai mẫu số, che thất bại hoặc tạo cảm giác nhiều thành công khi thực ra có phiếu trùng; phải thống nhất cách nhận diện ý định với nhóm kỹ thuật.
5. **Điều kiện nền tảng bảo vệ kết quả không được đánh đổi bằng thành công ở nơi khác.** Mục tiêu vận hành là mức nhóm muốn duy trì trong phạm vi/cửa sổ xác định. Nhóm cần chốt riêng hành động khi vi phạm từng loại; một tỷ lệ cao không xóa lỗi nền tảng còn chưa được khắc phục.
6. **Không thể chỉ dựa vào số lần chạm.** Trải nghiệm cần xét khả năng hoàn tất đúng, hiểu trạng thái và tổng công sức sửa sai; bước xem lại có thể có giá trị phòng ngừa lỗi lớn hơn chi phí thêm một thao tác.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nhóm người dùng, công việc cần hoàn thành và các điều kiện sử dụng thuộc phạm vi hỗ trợ.
- [ ] Viết ít nhất một tiêu chí kiểm chứng được cho từng góc nhìn: nhu cầu, trải nghiệm, độ tin cậy.
- [ ] Tách điều kiện nền tảng, mục tiêu vận hành và cải tiến tạo khác biệt, không bù trừ lỗi nền tảng bằng tỷ lệ tổng.
- [ ] Định nghĩa đơn vị đếm, tử số, mẫu số, thời điểm bắt đầu/kết thúc và cách gộp lần thử lại.
- [ ] Giữ trường hợp thiếu dữ liệu/chưa rõ kết quả trong báo cáo theo quy tắc đã chốt, có cách điều tra riêng.
- [ ] Ghi ngưỡng, cửa sổ quan sát, quy mô/mẫu tuyển và giới hạn kết luận trước khi đánh giá đạt/chưa đạt.
- [ ] Báo riêng phân nhóm rủi ro liên quan, gồm mạng không ổn định và khả năng tiếp cận khi thuộc nhóm mục tiêu.
- [ ] Kiểm tra trạng thái nháp, chờ và đã ghi nhận bằng đối chiếu dữ liệu thực, không chỉ nhìn thông báo giao diện.
- [ ] Có tình huống kiểm chứng mất kết nối, phản hồi muộn, thử lại và đóng/mở ứng dụng, gồm giới hạn nội dung đã lưu.
- [ ] Quan sát người dùng làm nhiệm vụ không gợi ý và ghi cả kết quả đúng lẫn chỗ hiểu sai trạng thái.
- [ ] Mỗi tiêu chí có người phụ trách, nguồn bằng chứng và hành động khi không đạt; nêu rõ quyết định về mở rộng và bảo vệ người dùng hiện tại.
- [ ] Phân biệt dữ liệu quan sát, giả thuyết và năng lực dự kiến; chỉ thu thông tin phân tích cần thiết, không đưa nội dung nhạy cảm vào báo cáo.

## Kết luận

Định nghĩa chất lượng có ích phải giúp nhóm trả lời được: **ai cần hoàn thành việc gì, trong bối cảnh nào, kết quả nào phải đúng, trải nghiệm nào chấp nhận được và bằng chứng nào đủ để ra quyết định**.

Trải nghiệm tốt giúp người dùng làm được việc và hiểu điều đang xảy ra. Độ tin cậy giúp kết quả đúng và được giữ vững qua các điều kiện đã cam kết. Sự phù hợp với nhu cầu bảo đảm nhóm đang giải quyết một công việc đáng làm. Khi ba mặt được chuyển thành tiêu chí cụ thể, chất lượng trở thành cơ sở cho ưu tiên, lộ trình, ra mắt và cải tiến sản phẩm, thay vì một lời khen chung chung ở cuối dự án.

## Tài liệu tham khảo

- [ISO/IEC 25010:2023 — Product quality model](https://www.iso.org/standard/78176.html)
  Tra cứu mô hình chất lượng sản phẩm để rà độ bao phủ của yêu cầu, phép đo và tiêu chí đánh giá; ba góc nhìn trong bài là khung giảng dạy, không phải bản liệt kê nguyên văn các đặc tính của chuẩn.
- [ISO 9241-11:2018 — Usability: Definitions and concepts](https://www.iso.org/standard/63500.html)
  Tra cứu khung khái niệm khả năng sử dụng như kết quả của việc sử dụng và cách đặt đánh giá trong bối cảnh, thay vì đồng nhất với hình thức giao diện.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
  Tra cứu cách xây dựng và cải tiến mục tiêu độ tin cậy, thống nhất chỉ số và gắn mục tiêu với quyết định ưu tiên.
- [W3C — Web Content Accessibility Guidelines 2.2](https://www.w3.org/TR/WCAG22/)
  Tra cứu tiêu chí tiếp cận có thể kiểm tra cho nội dung web, nhất là nhãn, hướng dẫn và thông báo trạng thái; khi đánh giá ứng dụng gốc, cần bổ sung hướng dẫn và kiểm thử theo nền tảng tương ứng.
