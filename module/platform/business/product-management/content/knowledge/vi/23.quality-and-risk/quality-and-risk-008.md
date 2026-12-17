# Nhận diện dark patterns, xung đột lợi ích và tác hại ngoài ý muốn

> **Trọng tâm bài học:** Nhận diện cơ chế làm lệch lựa chọn, động lực duy trì cơ chế đó và tác hại có thể xuất hiện ngoài mục tiêu sản phẩm. **Nguyên tắc cốt lõi:** Người dùng phải hiểu hệ quả, từ chối được và kiểm soát được quyết định; tăng chuyển đổi không bù trừ cho việc đánh mất các quyền này.

## Mục tiêu học tập

- Phân biệt dark patterns, xung đột lợi ích và tác hại ngoài ý muốn qua bằng chứng của một hành trình sản phẩm.
- Áp dụng bốn phép kiểm tra để tách thuyết phục hợp lý, ma sát bảo vệ và thiết kế thao túng.
- Viết chuỗi nguyên nhân gây hại, xác định người chịu tác động và ưu tiên biện pháp giảm hại.
- Chuyển rủi ro thành bộ tiêu chí nghiệm thu kiểm thử được, bao gồm nhánh từ chối, hủy và lỗi.
- Tính chỉ số kết quả và chỉ số bảo vệ với mẫu số đúng, rồi đề xuất điều kiện dừng có người chịu trách nhiệm.

Một sản phẩm có thể tăng tỷ lệ đăng ký nhưng làm người dùng mua nhầm. Một mô hình gợi ý có thể tăng thời gian sử dụng nhưng khiến một nhóm người mất quyền kiểm soát. Một luồng xác minh có thể chống gian lận nhưng vô tình chặn người dùng hợp lệ không có loại giấy tờ được hỗ trợ.

Với người quản lý sản phẩm, chất lượng không chỉ là tính năng chạy đúng yêu cầu. Chất lượng còn nằm ở việc yêu cầu đó có tôn trọng lựa chọn của người dùng, phân bổ lợi ích và rủi ro hợp lý, và tránh tạo ra thiệt hại có thể dự đoán hay không. Bài học này hướng dẫn nhận diện ba lớp vấn đề, chuyển chúng thành quyết định ưu tiên, tiêu chí nghiệm thu và kế hoạch theo dõi sau ra mắt.

## 1. Ba lớp rủi ro cần tách biệt

### Dark patterns: thiết kế làm sai lệch lựa chọn

**Dark patterns**, hay mẫu thiết kế thao túng, là những cách tổ chức giao diện, thông tin hoặc quy trình làm suy yếu khả năng lựa chọn tự do và có hiểu biết của người dùng. Chúng có thể dẫn người dùng đến hành động không mong muốn, che khuất hệ quả, hoặc gây khó khăn bất hợp lý khi người dùng muốn từ chối hay rời đi.

Không phải giao diện khó dùng nào cũng là dark pattern. Một biểu mẫu dài có thể xuất phát từ yêu cầu thật; một nút đặt sai vị trí có thể là lỗi khả dụng. Khi đánh giá, cần xem thiết kế làm lợi cho ai, tác động lặp lại theo hướng nào và người dùng có thực sự hiểu, tự chọn, đảo ngược được quyết định hay không. Không cần chứng minh ý định xấu của người thiết kế mới được xử lý một tác động có hại.

### Xung đột lợi ích: động lực của các bên không đồng hướng

**Xung đột lợi ích** xảy ra khi lợi ích hoặc trách nhiệm của một bên có thể ảnh hưởng đến tính khách quan của quyết định mà bên đó đưa ra cho bên khác.

Ví dụ giả định: một nền tảng tuyên bố xếp hạng theo mức phù hợp với người mua, nhưng đội phụ trách được thưởng chủ yếu theo hoa hồng từ người bán. Đây là xung đột cấu trúc cần quản trị, chưa tự nó chứng minh có gian lận. Nếu thứ hạng thực tế chịu ảnh hưởng của tài trợ nhưng được trình bày như kết quả khách quan, xung đột đã đi vào trải nghiệm và làm sai lệch kỳ vọng.

Xung đột có thể tồn tại giữa doanh nghiệp và người dùng, giữa hai nhóm người dùng, giữa đội tăng trưởng và đội hỗ trợ, hoặc giữa một đối tác và bên chịu hậu quả của quyết định.

### Tác hại ngoài ý muốn: kết quả không được mong đợi

**Tác hại ngoài ý muốn** là hệ quả bất lợi không nằm trong mục tiêu ban đầu. Nó có thể xuất hiện dù giao diện rõ ràng và đội ngũ có thiện chí.

Ví dụ: tính năng tự động công khai thành tích học tập nhằm khích lệ cộng đồng nhưng để lộ lịch sinh hoạt của học viên. Người bị ảnh hưởng có thể không phải người bật tính năng, như người thân xuất hiện trong nội dung được chia sẻ.

| Khía cạnh | Dark patterns | Xung đột lợi ích | Tác hại ngoài ý muốn |
|---|---|---|---|
| Câu hỏi chính | Lựa chọn đang bị dẫn lệch như thế nào? | Ai hưởng lợi và động lực nào ảnh hưởng quyết định? | Điều gì xấu có thể xảy ra ngoài mục tiêu? |
| Điểm quan sát | Nội dung, mặc định, bố cục, số bước, khả năng thoát | Cơ chế thưởng, doanh thu, xếp hạng, quyền quyết định | Hệ quả theo thời gian, nhóm bị ảnh hưởng, cách bị lạm dụng |
| Ví dụ | Không nói rõ gói dùng thử sẽ tự thu tiền | Được trả hoa hồng cho lựa chọn được giới thiệu | Thông báo vô tình lộ thông tin trên màn hình khóa |
| Hướng xử lý | Làm rõ, bỏ ép buộc, khôi phục quyền kiểm soát | Công khai, thay cơ chế, tách vai trò và kiểm tra độc lập | Giảm phơi nhiễm, thay mặc định, giới hạn tác động, theo dõi |

Ba lớp có thể cùng tồn tại. Không nên tranh luận chỉ để gắn đúng nhãn rồi bỏ chậm việc giảm hại. Nhãn giúp chọn biện pháp, nhưng quyết định phải dựa trên cơ chế và bằng chứng tác động.

## 2. Ranh giới giữa thuyết phục hợp lý và thao túng

Sản phẩm có thể giải thích giá trị, đề xuất một lựa chọn hoặc nhắc người dùng hoàn thành công việc. Vấn đề không phải là có tác động đến hành vi hay không, mà là tác động đó có bảo toàn năng lực tự quyết hay không.

Dùng bốn phép kiểm tra:

1. **Hiểu được:** người dùng có thể giải thích điều sắp xảy ra, chi phí, phạm vi dữ liệu và điều kiện tiếp tục không?
2. **Tự nguyện:** từ chối có khả dụng thật hay bị gắn với mất mát không liên quan, sự xấu hổ hoặc áp lực giả?
3. **Tương xứng:** nỗ lực và rào cản có tương xứng với rủi ro thực, hay chỉ tồn tại để cản một lựa chọn bất lợi cho doanh nghiệp?
4. **Kiểm soát được:** người dùng có thể sửa sai, rút lại lựa chọn hoặc kết thúc quan hệ bằng con đường có thể tìm thấy không?

Một lời nhắc “Bản nháp chưa được lưu, bạn có muốn lưu trước khi thoát?” hỗ trợ mục tiêu của người dùng. Một hộp thoại liên tục hiện lại sau khi đã từ chối mua gói trả phí làm tăng chi phí từ chối. Cùng là hộp thoại, nhưng chức năng và quyền kiểm soát khác nhau.

Không nên áp dụng máy móc nguyên tắc “mọi thao tác phải ít bước như nhau”. Xóa dữ liệu không khôi phục được có thể cần xác nhận; đổi tài khoản thanh toán có thể cần xác thực. Ma sát bảo vệ phải có lý do cụ thể, được giải thích, không bị dùng để giấu lựa chọn và được thiết kế để người dùng hợp lệ hoàn thành được. Luồng hủy dịch vụ có thể có bước xác nhận cần thiết, nhưng không nên biến thành chuỗi chào mời bắt buộc.

## 3. Những mẫu đáng ngờ và cách sửa theo hướng bảo vệ người dùng

Bảng dưới dùng để kiểm tra và loại bỏ thiết kế thao túng, không phải danh mục chiến thuật tăng chuyển đổi.

| Nhóm vấn đề | Dấu hiệu cần điều tra | Hướng thay thế |
|---|---|---|
| Che giấu thông tin quan trọng | Giá định kỳ, phụ phí hoặc hệ quả chỉ xuất hiện sau quyết định khó đảo ngược | Hiển thị tổng chi phí và điều kiện trọng yếu trước điểm cam kết |
| Cản trở rời đi | Đăng ký trực tuyến dễ, nhưng hủy phải tìm kênh không được giải thích hoặc đi qua nhiều chào mời | Cung cấp đường hủy dễ tìm, xác nhận kết quả và thời điểm có hiệu lực |
| Đánh lừa bằng bố cục hoặc lời văn | Lựa chọn từ chối khó đọc, câu phủ định kép, nhãn nút không khớp hành động | Nhãn trực tiếp, thứ bậc thị giác không gây hiểu nhầm, trạng thái rõ ràng |
| Ép hành động không liên quan | Muốn làm việc chính phải chấp nhận chia sẻ không cần thiết hoặc mua thêm | Tách phần bắt buộc thật sự khỏi tùy chọn; giải thích vì sao cần |
| Đăng ký hay đồng ý ngoài kỳ vọng | Tùy chọn mua thêm hoặc nhận tiếp thị được gộp vào hành động khác | Để người dùng chủ động chọn riêng và xem lại trước khi xác nhận |
| Áp lực giả | Tuyên bố khan hiếm, đếm ngược hoặc thông tin xã hội không có căn cứ | Chỉ trình bày thông tin có thể kiểm chứng; không dựng lý do thúc ép |
| Gây xấu hổ khi từ chối | Nút từ chối nhận xét về phẩm chất hoặc năng lực người dùng | Dùng ngôn ngữ trung tính như “Không nhận thông báo” |
| Làm phiền dai dẳng | Lời mời tiếp tục hiện dù đã có lựa chọn rõ ràng | Tôn trọng trạng thái từ chối; chỉ hỏi lại khi có thay đổi liên quan và lý do hợp lý |
| Trộn quảng cáo với kết quả khách quan | Nội dung được trả tiền trông như lời khuyên độc lập | Gắn nhãn ngay tại vị trí quyết định và giải thích yếu tố ảnh hưởng |

Một dấu hiệu đơn lẻ chưa đủ mô tả toàn bộ trải nghiệm. Chẳng hạn, màu nổi bật cho hành động chính không mặc nhiên là thao túng. Nhưng nếu hành động còn lại khó nhìn, tên gọi gây nhầm và dẫn đến thu tiền ngoài kỳ vọng, tổ hợp đó cần được ưu tiên xử lý.

Cần kiểm tra trên màn hình nhỏ, trình đọc màn hình, cỡ chữ lớn và các bản dịch. Thông tin quan trọng chỉ nhìn thấy khi rê chuột không bảo đảm người dùng cảm ứng hoặc công nghệ hỗ trợ tiếp cận được. Một bản dịch mất chữ “định kỳ” có thể làm thay đổi bản chất quyết định dù luồng gốc rõ ràng.

## 4. Tìm xung đột lợi ích từ mô hình kinh doanh và hệ đo lường

Một cuộc rà soát giao diện có thể bỏ sót nguồn gốc vấn đề nếu không xem cách doanh nghiệp kiếm tiền và phân quyền.

### Lập bản đồ các bên

Với mỗi quyết định quan trọng, ghi rõ:

- Ai sử dụng, ai trả tiền và ai chịu rủi ro?
- Ai được hưởng lợi khi người dùng chọn phương án A thay vì B?
- Ai thiết kế thứ tự, mặc định và điều kiện lựa chọn?
- Người dùng kỳ vọng quyết định được tối ưu cho điều gì?
- Nhóm bị ảnh hưởng có cách phản hồi và sửa sai không?

Ví dụ giả định với nền tảng đặt dịch vụ:

| Bên | Điều họ muốn | Nguy cơ lệch lợi ích |
|---|---|---|
| Người mua | Dịch vụ phù hợp với nhu cầu và ngân sách | Tưởng đề xuất tốt nhất cho mình nhưng thực tế bị ưu tiên theo hoa hồng |
| Nhà cung cấp | Có đơn hàng và cạnh tranh công bằng | Nhà cung cấp phù hợp bị đẩy xuống do không mua quảng bá |
| Nền tảng | Doanh thu bền vững, chất lượng giao dịch | Chỉ tối ưu doanh thu ngắn hạn làm giảm lòng tin |
| Nhóm đề xuất | Đạt mục tiêu theo quý | Chọn tín hiệu dễ tăng nhanh thay vì chất lượng phù hợp |

### Kiểm soát theo nhiều lớp

**Công khai:** thông báo rõ yếu tố tài trợ, lợi ích tài chính hoặc giới hạn của đề xuất ngay khi chúng có thể ảnh hưởng lựa chọn. Một đoạn điều khoản xa điểm quyết định thường không giúp người dùng hiểu đúng lúc.

**Thiết kế lại cơ chế:** tách kết quả tài trợ khỏi xếp hạng tự nhiên, cho phép xem tiêu chí sắp xếp, không tuyên bố khách quan khi mục tiêu thực tế khác. Công khai một xung đột không tự động làm mọi kết quả trở nên chấp nhận được.

**Tách quyền:** với quyết định có rủi ro cao, cần người rà soát không cùng chịu áp lực doanh thu trực tiếp. Quyền chặn phát hành phải có chủ thể rõ ràng, không chỉ là lời khuyên có thể bỏ qua.

**Sửa mục tiêu:** không thưởng đội chỉ vì tăng số đăng ký nếu họ không chịu trách nhiệm về mua nhầm, hoàn tiền và khả năng hủy. Dùng kết quả dài hạn và chỉ số bảo vệ để giảm động lực đẩy chi phí sang đội khác.

**Cho phép khiếu nại và khắc phục:** người dùng cần đường phản hồi thực tế; tổ chức cần có người xử lý và khả năng sửa kết quả. Một nút “Phản hồi” không có người theo dõi không phải cơ chế kiểm soát hoàn chỉnh.

## 5. Dự báo tác hại ngoài ý muốn trước khi xây dựng

Đừng chỉ hỏi “Tính năng này có hoạt động đúng không?”. Hãy hỏi “Nếu nó hoạt động đúng ở quy mô lớn, điều gì vẫn có thể gây hại?”.

### Duyệt theo vòng đời và đối tượng chịu ảnh hưởng

Xem lần lượt: khám phá sản phẩm, đăng ký, cấp quyền, dùng thường xuyên, phát sinh lỗi, đổi thiết bị, chia sẻ, bị lạm dụng, hủy và rời đi.

Ở mỗi bước, xét ít nhất bốn phía:

- Người dùng thông thường đang thực hiện mục tiêu chính.
- Người có điều kiện sử dụng khác, như kết nối yếu, thiết bị cũ, hạn chế thị giác hoặc khó đọc ngôn ngữ đang hiển thị.
- Người không trực tiếp sử dụng nhưng bị đưa dữ liệu, nội dung hoặc đánh giá vào hệ thống.
- Người có chủ đích lạm dụng một chức năng hợp lệ.

Không mặc định mọi người trong một nhóm có cùng khả năng hoặc rủi ro. Cần tìm tình huống cụ thể làm tăng phơi nhiễm, thay vì gắn nhãn chung rằng nhóm đó “dễ bị tổn thương”.

### Viết chuỗi nguyên nhân thay vì nhãn chung

Mô tả “có rủi ro riêng tư” còn quá mơ hồ. Cách viết có thể hành động được:

> Tính năng gửi nội dung nhắc việc ra màn hình khóa theo mặc định → người ở gần nhìn thấy tên dự án nhạy cảm → chủ tài khoản bị lộ thông tin ngoài ý muốn → cho phép ẩn nội dung, giải thích khi thiết lập và chọn mặc định thận trọng phù hợp ngữ cảnh.

Một rủi ro cần chỉ ra: điều kiện khởi phát, cơ chế gây hại, đối tượng, hậu quả và điểm có thể can thiệp. Cũng cần ghi điều chưa biết, không biến suy đoán thành sự cố đã xảy ra.

### Phân tích hệ quả bậc hai

Một tín hiệu tốt có thể bị tối ưu sai khi trở thành mục tiêu thưởng. Nếu chỉ thưởng người bán theo số tin nhắn trả lời, họ có thể gửi nhiều câu không giúp giải quyết vấn đề. Nếu chỉ đếm số lượt mở ứng dụng, đội có thể tăng thông báo dù người dùng muốn hoàn thành việc nhanh rồi rời đi.

Vì vậy, cần nhìn cả thời gian và sự dịch chuyển chi phí: thời gian sử dụng tăng có thể đi cùng hoàn thành nhiệm vụ giảm; chi phí nền tảng giảm có thể là công việc bị đẩy sang người mua; doanh thu hiện tại tăng có thể đi cùng mất lòng tin và tải hỗ trợ tăng sau đó.

## 6. Quy trình rà soát có thể dùng trong nhóm sản phẩm

```mermaid
flowchart TD
    A["Chọn quyết định có hệ quả"] --> B["Đi qua đồng ý, từ chối, hủy và lỗi"]
    B --> C["Lập chuỗi gây hại và bản đồ lợi ích"]
    C --> D{"Đã xác minh tác hại nghiêm trọng?"}
    D -->|Có| E["Chặn mở rộng và giảm hại ngay"]
    D -->|Chưa| F["So sánh phương án công bằng và kiểm chứng"]
    E --> F
    F --> G{"Đạt tiêu chí hiểu và kiểm soát?"}
    G -->|Không| H["Sửa cơ chế, nội dung hoặc mặc định"]
    H --> F
    G -->|Có| I["Phát hành có kiểm soát và giao người theo dõi"]
    I --> J["Theo dõi đủ chu kỳ và kiểm tra điều kiện dừng"]
    J -->|Có tín hiệu mới| C
```

Sơ đồ là vòng kiểm soát rủi ro, không phải giấy phép thử một thiết kế đã biết gây hại. Nhánh giảm hại được thực hiện trước khi kiểm chứng phương án thay thế; quyết định phát hành vẫn phải đáp ứng các điều kiện không được vi phạm.

### Bước 1: Chọn điểm quyết định có hệ quả

Ưu tiên nơi có thu tiền, gia hạn, cấp quyền, chia sẻ công khai, xếp hạng, khóa tài khoản, xóa dữ liệu hoặc khó đảo ngược. Không cần kiểm tra mọi pixel với độ sâu như nhau.

Ghi mục tiêu người dùng bằng ngôn ngữ của họ, ví dụ: “Dùng thử để biết ứng dụng có phù hợp, chưa muốn bị thu tiền khi chưa hiểu điều kiện”. Tách mục tiêu đó khỏi mục tiêu doanh nghiệp là tăng số người đăng ký.

### Bước 2: Đi xuyên suốt hành trình

Trải nghiệm từ lúc chưa có tài khoản đến khi hoàn tất, sửa sai và rời đi. Kiểm tra cả nhánh từ chối, lỗi và trạng thái quay lại, không chỉ nhánh thành công.

Lưu bằng chứng tối thiểu cần thiết: màn hình hoặc nội dung, trạng thái, hành động, hệ quả và nơi người dùng có thể biết hệ quả đó. Dùng dữ liệu thử; nếu phải xem bằng chứng thật, hạn chế truy cập và che thông tin không cần thiết.

### Bước 3: So sánh với một phương án công bằng

Không lấy giao diện hiện tại làm chuẩn duy nhất. Hãy mô tả phương án mà người dùng hiểu rõ, từ chối được và sửa sai được. So sánh sự khác biệt về thông tin, thời điểm, độ nổi bật và công sức.

Ví dụ, khi xem luồng hủy, câu hỏi không chỉ là “có nút hủy không” mà còn là: người dùng tìm thấy không, có buộc liên hệ ngoài giờ không, có phải lặp lại lý do nhiều lần không, và sau đó có biết trạng thái thanh toán không.

### Bước 4: Kiểm chứng khả năng hiểu

Cho người tham gia thực hiện nhiệm vụ bằng cách không gợi ý đáp án. Sau điểm quyết định, hỏi họ mô tả điều vừa đồng ý, số tiền và chu kỳ thanh toán nếu có, điều gì diễn ra tiếp theo và cách dừng lại.

Ưu tiên câu hỏi mở như “Theo bạn, điều gì sẽ xảy ra sau giai đoạn này?” hơn câu “Bạn có hiểu sẽ tự gia hạn không?”. Quan sát khả năng tìm thông tin và hoàn thành, không chỉ hỏi họ có thích giao diện hay không.

Mẫu nghiên cứu nhỏ giúp phát hiện cơ chế gây hiểu nhầm nhưng không đại diện tự động cho tỷ lệ trong toàn bộ người dùng. Ghi rõ giới hạn mẫu và những tình huống chưa được kiểm tra. Với nhóm khó tiếp cận trong nghiên cứu, không được diễn giải việc chưa có phản ánh là bằng chứng an toàn.

### Bước 5: Quyết định và giao trách nhiệm

Ghi kết luận theo dạng hành động: chặn phát hành, sửa trước khi ra mắt, phát hành giới hạn với kiểm soát, hoặc chấp nhận rủi ro còn lại có lý do. Mỗi rủi ro cần người chịu trách nhiệm, hạn xử lý, tiêu chí hoàn tất và ngày xem lại.

Nếu đã có bằng chứng thu tiền ngoài kỳ vọng do thông tin bị che, không cần chạy thêm thí nghiệm có thể gây cùng tác hại chỉ để tìm mức chuyển đổi cao hơn. Giảm hại trước, sau đó so sánh các phương án đều đáp ứng yêu cầu minh bạch.

## 7. Ưu tiên rủi ro mà không biến tác hại thành một điểm số dễ bị đổi chác

Có thể dùng ma trận định tính để thảo luận:

| Yếu tố | Câu hỏi |
|---|---|
| Mức nghiêm trọng | Người dùng chỉ mất thời gian hay có thể mất tiền, mất quyền truy cập hoặc bị lộ thông tin khó thu hồi? |
| Khả năng xảy ra | Có bằng chứng đã xảy ra, đường gây hại rõ, hay mới là giả thuyết? |
| Phạm vi phơi nhiễm | Bao nhiêu người gặp điểm quyết định, tần suất bao nhiêu, nhóm nào chịu tác động lớn hơn? |
| Khả năng phát hiện | Người bị ảnh hưởng có biết chuyện đã xảy ra và phản hồi được không? |
| Khả năng khắc phục | Có thể hoàn tiền, sửa quyền, phục hồi dữ liệu hoặc ngăn lan truyền không? |
| Độ bất định | Dữ liệu nào còn thiếu và thiếu sót đó có thể che giấu điều gì? |

Không nên nhân các thang điểm chủ quan rồi coi kết quả là phép đo chính xác. Một rủi ro hiếm nhưng rất nghiêm trọng có thể cần chặn; nhiều phiền toái nhỏ lặp lại cũng có thể thành gánh nặng lớn. Phân biệt điều kiện không được vi phạm với mức đánh đổi có thể thảo luận.

Ví dụ về điều kiện nghiệm thu nội bộ: không có khoản thu được tạo ra từ tùy chọn bổ sung mà người dùng không chủ động chọn; không công khai nội dung nhạy cảm ngoài phạm vi họ đã xác nhận. Các điều kiện này không nên bị bù trừ bằng mức tăng doanh thu.

Khi cần đánh giá yêu cầu pháp lý, chuyển đúng người có chuyên môn theo thị trường và trường hợp cụ thể. Checklist sản phẩm hỗ trợ phát hiện vấn đề, không thay thế tư vấn pháp lý. Việc chưa xác định vi phạm cũng không chứng minh thiết kế là đáng tin cậy.

## 8. Đưa phòng ngừa vào yêu cầu và tiêu chí nghiệm thu

Một yêu cầu mơ hồ như “giao diện phải đạo đức” khó xây dựng và kiểm thử. Cần chuyển thành hành vi quan sát được.

**Ví dụ giả định: luồng dùng thử một dịch vụ có thu phí định kỳ.**

| Thành phần | Yêu cầu có thể kiểm tra |
|---|---|
| Thông tin trước cam kết | Hiển thị thời lượng dùng thử, giá và chu kỳ tiếp theo, thời điểm bắt đầu thu tiền; nội dung đọc được tại bước xác nhận |
| Nhãn hành động | Cho biết đúng bản chất đăng ký và nghĩa vụ tiếp theo, không mô tả thành hành động không liên quan |
| Lựa chọn bổ sung | Không tự thêm sản phẩm trả phí; tiếp thị và chia sẻ tùy chọn được quyết định riêng |
| Đường từ chối | Có lối thoát rõ ràng, không dùng lời lẽ gây xấu hổ, không làm mất dữ liệu không liên quan |
| Đường hủy | Người dùng tìm và hoàn tất được trong tài khoản; xác nhận trạng thái, quyền sử dụng còn lại và khoản thu tiếp theo nếu có |
| Khả năng tiếp cận | Thông tin trọng yếu có thể đọc bằng công nghệ hỗ trợ, không chỉ dựa vào màu; kiểm tra cỡ chữ và bản dịch |
| Lỗi và làm lại | Không tạo hai đăng ký khi gửi lại yêu cầu; nếu chưa xác nhận được, hiển thị trạng thái trung thực và cách kiểm tra |
| Kiểm chứng | Nhóm nghiên cứu kiểm tra hiểu biết thực tế; nhóm kiểm thử đi qua nhánh đồng ý, từ chối, hủy và lỗi |

Các yêu cầu cụ thể vẫn cần theo mô hình dịch vụ, kênh mua và trách nhiệm của bên xử lý thanh toán. Nếu hủy phải thực hiện ở kênh khác, sản phẩm phải nói rõ nơi thực hiện và trạng thái cần kiểm tra, không để người dùng tưởng thao tác trong ứng dụng đã hoàn tất việc hủy.

Đưa các điều kiện này vào phạm vi tối thiểu của bản phát hành. Chúng không phải phần trang trí có thể cắt bỏ khi trễ tiến độ. Nếu chưa đáp ứng được, thu hẹp tính năng hoặc phạm vi phát hành thay vì bỏ quyền kiểm soát của người dùng.

## 9. Đo lường kết quả đúng và đặt rào chắn sau ra mắt

### Không dùng một chỉ số chuyển đổi làm phán quyết duy nhất

Cần đọc ba lớp cùng nhau:

- **Giá trị thực:** người dùng hoàn thành mục tiêu và tiếp tục sử dụng vì thấy có ích.
- **Hiểu biết và quyền kiểm soát:** họ hiểu lựa chọn, tìm được cách từ chối hoặc hủy, trạng thái hệ thống khớp điều họ kỳ vọng.
- **Dấu hiệu gây hại:** mua nhầm, thu tiền ngoài kỳ vọng, hủy thất bại, chia sẻ nhầm, tranh chấp, phản ánh và chi phí hỗ trợ.

Mỗi chỉ số cần định nghĩa tử số, mẫu số, khoảng theo dõi và nhóm đủ thời gian quan sát. Ví dụ, “tỷ lệ người yêu cầu hủy không hoàn tất trong phiên” phải tính trên những người bắt đầu luồng hủy, không phải toàn bộ người dùng hoạt động. Đồng thời cần phân biệt bỏ dở tự nguyện với bị lỗi hoặc bị cản trở bằng nghiên cứu và tín hiệu vận hành.

Không coi không có khiếu nại là không có hại. Người dùng có thể không nhận ra, không biết phản ánh ở đâu hoặc thấy không đáng công. Kết hợp dữ liệu hành vi, kiểm thử khả dụng, khảo sát hiểu biết và nội dung hỗ trợ đã được giảm thiểu thông tin cá nhân.

### So sánh theo nhóm và theo thời gian

Số trung bình có thể che một nhóm bị ảnh hưởng mạnh. Khi cần kiểm tra theo ngôn ngữ, loại thiết bị hay phương thức truy cập, dùng cách thu thập phù hợp và hạn chế dữ liệu. Không bổ sung theo dõi nhạy cảm chỉ vì muốn có dashboard chi tiết hơn.

Theo dõi đủ dài cho hệ quả xuất hiện, chẳng hạn hết dùng thử, kỳ thanh toán tiếp theo hoặc lúc người dùng muốn hủy. Nhóm đăng ký hôm qua chưa đủ điều kiện để đánh giá tranh chấp sau một chu kỳ dài.

### Đặt điều kiện dừng có người nhận việc

Trước phát hành, thống nhất:

- Tình huống nghiêm trọng nào cần dừng hoặc khôi phục phiên bản trước ngay khi được xác minh.
- Mức tăng nào của chỉ số bảo vệ cần điều tra, với mẫu số tối thiểu và cửa sổ quan sát phù hợp.
- Ai nhận cảnh báo, ai có quyền tắt và ai phụ trách khắc phục cho người đã bị ảnh hưởng.
- Cách xác nhận hệ quả đã dừng, không chỉ xác nhận nút tắt hoạt động.

Ngưỡng cần dựa vào mức rủi ro, dữ liệu nền và năng lực phản ứng của sản phẩm, không sao chép một con số chung. Không đợi đủ ý nghĩa thống kê khi đã xác minh một lỗi nghiêm trọng cần bảo vệ người dùng.

Thử nghiệm A/B chỉ nên so sánh những phương án đã vượt qua yêu cầu an toàn và minh bạch. Không cố ý giữ một biến thể đã biết gây hại làm nhóm đối chứng chỉ để đo lợi ích kinh doanh của việc sửa lỗi.

## 10. Sản phẩm mẫu: sửa luồng dùng thử từ phát hiện đến nghiệm thu

Toàn bộ dữ liệu sau là giả định phục vụ học tập, không phải số liệu của doanh nghiệp thật.

Một ứng dụng đổi màn hình đăng ký. Ở bản mới, thông tin thu tiền sau dùng thử bị chuyển sang liên kết mở rộng; nhãn nút chỉ còn “Tiếp tục”. Đường hủy vẫn tồn tại nhưng bị đặt dưới nhiều mục chào mời. Đội tăng trưởng được đánh giá theo số lượt bắt đầu dùng thử, trong khi chi phí hỗ trợ thuộc đội khác.

Hai đợt phát hành liên tiếp có số liệu:

| Chỉ số | Đợt trước | Đợt sau |
|---|---:|---:|
| Phiên đủ điều kiện thấy màn hình đăng ký | 10.000 | 10.000 |
| Lượt bắt đầu dùng thử | 1.400 | 1.700 |
| Tài khoản đã tới lần thu tiền đầu, sau thời gian theo dõi tương đương | 1.000 | 1.200 |
| Trong nhóm trên, tài khoản phản ánh bị thu tiền ngoài kỳ vọng | 20 | 72 |

Tỷ lệ bắt đầu dùng thử tăng từ 14% lên 17%: tăng 3 điểm phần trăm, tương đương khoảng 21,4% so với mức ban đầu. Tỷ lệ phản ánh trong nhóm đã đến lần thu tiền tăng từ 2% lên 6%: tăng 4 điểm phần trăm. Hai chỉ số sử dụng mẫu số khác nhau, không cộng trừ trực tiếp với nhau.

Đây là hai đợt liên tiếp, không phải thí nghiệm ngẫu nhiên. Chưa thể khẳng định thay đổi giao diện gây ra toàn bộ chênh lệch; nguồn truy cập, mùa vụ và cách ghi nhận có thể khác. Tuy vậy, thông tin trọng yếu bị che cùng phản ánh thu tiền ngoài kỳ vọng là đủ để điều tra và giảm hại, không phải lý do trì hoãn chờ chứng minh hoàn hảo.

**Phân tích ba lớp:**

- Dark patterns có dấu hiệu ở việc che điều kiện thu tiền, nhãn hành động thiếu nghĩa và cản trở hủy. Cần kiểm tra trực tiếp hành trình và hiểu biết, không chỉ nhìn số lượt bấm.
- Xung đột lợi ích nằm ở cơ chế thưởng chỉ tính bắt đầu dùng thử trong khi đội khác chịu hậu quả. Động lực đó có thể tái tạo vấn đề dù sửa màn hình một lần.
- Tác hại có thể gồm mất tiền ngoài kỳ vọng, thời gian đòi lại, căng thẳng và mất lòng tin. Chưa có dữ liệu định lượng mọi tác hại, phải ghi là khả năng cần kiểm chứng chứ không tự nhận đã đo được.

**Hướng xử lý hợp lý:** ngừng mở rộng bản có vấn đề; khôi phục thông tin trọng yếu và đường hủy rõ ràng; kiểm tra nhóm bị ảnh hưởng để hỗ trợ, hoàn hoặc sửa khoản thu theo quy trình được phê duyệt; sửa cách đánh giá đội; kiểm chứng lại khả năng hiểu trước khi mở rộng. Sau đó chỉ thử nghiệm giữa các cách trình bày rõ ràng, với chỉ số hoàn thành mục tiêu và rào chắn được thống nhất.

Không thể chỉ tính “thu thêm bao nhiêu trừ hoàn tiền bao nhiêu” rồi kết luận thiết kế đáng giữ. Cách tính đó bỏ qua người không nhận ra vấn đề, chi phí thời gian và quyền lựa chọn mà sản phẩm có trách nhiệm bảo vệ.

### Đầu ra hoàn chỉnh: quyết định phát hành và hợp đồng hành vi

Để biến kết luận trên thành việc có thể giao, nhóm lập bộ yêu cầu sửa sau. Các điều kiện cụ thể tiếp theo cũng là giả định học tập: dịch vụ bán trực tiếp trên web, dùng thử 7 ngày, sau đó 99.000 đồng mỗi tháng đã gồm thuế; hủy gia hạn trong tài khoản; hủy dùng thử trước hạn thì không phát sinh khoản thu. Mốc kết thúc dùng thử được lưu cùng múi giờ và hiển thị trước xác nhận; các quy tắc này không áp dụng mặc nhiên cho mọi dịch vụ.

**Quyết định:** Không mở rộng giao diện đang che thông tin. PM chịu trách nhiệm sửa phạm vi và tiêu chí; thiết kế sửa nội dung/lối thoát; kỹ thuật sửa trạng thái đăng ký và hủy; QA kiểm tra bảng dưới; hỗ trợ tiếp nhận người đã bị ảnh hưởng theo quy trình được duyệt. Người rà soát chất lượng không trực tiếp nhận thưởng theo số dùng thử có quyền chặn phát hành nếu còn tiêu chí không đạt. Trong tình huống này, không miễn trừ tiêu chí về thu tiền, quyền từ chối hay trạng thái hủy để kịp lịch.

| Mã | Given: điều kiện đầu | When: hành động | Then: kết quả bắt buộc và bằng chứng kiểm tra |
|---|---|---|---|
| AC-01 | Tài khoản đủ điều kiện, chưa đăng ký | Mở bước xác nhận dùng thử | Thấy cùng bước: “Dùng thử 7 ngày”, “Sau đó 99.000 đồng/tháng, đã gồm thuế”, mốc bắt đầu thu theo ngày, giờ, múi giờ và đường hủy; đọc được bằng trình đọc màn hình và cỡ chữ lớn |
| AC-02 | Đang ở bước AC-01, chưa chọn tiếp thị | Xem hoặc bỏ qua tiếp thị | Tiếp thị là tùy chọn riêng, mặc định chưa chọn; không làm thay đổi quyền dùng thử; không tự thêm phí hay sản phẩm khác |
| AC-03 | Chưa gửi yêu cầu đăng ký | Chọn “Chưa đăng ký” hoặc quay lại | Không tạo đăng ký, không thu tiền và không làm mất bản nháp không liên quan; có thể kiểm tra trạng thái tài khoản vẫn là chưa đăng ký |
| AC-04 | Các điều kiện thu phí đã hiển thị | Chọn “Bắt đầu dùng thử, sau đó 99.000 đồng/tháng” | Tạo đúng một đăng ký; hiển thị trạng thái dùng thử, mốc thu đầu, cách hủy và gửi xác nhận trong tài khoản; trạng thái khớp hệ thống thanh toán |
| AC-05 | Dùng thử còn hạn, chưa có khoản thu và đồng hồ hệ thống xác định thao tác hủy trước mốc thu | Mở quản lý gói và xác nhận hủy | Không phải qua chuỗi chào mời bắt buộc; hiển thị “Đã tắt gia hạn”, dùng đến mốc kết thúc dùng thử và “Không có khoản thu tiếp theo”; trạng thái thanh toán xác nhận đã tắt gia hạn |
| AC-06 | Mất kết nối sau khi đã gửi đăng ký hoặc hủy | Người dùng quay lại hay thử lại | Hiển thị “Đang kiểm tra trạng thái” khi chưa có kết quả; đối soát yêu cầu cũ trước khi tạo hành động mới, không tạo đăng ký trùng; chỉ báo thành công khi có xác nhận và luôn có đường hỗ trợ |
| AC-07 | Khoản thu đã được ghi nhận trước khi yêu cầu hủy có hiệu lực | Người dùng hủy gia hạn | Xác nhận việc tắt lần gia hạn sau, ghi rõ quyền dùng còn lại và khoản đã thu; không hứa hoàn tiền tự động, cung cấp đường yêu cầu xem xét theo chính sách được duyệt |

**Hành trình đầu-cuối để nghiệm thu:** Dùng tài khoản thử chưa đăng ký, đọc điều kiện ở AC-01, từ chối tiếp thị ở AC-02 rồi xác nhận AC-04. Kiểm tra một đăng ký duy nhất, mở lại quản lý gói, hủy trước hạn theo AC-05 và đối soát trạng thái thanh toán. QA chạy thêm các nhánh AC-03, AC-06 và AC-07 bằng dữ liệu thử, không tạo khoản thu thật để chứng minh giao diện rõ ràng.

**Ba lựa chọn thiết kế và lý do:**

1. **Thông tin đặt tại điểm cam kết:** Giá, chu kỳ và mốc thu xuất hiện cùng nút xác nhận để người dùng quyết định đúng lúc; điều khoản ở trang khác chỉ là bổ sung, không thay thế.
2. **Tách lựa chọn độc lập:** Từ chối tiếp thị không ảnh hưởng dùng thử, và hủy không phụ thuộc chấp nhận chào mời. Điều này loại bỏ cơ chế ép buộc thay vì chỉ thêm lời giải thích.
3. **Trạng thái trung thực, kiểm chứng được:** Đối soát đăng ký/hủy với bên thanh toán ngăn việc báo “đã hủy” khi thực tế vẫn gia hạn; lời xác nhận phải chỉ rõ quyền còn lại và nghĩa vụ còn tồn tại.

**Ngoại lệ cần quyết định trước:** Nếu hủy đúng lúc khoản thu đang được xử lý, hiển thị trạng thái đang xác minh, chặn các lần gia hạn chưa xử lý theo khả năng hệ thống và đưa kết quả đối soát vào tài khoản; không hứa rằng khoản đang xử lý đã bị hủy. Nếu mua qua một kênh khác, đây là ca ngoài phạm vi bán trực tiếp: phải chỉ rõ kênh quản lý và không xác nhận đã hủy chỉ vì người dùng mở liên kết sang kênh đó.

**Kiểm chứng và theo dõi:** Nghiên cứu bằng câu hỏi mở về số tiền, chu kỳ, mốc thu và cách hủy, kết hợp nhiệm vụ tìm đường từ chối. Cổng phát hành của ví dụ yêu cầu tất cả AC đạt và không còn hiểu nhầm trọng yếu chưa xử lý; phát hiện từ mẫu nhỏ dùng để sửa, không suy ra tỷ lệ an toàn cho toàn bộ người dùng. Sau khi đạt, phát hành giới hạn và theo dõi nhóm đủ thời gian đến lần thu đầu như bảng dữ liệu đã nêu. PM nhận báo cáo hằng ngày trong giai đoạn giới hạn; nếu xác minh có thu trùng hoặc hệ thống báo đã hủy nhưng vẫn gia hạn do lỗi luồng, người vận hành tắt mở rộng ngay và mở xử lý ảnh hưởng, không chờ đủ mẫu thống kê.

## 11. Mẫu ghi nhận rủi ro ngắn gọn

Có thể dùng cấu trúc sau trong hồ sơ yêu cầu sản phẩm hoặc sổ theo dõi rủi ro:

```text
Quyết định người dùng đang đưa ra:
Mục tiêu và kỳ vọng hợp lý của họ:
Thiết kế hoặc cơ chế đang được xem xét:
Bên hưởng lợi / bên chịu rủi ro:
Cơ chế gây hiểu nhầm hoặc gây hại:
Bằng chứng đã có / điều còn chưa biết:
Nhóm và giai đoạn có thể bị ảnh hưởng:
Mức nghiêm trọng, phơi nhiễm, khả năng khắc phục:
Biện pháp loại bỏ hoặc giảm hại:
Tiêu chí nghiệm thu và cách kiểm chứng:
Chỉ số bảo vệ / điều kiện dừng:
Người chịu trách nhiệm / người quyết định:
Hạn xử lý / thời điểm xem lại:
Rủi ro còn lại và lý do chấp nhận, nếu có:
```

Ưu tiên loại bỏ nguyên nhân trước khi chỉ thêm lời cảnh báo. Nếu tính năng không cần công khai dữ liệu, bỏ mặc định công khai tốt hơn là giữ nó rồi thêm một đoạn chữ nhỏ. Nếu xếp hạng bị lệch do thưởng theo hoa hồng, thêm dòng “chúng tôi quan tâm đến bạn” không sửa được cơ chế.

## Lỗi thường gặp và cách sửa

| Lỗi: biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Kết luận “không thao túng vì vẫn có nút hủy” | Chỉ kiểm tra sự tồn tại của nút, bỏ qua việc khó tìm hoặc phải qua chào mời; người muốn hủy vẫn bị cản | Đi hết luồng bằng nhiệm vụ không gợi ý; thay chuỗi chào mời bắt buộc bằng đường xác nhận trực tiếp, kiểm tra cả trạng thái thanh toán |
| Đổ lỗi ý định: “đội không cố tình nên không có rủi ro” | Nhầm thiện chí với kết quả; tác hại tiếp tục trong khi tranh luận động cơ | Ghi điều kiện, cơ chế, hậu quả và bằng chứng; sửa điểm gây hại đã xác minh dù chưa biết ý định thiết kế |
| Chỉ công khai hoa hồng trong điều khoản rồi giữ nhãn “tốt nhất cho bạn” | Nhãn tại điểm quyết định vẫn tạo kỳ vọng khách quan; công khai xa điểm chọn không khắc phục lệch lợi ích | Tách vị trí tài trợ, gắn nhãn ngay cạnh kết quả; công bố tiêu chí xếp hạng thực và giao kiểm tra độc lập với mục tiêu hoa hồng |
| Thấy chuyển đổi tăng thì cho qua kiểm tra hiểu biết | Thưởng chỉ theo số đăng ký làm đội bỏ qua mua nhầm; tổn thất xuất hiện ở kỳ thu tiền hoặc đội hỗ trợ | Đọc chuyển đổi cùng hiểu biết, thu ngoài kỳ vọng và khả năng hủy; chặn phát hành khi vi phạm điều kiện bảo vệ dù doanh thu dự kiến tăng |
| Tính tỷ lệ hủy lỗi trên toàn bộ người dùng hoạt động | Mẫu số không có cùng phơi nhiễm làm tỷ lệ trông nhỏ; tính cả người chưa muốn hủy che khuất vấn đề | Tính trên các yêu cầu hủy duy nhất bắt đầu trong cửa sổ đã định; tách thành công, lỗi xác nhận và chưa rõ trạng thái để không gọi nhầm mọi bỏ dở là lỗi |
| Giữ biến thể đã biết che giá để chạy A/B “cho khách quan” | Dùng nhu cầu đo lường biện minh cho việc tiếp tục gây hại; rủi ro không được giải quyết | Dừng biến thể gây hại, sửa minh bạch trước; chỉ A/B giữa phương án đều đạt tiêu chí và dùng nghiên cứu bằng dữ liệu thử để tìm hiểu nhầm |
| Báo “đã hủy” ngay khi người dùng bấm nút hoặc mở kênh thanh toán khác | Nhầm thao tác giao diện với kết quả cuối; người dùng tin đã dừng nhưng vẫn bị gia hạn | Dùng trạng thái “Đang kiểm tra” khi chưa có xác nhận; đối soát nguồn thanh toán, hiện thời điểm hiệu lực và hướng hỗ trợ nếu kết quả chưa rõ |

## Bài thực hành

Các tình huống sau độc lập và dùng dữ liệu giả định. Làm bài theo thứ tự từ nhận diện đến thiết kế tổng hợp; không cộng dồn các mẫu hoặc số liệu giữa các bài.

### Bài 1. Phân biệt thao túng với ma sát bảo vệ

**Đầu vào:** Ba thiết kế đang được rà soát:

- A: Nút “Xem kế hoạch” thực tế kích hoạt đăng ký trả phí; giá chỉ có trong liên kết mở rộng.
- B: Khi xóa dữ liệu không khôi phục được, ứng dụng giải thích hệ quả và yêu cầu xác nhận một lần; có nút quay lại rõ ràng, không kèm chào mời.
- C: Tính năng tuyên dương được mô tả rõ, nhưng đăng thành tích kèm thời điểm và địa điểm học của trẻ lên trang công khai; nhóm chưa phân tích người ngoài có thể suy ra lịch sinh hoạt.

**Đầu ra:** Lập bảng cho A, B, C gồm nhãn rủi ro hoặc ma sát bảo vệ, bằng chứng quan sát được, điều chưa thể kết luận và một cách sửa hoặc kiểm chứng. Dùng ít nhất hai trong bốn phép kiểm tra ở mục 2, không chỉ gắn nhãn theo số bước.

### Bài 2. Sửa động lực và cơ chế xếp hạng

**Đầu vào:** Một nền tảng đặt dịch vụ gọi danh sách là “Phù hợp nhất cho bạn”, nhưng thứ tự chỉ theo hoa hồng. Nhãn tài trợ nằm trong điều khoản chung; đội xếp hạng nhận thưởng theo hoa hồng, đội hỗ trợ xử lý khiếu nại. Chưa có dữ liệu chứng minh người mua đã mất tiền.

**Đầu ra:** Lập bản đồ ít nhất ba bên với lợi ích/rủi ro; nêu hai thay đổi quản trị hoặc cơ chế, không chỉ đổi màu nhãn; viết hai tiêu chí Given–When–Then để QA kiểm tra; phân biệt điều đã có bằng chứng với hậu quả còn là giả thuyết.

### Bài 3. Xử lý trạng thái hủy và chỉ số chưa rõ

**Đầu vào:** Trong 7 ngày có 100 yêu cầu hủy duy nhất, mỗi yêu cầu đã được theo dõi đủ 24 giờ: 80 xác nhận thành công, 5 xác nhận lỗi, 15 chưa đối soát được. QA còn tái hiện được một ca giao diện báo “Đã hủy” trong khi nguồn thanh toán vẫn bật gia hạn do lỗi xử lý. Đây là lỗi đã xác minh, không chỉ là phản ánh chưa kiểm tra.

**Đầu ra:** Tính tỷ lệ chưa xác nhận thành công trong 24 giờ, tỷ lệ lỗi xác nhận và tỷ lệ chưa rõ trạng thái, ghi mẫu số; giải thích vì sao không gọi cả 20 ca là lỗi đã xác minh. Viết một AC cho nhánh mất kết nối, chọn hành động phát hành trước mắt và giao vai trò xử lý; không cần đợi kiểm định thống kê để quyết định có giảm hại hay không.

### Bài 4. Thiết kế tổng hợp cho ứng dụng quản lý công việc

**Đầu vào:**

Một ứng dụng quản lý công việc có bản miễn phí và bản trả phí. Các dữ kiện giả định:

1. Khi bật nhắc việc, người dùng đồng thời được đánh dấu đồng ý nhận tin tiếp thị; hai mục nằm trong một câu dài.
2. Thông báo mặc định hiển thị toàn bộ nội dung nhiệm vụ trên màn hình khóa.
3. Nút hủy gói trả phí nằm trong tài khoản, nhưng trước khi xác nhận người dùng phải qua ba màn hình đề nghị ở lại; không có nút bỏ qua chung.
4. Đội phụ trách chỉ được đánh giá theo số người bật nhắc việc và số người giữ gói trong tuần đầu.
5. Chưa có nghiên cứu về khả năng hiểu, cũng chưa theo dõi các lần hủy thất bại.

**Đầu ra cần nộp:**

- Phân loại những vấn đề nào thuộc thiết kế thao túng, xung đột lợi ích hoặc tác hại ngoài ý muốn. Một vấn đề có thể có nhiều nhãn.
- Viết hai chuỗi nguyên nhân gây hại và chỉ ra điều gì mới là giả thuyết.
- Chọn ba thay đổi cần ưu tiên, nêu lý do theo mức nghiêm trọng, phơi nhiễm và khả năng khắc phục.
- Viết ít nhất bốn tiêu chí nghiệm thu, một chỉ số kết quả và hai chỉ số bảo vệ có mẫu số rõ ràng.
- Đề xuất cách kiểm chứng mà không buộc người dùng tiếp tục chịu một thiết kế đã biết gây hại.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Bài 1

| Ca | Nhận định và bằng chứng | Điều chưa biết; cách xử lý |
|---|---|---|
| A | Có cơ chế thao túng: nhãn không khớp việc đăng ký và che thông tin giá, vi phạm phép kiểm tra hiểu được | Chưa đo quy mô mua nhầm; đổi nhãn nêu đăng ký, hiện giá/chu kỳ trước cam kết, kiểm thử câu hỏi mở và đường từ chối trước phát hành |
| B | Ma sát bảo vệ có lý do: xác nhận hậu quả không đảo ngược và cho quay lại, phù hợp tương xứng và kiểm soát được | Chưa kiểm tra người dùng công nghệ hỗ trợ có hoàn tất được không; kiểm thử nhiệm vụ thay vì xóa bước xác nhận chỉ để giảm số lần bấm |
| C | Có đường dẫn đến tác hại ngoài ý muốn dù mô tả rõ: kết hợp địa điểm/thời điểm có thể lộ lịch sinh hoạt | Chưa chứng minh có sự cố thực hay thao túng; bỏ dữ liệu không cần công khai, mặc định riêng tư phù hợp và rà soát tác động tới trẻ/người liên quan |

Phân loại dựa trên cơ chế và hệ quả: nhiều bước không tự động là thao túng, còn thông tin rõ không tự động loại bỏ mọi tác hại.

### Bài 2

- **Bản đồ bên:** Người mua muốn phù hợp nhưng có thể hiểu sai tính khách quan; nhà cung cấp muốn tiếp cận công bằng nhưng bị đẩy xuống theo hoa hồng; nền tảng và đội xếp hạng hưởng hoa hồng còn đội hỗ trợ nhận chi phí khiếu nại. Xung đột cấu trúc đã có bằng chứng, thiệt hại tiền bạc cụ thể chưa được đo.
- **Thay đổi 1:** Tách vùng tài trợ khỏi kết quả xếp theo nhu cầu; mô tả rõ yếu tố xếp hạng và không gọi danh sách thuần hoa hồng là “phù hợp nhất”. Cách này sửa cơ chế chứ không chỉ chuyển nhãn vào chỗ dễ thấy.
- **Thay đổi 2:** Đánh giá đội bằng chất lượng hoàn thành giao dịch cùng chỉ số hiểu biết/khiếu nại; giao người rà soát không chịu thưởng theo hoa hồng quyền kiểm tra và chặn nhãn sai. Cách này giảm động lực tái tạo thiết kế gây hiểu nhầm.
- **AC 1:** Given kết quả là tài trợ, When xuất hiện trên danh sách và trong chế độ trình đọc màn hình, Then nhãn “Tài trợ” có thể tiếp cận ngay tại kết quả trước khi chọn, không phải mở điều khoản mới thấy.
- **AC 2:** Given người dùng chọn sắp theo độ phù hợp và bộ dữ liệu thử cố định các yếu tố phù hợp, When chỉ thay mức hoa hồng, Then thứ tự kết quả tự nhiên không đổi; nếu có vị trí tài trợ, nó nằm ở vùng đã gắn nhãn riêng. QA cần đối soát cấu hình và kết quả, không chỉ nhìn ảnh màn hình.

### Bài 3

- Chưa xác nhận thành công trong 24 giờ: `(5 + 15) / 100 = 20%`; lỗi xác nhận: `5 / 100 = 5%`; chưa rõ trạng thái: `15 / 100 = 15%`. Đơn vị là yêu cầu duy nhất đã đủ cửa sổ theo dõi; không cộng riêng ca QA vào mẫu số vận hành. Nhóm chưa rõ cần đối soát, chưa thể kết luận tất cả hủy thất bại.
- **AC:** Given đã gửi yêu cầu hủy rồi mất kết nối, When mở lại quản lý gói, Then hiển thị trạng thái đang xác minh, tra cứu lại yêu cầu cũ, chỉ báo đã hủy khi nguồn thanh toán xác nhận tắt gia hạn và hiển thị thời điểm hiệu lực; thử lại không tạo yêu cầu gây trạng thái mâu thuẫn.
- Dừng mở rộng luồng có xác nhận sai, sửa hoặc quay về luồng an toàn đã kiểm chứng. Kỹ thuật/vận hành đối soát và ngăn khoản gia hạn có thể ngăn được; hỗ trợ tiếp nhận người bị ảnh hưởng theo quy trình; PM chịu trách nhiệm quyết định phạm vi và QA kiểm tra lại ca lỗi cùng nhánh khôi phục. Lỗi báo thành công sai đã xác minh là căn cứ giảm hại, không cần chờ tỷ lệ đạt ngưỡng thống kê.

### Bài 4

Không có một thứ tự ưu tiên duy nhất đúng nếu chưa biết mức nhạy cảm của nội dung và mức phơi nhiễm. Một phương án có lập luận tốt nên nhận ra:

- Gộp tiếp thị vào nhắc việc làm lựa chọn không còn độc lập; cần tách quyết định và kiểm chứng khả năng hiểu.
- Hiện toàn bộ nội dung ra màn hình khóa có đường gây lộ thông tin rõ ràng, nhưng chưa đủ bằng chứng để nói đã xảy ra sự cố. Cần mặc định phù hợp và quyền kiểm soát nội dung.
- Chuỗi chào mời bắt buộc làm tăng gánh nặng hủy; cần đường hoàn tất trực tiếp, không xóa quyền truy cập ngoài điều kiện đã thông báo.
- Cơ chế thưởng có thể khuyến khích gộp đồng ý và cản trở hủy; sửa giao diện mà không sửa mục tiêu có nguy cơ tái diễn.
- Thiếu dữ liệu không đồng nghĩa không có hại; cần vừa sửa điểm đã xác định vừa thu thập bằng chứng tối thiểu cần thiết.

**Hai chuỗi nguyên nhân mẫu:** Gộp đồng ý tiếp thị vào bật nhắc việc → người muốn nhắc việc bị ghi nhận nhận tiếp thị → có thể nhận nội dung ngoài kỳ vọng; việc gộp đã được mô tả, quy mô người bị ảnh hưởng chưa đo. Hiện nội dung nhiệm vụ ở màn hình khóa → người ở gần có thể đọc thông tin nhạy cảm → có thể gây lộ thông tin; đây là đường gây hại cần chặn, chưa phải sự cố đã chứng minh.

**Một thứ tự ưu tiên có điều kiện:** Với giả định có nhiệm vụ nhạy cảm và các mặc định áp dụng rộng, ưu tiên ẩn nội dung mặc định vì tiết lộ khó thu hồi; tách tiếp thị để chấm dứt gộp lựa chọn; bỏ chào mời bắt buộc và xác minh hủy để khôi phục quyền dừng nghĩa vụ. Nếu đã có bằng chứng thu tiền tiếp sau hủy thất bại, nâng việc hủy lên xử lý ngay. Song song, thay mục tiêu thưởng chỉ theo bật nhắc/giữ gói tuần đầu vì nếu giữ động lực cũ, các lỗi dễ quay lại.

**Bốn AC có thể kiểm tra:** (1) Given chưa chọn tiếp thị, When bật nhắc việc, Then nhắc việc hoạt động còn tiếp thị vẫn tắt. (2) Given cài mới với mặc định an toàn, When có nhắc việc lúc khóa màn hình, Then không hiện nội dung nhiệm vụ; người dùng có thể đổi mức hiển thị trong cài đặt. (3) Given muốn hủy, When mở quản lý gói, Then có đường xác nhận trực tiếp không buộc xem lời mời giữ gói. (4) Given nguồn thanh toán xác nhận tắt gia hạn, When xem tài khoản, Then thấy trạng thái và thời điểm hiệu lực chính xác; nếu chưa xác nhận thì không hiện “Đã hủy”.

**Chỉ số kết quả:** Trong nhóm nhiệm vụ có nhắc việc và đến hạn trong 7 ngày, lấy số nhiệm vụ được đánh dấu hoàn thành trước hạn chia cho tổng số nhiệm vụ của chính nhóm đó; đây là tín hiệu hoàn thành, không tự chứng minh nhắc việc gây ra kết quả. **Hai chỉ số bảo vệ:** số người nói đã bật tiếp thị ngoài kỳ vọng chia cho số người có trả lời hợp lệ trong mẫu khảo sát ngay sau lựa chọn; và số yêu cầu hủy duy nhất có lỗi được xác nhận trong 24 giờ chia cho số yêu cầu hủy duy nhất bắt đầu trong tuần, mỗi yêu cầu đã theo dõi đủ 24 giờ. Ghi cách lấy mẫu, tỷ lệ không trả lời và nhóm chưa rõ trạng thái; không diễn giải mẫu khảo sát như toàn bộ người dùng.

Tổ chức kiểm thử bằng dữ liệu giả, nghiên cứu cách hiểu với các phương án rõ ràng, rồi phát hành có kiểm soát khi đạt điều kiện. Không cần cho một nhóm tiếp tục bị gộp đồng ý hoặc cố tình gặp luồng hủy cản trở để chứng minh phương án công bằng hơn là cần thiết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không cần chứng minh ý định xấu mới xử lý một thiết kế gây hiểu nhầm?
2. Một bước xác nhận thêm khi xóa dữ liệu khác chuỗi chào mời khi hủy gói ở điểm nào?
3. Công khai hoa hồng có đủ để tuyên bố mọi kết quả xếp hạng là khách quan không? Vì sao?
4. Nếu không có khiếu nại, nhóm có thể kết luận sản phẩm không gây hại không?
5. Vì sao người mới bắt đầu dùng thử hôm qua chưa phù hợp làm mẫu số cho tỷ lệ phản ánh sau lần thu tiền đầu?
6. Khi nào phải giảm hại ngay thay vì tiếp tục A/B hoặc chờ đủ ý nghĩa thống kê?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Ý định và tác động là hai việc khác nhau. Bằng chứng về nhãn sai, thông tin bị che hoặc quyền từ chối bị cản đã cho phép sửa cơ chế; chờ chứng minh động cơ chỉ kéo dài phơi nhiễm.
2. Xác nhận xóa có mục đích bảo vệ trước hệ quả khó đảo ngược, giải thích rõ và cho quay lại. Chào mời bắt buộc không cần cho việc hủy, làm tăng chi phí rời đi; cần đánh giá tính tương xứng thay vì đếm bước máy móc.
3. Không. Công khai giúp nhận biết xung đột nhưng không sửa tiêu chí xếp hạng hoặc loại bỏ thiên lệch; phải mô tả đúng mục tiêu, tách tài trợ và kiểm tra cơ chế thực tế.
4. Không. Người bị hại có thể không phát hiện, không biết báo ở đâu hoặc bỏ cuộc; cần phối hợp nghiên cứu hiểu biết, kiểm thử hành trình và tín hiệu vận hành thay vì chỉ đếm khiếu nại.
5. Họ chưa đủ thời gian phơi nhiễm với hệ quả cần đo. Mẫu số phải gồm nhóm đã đến mốc thu và đủ cửa sổ theo dõi tương đương; trộn nhóm chưa trưởng thành làm tỷ lệ thấp giả tạo.
6. Khi đã xác minh tác hại nghiêm trọng hoặc vi phạm điều kiện bảo vệ như thu trùng hay xác nhận hủy sai. Dừng hoặc thu hẹp luồng, khắc phục ảnh hưởng rồi chỉ so sánh các phương án đều an toàn/minh bạch; kiểm định thống kê không phải lý do giữ cơ chế đã biết gây hại.

</details>

## Checklist nghiệm thu

- [ ] Với từng điểm thu tiền/cấp quyền/chia sẻ, ghi rõ mục tiêu người dùng, bên hưởng lợi, bên chịu rủi ro và hệ quả quan trọng.
- [ ] Giá, chu kỳ, thời điểm có hiệu lực và nghĩa vụ tiếp theo hiển thị trước cam kết, nhãn nút khớp hành động thật.
- [ ] Từ chối tiếp thị/mua thêm không làm mất quyền dùng tính năng không liên quan; tùy chọn độc lập không tự được bật.
- [ ] Đi hết nhánh đồng ý, từ chối, quay lại, hủy và sửa sai; không còn chuỗi chào mời bắt buộc cản đường hoàn tất.
- [ ] Trạng thái đăng ký/hủy khớp nguồn thanh toán; kiểm thử mất kết nối, gửi lại, khoản thu đang xử lý và kênh mua ngoài phạm vi.
- [ ] Thông tin trọng yếu và đường thoát đọc được trên màn hình nhỏ, cỡ chữ lớn, trình đọc màn hình và bản dịch được hỗ trợ.
- [ ] Có câu hỏi mở kiểm chứng người dùng mô tả được cam kết; ghi mẫu nghiên cứu, hiểu nhầm phát hiện và giới hạn chưa kiểm tra.
- [ ] Xung đột từ hoa hồng/mục tiêu thưởng có biện pháp quản trị cụ thể và người rà soát có quyền chặn, không chỉ dòng công khai chung.
- [ ] Chuỗi gây hại phủ người trực tiếp dùng và người liên quan; mặc định công khai/thông báo không làm lộ dữ liệu không cần thiết.
- [ ] Mỗi chỉ số có tử số, mẫu số, cửa sổ theo dõi và cách khử trùng; nhóm chưa đủ thời gian hoặc chưa rõ kết quả được báo riêng.
- [ ] Điều kiện dừng nêu sự kiện kích hoạt, người nhận cảnh báo, quyền tắt, cách đối soát và người xử lý ảnh hưởng; không dùng doanh thu để miễn trừ.
- [ ] Bằng chứng kiểm thử dùng dữ liệu giả hoặc đã giảm thiểu thông tin; không giữ biến thể đã biết gây hại làm đối chứng.

## Kết luận

Một lựa chọn chỉ có giá trị khi người dùng hiểu điều mình chọn, có thể từ chối và có quyền kiểm soát hệ quả. Dark patterns làm lệch lựa chọn; xung đột lợi ích tạo động lực duy trì sự lệch đó; tác hại ngoài ý muốn nhắc rằng thiện chí chưa đủ để bảo đảm kết quả tốt.

Vai trò của người quản lý sản phẩm là đưa các rủi ro này từ nhận xét chung thành yêu cầu cụ thể: xác định ai chịu tác động, mô tả cơ chế gây hại, đặt giới hạn không được vượt qua, giao người chịu trách nhiệm và theo dõi sau ra mắt. Tăng trưởng bền vững đến từ giá trị người dùng thật sự lựa chọn, không phải từ những hành động họ không hiểu hoặc không thể dễ dàng đảo ngược.

## Tài liệu tham khảo

- [FTC, Bringing Dark Patterns to Light (2022)](https://www.ftc.gov/reports/bringing-dark-patterns-light). Báo cáo chính thức để tra các cơ chế che thông tin, cản hủy, quảng cáo gây nhầm và tác động tới lựa chọn người tiêu dùng.
- [OECD, Dark commercial patterns (2022)](https://www.oecd.org/en/publications/dark-commercial-patterns_44f5e846-en.html). Tra định nghĩa làm việc, bằng chứng về mức phổ biến/tác hại và cách nhìn thiết kế lựa chọn trong bối cảnh bảo vệ người tiêu dùng.
- [EDPB, Guidelines 03/2022 on deceptive design patterns in social media platform interfaces, Version 2.0](https://www.edpb.europa.eu/documents/guideline/guidelines-032022-on-deceptive-design-patterns-in-social-media-platform_en). Hướng dẫn chính thức để rà soát thiết kế gây hiểu nhầm trong vòng đời tài khoản mạng xã hội và lựa chọn dữ liệu cá nhân; phạm vi GDPR của tài liệu không tự động áp dụng cho mọi sản phẩm/thị trường.
