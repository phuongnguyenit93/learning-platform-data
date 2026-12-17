# Phân biệt hành trình khách hàng, user flow và service blueprint

> **Trọng tâm bài học:** Chọn hành trình khách hàng để tìm vấn đề trong trải nghiệm, user flow để làm rõ nhiệm vụ và service blueprint để kiểm tra khả năng cung cấp dịch vụ. **Nguyên tắc cốt lõi:** Chọn công cụ theo câu hỏi cần ra quyết định, giữ ranh giới giữa bằng chứng và giả định, rồi liên kết trải nghiệm với tương tác và trách nhiệm vận hành thay vì coi ba bản đồ là ba tên gọi thay thế nhau.

## Mục tiêu học tập

- Phân biệt ba công cụ theo góc nhìn, đơn vị mô tả và quyết định mà mỗi công cụ hỗ trợ.
- Xác định vai trò, mục tiêu, bối cảnh và điểm đầu–cuối trước khi chọn phạm vi bản đồ.
- Thiết kế user flow có quyết định, trạng thái chờ và đường phục hồi thay vì chỉ liệt kê màn hình.
- Liên kết hành động khách hàng với frontstage, backstage, hệ thống hỗ trợ và người nhận bàn giao trong blueprint.
- Kiểm chứng một cơ hội cải tiến bằng nguồn bằng chứng phù hợp, tiêu chí nghiệm thu và cặp số đo kết quả–bảo vệ.

Một khách hàng có thể đặt hàng trên ứng dụng trong hai phút nhưng vẫn trải qua một dịch vụ tệ: họ không biết phí giao trước khi chọn món, nhận hàng muộn và phải nhắc lại vấn đề cho nhiều nhân viên hỗ trợ. Nếu nhóm sản phẩm chỉ vẽ các màn hình đặt hàng, hai phút thao tác có thể rất rõ, còn phần lớn vấn đề vẫn nằm ngoài bản vẽ.

Hành trình khách hàng, user flow và service blueprint giúp nhìn cùng một trải nghiệm ở ba góc độ khác nhau. Phân biệt chúng giúp người làm quản lý sản phẩm chọn đúng vấn đề, kiểm chứng giả thuyết, phân công cải tiến và đo kết quả thay vì tạo thêm tài liệu mà không thay đổi trải nghiệm.

## 1. Ba câu hỏi dẫn đến ba loại bản đồ

| Công cụ | Câu hỏi chính | Đơn vị được mô tả | Kết quả thường dùng để làm gì? |
|---|---|---|---|
| Hành trình khách hàng, thường gọi là customer journey map khi được biểu diễn thành bản đồ | Khách hàng đang cố đạt điều gì, trải qua những gì và vướng ở đâu trong một bối cảnh cụ thể? | Các giai đoạn, hành động, điểm chạm, nhu cầu và trải nghiệm theo thời gian | Xác định vấn đề và cơ hội cải thiện trải nghiệm xuyên kênh |
| User flow | Người dùng đi qua những hành động, quyết định và trạng thái nào để hoàn thành một nhiệm vụ? | Một nhiệm vụ có điểm vào, nhánh lựa chọn và kết quả | Thiết kế, trao đổi và kiểm thử logic tương tác |
| Service blueprint | Tổ chức phải phối hợp những gì để tạo ra trải nghiệm mà khách hàng nhìn thấy? | Mối liên hệ giữa hành động khách hàng, tương tác nhìn thấy, công việc phía sau và quy trình hỗ trợ | Làm rõ phụ thuộc vận hành, điểm bàn giao và nguyên nhân khiến dịch vụ không thực hiện được lời hứa |

Có thể nhớ bằng ba câu ngắn:

- **Hành trình khách hàng:** trải nghiệm tổng thể từ phía khách hàng.
- **User flow:** đường hoàn thành một nhiệm vụ từ phía người dùng.
- **Service blueprint:** cách dịch vụ được cung cấp qua nhiều vai trò và hệ thống.

Ba công cụ có vùng giao nhau. Một user flow có thể nằm trong một giai đoạn của hành trình; một service blueprint có thể dùng các hành động trong hành trình làm trục thời gian. Tuy nhiên, chúng không phải ba mức phóng to liên tiếp của cùng một sơ đồ. Mỗi công cụ chọn một góc nhìn và trả lời một loại câu hỏi riêng.

### Phân biệt thêm ba thuật ngữ

**Khách hàng và người dùng có thể là hai người khác nhau.** Với phần mềm quản lý nhân sự, doanh nghiệp hoặc người phụ trách mua sắm có thể là khách hàng trả tiền, còn nhân viên là người dùng thường xuyên. Hành trình mua và gia hạn của người mua không thể thay thế cho luồng xin nghỉ phép của nhân viên.

**Hành trình và bản đồ hành trình cũng khác nhau.** Hành trình là những gì thực sự xảy ra. Bản đồ là mô hình được nhóm xây dựng từ một phần bằng chứng, trong một phạm vi đã chọn. Bản đồ có thể thiếu, sai hoặc lỗi thời.

**User journey và user flow không đồng nghĩa.** Một bản đồ hành trình người dùng cũng có thể mô tả mục tiêu, bối cảnh, cảm xúc và điểm đau theo thời gian, nhưng tập trung vào vai trò sử dụng sản phẩm. User flow tập trung vào đường thực hiện nhiệm vụ và các nhánh quyết định. Khi một nhóm dùng tên gọi khác nhau, hãy kiểm tra câu hỏi và nội dung của bản đồ thay vì chỉ nhìn nhãn.

## 2. Tình huống xuyên suốt: đặt bữa trưa đến văn phòng

Trong bài, ta dùng một dịch vụ **giả định** cho phép đặt bữa trưa giao đến văn phòng qua ứng dụng. Nhân vật Linh cần có bữa trưa đúng giờ để kịp lịch làm việc buổi chiều. Đây là ví dụ học tập, không phải kết quả nghiên cứu khách hàng của một doanh nghiệp thật.

Phạm vi được chọn:

- Vai trò: Linh vừa là người đặt, người trả tiền và người nhận.
- Bối cảnh: lần đầu đặt một bữa trưa đến văn phòng.
- Mục tiêu: nhận được bữa ăn phù hợp trong khoảng thời gian đã hẹn, với tổng chi phí đã biết trước.
- Điểm bắt đầu của hành trình: nhận ra mình cần một cách chuẩn bị bữa trưa phù hợp lịch làm việc.
- Điểm kết thúc: đã nhận và dùng bữa, đồng thời biết cách giải quyết nếu đơn gặp vấn đề.
- Phạm vi của user flow minh họa: từ bắt đầu đặt một bữa đến có kết quả xác nhận đơn hoặc một kết thúc thay thế rõ ràng.
- Phạm vi của blueprint minh họa: từ kiểm tra khả năng phục vụ đến giao bữa và xử lý sự cố.

Các chi tiết như cách hiển thị phí, quy tắc giữ món, trạng thái thanh toán và cách giao hàng đều là giả định để minh họa. Khi áp dụng cho sản phẩm thật, nhóm phải xác minh chúng với nghiên cứu, dữ liệu và người vận hành.

Việc ghi phạm vi ngay từ đầu giúp tránh ba loại nhầm lẫn: so sánh khách mua lần đầu với khách đặt lại, trộn nhiều vai trò trong một bản đồ, và coi mọi bước ngoài ứng dụng là không liên quan đến sản phẩm.

## 3. Hành trình khách hàng: nhìn trải nghiệm từ mục tiêu của khách hàng

### 3.1. Nội dung cốt lõi

Bản đồ hành trình khách hàng thể hiện một người hoặc một nhóm khách hàng cụ thể trải qua các giai đoạn để đạt một kết quả trong một bối cảnh. Nó thường chứa:

1. **Vai trò, mục tiêu và bối cảnh:** ai đang làm gì, vì sao việc đó quan trọng, dưới những ràng buộc nào.
2. **Các giai đoạn:** những chặng có ý nghĩa với khách hàng, không nhất thiết trùng với phòng ban hoặc màn hình.
3. **Hành động:** điều khách hàng thực hiện, kể cả bên ngoài sản phẩm.
4. **Điểm chạm và kênh:** nơi khách hàng tương tác hoặc tiếp nhận thông tin.
5. **Câu hỏi, kỳ vọng và khó khăn:** điều họ cần hiểu, tin tưởng hoặc hoàn thành ở từng chặng.
6. **Trải nghiệm và cảm xúc:** điều được quan sát hoặc được khách hàng thuật lại, có ghi rõ mức độ chắc chắn.
7. **Bằng chứng và cơ hội:** dữ liệu hỗ trợ nhận định và vấn đề có thể kiểm chứng tiếp.

**Kênh** là phương tiện hoặc môi trường tương tác, chẳng hạn ứng dụng, website, điện thoại hay điểm nhận hàng. **Điểm chạm** là lần tiếp xúc cụ thể trong bối cảnh đó, chẳng hạn đọc phí giao trên trang xác nhận, nhận tin báo đơn bị trễ hoặc trao đổi với nhân viên hỗ trợ qua điện thoại. Một kênh có nhiều điểm chạm.

### 3.2. Ví dụ bản đồ hành trình rút gọn

Toàn bộ bảng dưới đây là giả thuyết minh họa cần kiểm chứng. Những câu trong ngoặc kép là câu hỏi giả định của Linh, không phải trích dẫn phỏng vấn.

| Giai đoạn | Hành động của Linh | Điểm chạm có thể có | Câu hỏi hoặc nhu cầu | Vấn đề cần tìm bằng chứng |
|---|---|---|---|---|
| Nhận ra nhu cầu | Xem lịch làm việc, cân nhắc tự mang cơm hay đặt giao | Lịch cá nhân, lời giới thiệu của đồng nghiệp | “Có cách nào ăn trưa mà không lỡ lịch?” | Những ràng buộc nào khiến khách chọn đặt giao? |
| Tìm hiểu và so sánh | Xem món, khu vực phục vụ, phí và khung giao | Trang giới thiệu, ứng dụng, thông tin chia sẻ | “Có giao đến đây và đúng lúc tôi cần không?” | Khách có đủ thông tin để loại bỏ phương án không phù hợp sớm không? |
| Đặt bữa | Chọn món, nhập địa chỉ, xem tổng tiền và thanh toán | Danh sách món, biểu mẫu, màn hình xác nhận | “Tổng tiền này đã bao gồm mọi khoản chưa?” | Phí hoặc điều kiện phát sinh có gây bất ngờ ở cuối quá trình không? |
| Chờ và nhận | Theo dõi tiến độ, chuẩn bị nhận tại văn phòng | Trạng thái đơn, thông báo, liên hệ với người giao | “Bữa trưa có đến trong khung đã hẹn không?” | Trạng thái có đủ tin cậy để khách sắp xếp thời gian không? |
| Dùng bữa và giải quyết vấn đề | Kiểm tra món, dùng bữa hoặc báo thiếu món | Bao bì, món nhận được, kênh hỗ trợ | “Nếu có vấn đề, ai sẽ chịu trách nhiệm?” | Khách có phải kể lại thông tin hoặc chờ không rõ thời hạn không? |
| Quyết định lần sau | Cân nhắc đặt lại hoặc chọn cách khác | Lịch sử đơn, đánh giá, trí nhớ về trải nghiệm | “Tôi có thể tin dịch vụ này lần sau không?” | Yếu tố nào thực sự ảnh hưởng quyết định quay lại? |

Bảng này cho thấy cơ hội có thể xuất hiện trước khi mở ứng dụng và sau khi thanh toán. Nếu chỉ đo hoàn tất đặt hàng, nhóm sẽ bỏ qua chất lượng giao hàng và khôi phục niềm tin khi có sự cố.

### 3.3. Hành trình không nhất thiết đi thẳng

Khách có thể so sánh nhiều lần, đổi kênh, quay lại giai đoạn trước, bỏ dở rồi tiếp tục. Linh có thể xem món trên website, hỏi đồng nghiệp, rồi đặt bằng ứng dụng. Bản đồ dạng cột dùng để dễ đọc, không có nghĩa mọi người đều đi theo một đường duy nhất.

Khi có khác biệt ảnh hưởng quyết định sản phẩm, nên tách các hành trình thay vì đưa tất cả vào một “khách hàng trung bình”. Ví dụ, đặt một bữa cho bản thân và đặt nhiều suất cho một cuộc họp có thể khác nhau về người phê duyệt, thanh toán, thời hạn và rủi ro.

### 3.4. Hành trình giúp xác định cơ hội, chưa tự chứng minh giải pháp

Nhận định “Linh lo đơn đến trễ” có thể dẫn đến nhiều giả thuyết: lời hứa khung giao chưa rõ, tiến độ hiển thị chậm, quá trình giao thực sự không ổn định hoặc hướng dẫn nhận hàng thiếu thông tin. Không nên đi ngay từ một cảm xúc giả định đến yêu cầu “thêm thông báo”.

Một cách diễn đạt cơ hội tốt hơn là: “Khách cần biết liệu đơn còn đáp ứng khung giờ đã hẹn và có lựa chọn rõ ràng khi khung giờ thay đổi.” Cách viết này giữ nhóm tập trung vào vấn đề trước khi chọn giải pháp.

## 4. User flow: làm rõ đường hoàn thành một nhiệm vụ

### 4.1. Phạm vi và thành phần

User flow mô tả các bước, lựa chọn và trạng thái mà một người dùng đi qua để đạt mục tiêu xác định. Một flow hữu ích thường có:

- **Tác nhân và nhiệm vụ:** ai cần hoàn thành việc gì.
- **Điểm vào:** người dùng bắt đầu từ đâu và đã biết gì.
- **Điều kiện trước:** chẳng hạn đã có địa chỉ được lưu hay chưa.
- **Hành động và trạng thái:** người dùng làm gì, sản phẩm phản hồi ra sao.
- **Điểm quyết định:** điều kiện dẫn đến các nhánh khác nhau.
- **Kết quả:** thành công, không thể phục vụ, hủy chủ động, chờ xử lý hoặc một kết thúc khác có ý nghĩa.
- **Đường phục hồi:** cách người dùng sửa lỗi hoặc tiếp tục sau gián đoạn.

Một nút flow không nhất thiết là một màn hình. “Kiểm tra địa chỉ có được phục vụ” có thể xảy ra ngay trong cùng một biểu mẫu. Ngược lại, một bước “xác thực tài khoản” có thể gồm nhiều màn hình. Nếu gắn giao diện cụ thể vào flow, nhóm đang tạo một dạng screen flow hoặc wireflow; cách đó hữu ích cho thiết kế nhưng không phải yêu cầu bắt buộc của mọi user flow.

### 4.2. Ví dụ luồng đặt bữa rút gọn

Luồng sau chỉ minh họa nhiệm vụ đặt bữa, chưa bao phủ toàn bộ vòng đời giao hàng. Thứ tự kiểm tra và các nhánh cần được điều chỉnh theo quy tắc của sản phẩm thật.

```mermaid
flowchart TD
    A["Bắt đầu đặt một bữa"] --> B["Nhập hoặc chọn địa chỉ"]
    B --> C{"Địa chỉ được phục vụ?"}
    C -- "Không" --> D["Thông báo giới hạn phục vụ"]
    D --> E{"Đổi địa chỉ?"}
    E -- "Có" --> B
    E -- "Không" --> X["Kết thúc: chưa thể đặt"]
    C -- "Có" --> F["Chọn món và khung giao khả dụng"]
    F --> G["Xem món, địa chỉ, khung giao và tổng tiền"]
    G --> H{"Xác nhận đặt?"}
    H -- "Sửa lựa chọn" --> F
    H -- "Dừng" --> Y["Kết thúc: người dùng dừng đặt"]
    H -- "Có" --> I["Thực hiện thanh toán"]
    I --> J{"Kết quả được xác định?"}
    J -- "Thành công" --> K["Hiển thị xác nhận đơn và bước tiếp theo"]
    J -- "Thất bại đã xác nhận" --> L["Giải thích lỗi và cách thử lại hoặc đổi phương thức"]
    L --> G
    J -- "Chưa rõ" --> M["Hiển thị đang kiểm tra và cách theo dõi kết quả"]
```

Nút “đang kiểm tra” là trạng thái chờ, không phải thành công và cũng chưa phải thất bại. Đặc tả chi tiết phải bổ sung cách cập nhật kết quả, cách người dùng quay lại và cách tránh tạo đơn hoặc thanh toán trùng. Không nên dùng một mũi tên “thử lại” cho mọi tình huống chưa biết kết quả.

Ví dụ này cũng chưa thể thay cho toàn bộ yêu cầu sản phẩm. Nhóm còn cần quyết định cách xử lý khi món hết trước lúc xác nhận, khung giao thay đổi, người dùng sửa địa chỉ sau khi chọn món hoặc rời ứng dụng giữa chừng. Các nhánh đó có thể được tách thành flow con để giữ sơ đồ chính dễ đọc.

### 4.3. Phân biệt flow với danh sách màn hình và phễu chuyển đổi

Danh sách “trang chủ → giỏ hàng → thanh toán → thành công” chưa nói rõ:

- Điều kiện nào làm một bước bị chặn?
- Người dùng có thể sửa, bỏ qua hay quay lại ở đâu?
- Khi một thao tác chưa có kết quả, sản phẩm hiển thị trạng thái nào?
- Điều gì chứng minh người dùng đã hoàn thành nhiệm vụ?

Phễu chuyển đổi lại trả lời một câu hỏi khác: bao nhiêu người đi qua các bước đã chọn trong dữ liệu hành vi. Phễu có thể được thiết kế từ flow, nhưng không thể hiện đầy đủ mọi nhánh, lý do bỏ dở hoặc trạng thái vận hành. Tỷ lệ rời khỏi một bước chỉ cho biết nơi cần điều tra; chưa chứng minh người dùng gặp khó khăn vì thiết kế của bước đó.

### 4.4. Dùng flow để kiểm chứng giả thuyết thiết kế

Giả sử nhóm cho rằng việc hiển thị khả năng giao và tổng tiền sớm sẽ giúp khách quyết định chính xác hơn. Flow giúp chỉ ra vị trí thông tin cần xuất hiện và những lựa chọn khách có sau khi đọc nó.

Nhóm có thể thử prototype để quan sát người dùng có hiểu khung giao và tổng tiền hay không. Nếu cần đánh giá ảnh hưởng đến hành vi mua thật, phải có phương pháp đo phù hợp trên sản phẩm thực tế. Kết quả làm được nhiệm vụ trong prototype chưa đủ để khẳng định doanh thu sẽ tăng hoặc giao hàng sẽ đúng hẹn.

## 5. Service blueprint: kết nối trải nghiệm với cách cung cấp dịch vụ

### 5.1. Các lớp thường dùng

Service blueprint mô tả cách các bộ phận nhìn thấy và không nhìn thấy phối hợp để cung cấp dịch vụ. Một cấu trúc phổ biến gồm:

1. **Bằng chứng dịch vụ, physical/digital evidence:** những thứ khách có thể nhìn thấy hoặc tiếp nhận, như giao diện, mã đơn, thông báo, biên nhận, bao bì và điểm nhận hàng. Từ “evidence” ở đây chỉ dấu hiệu hữu hình hoặc kỹ thuật số của dịch vụ, không đồng nghĩa với bằng chứng nghiên cứu.
2. **Hành động của khách hàng, customer actions:** các bước khách thực hiện để đạt mục tiêu.
3. **Hoạt động tuyến trước, frontstage:** tương tác mà khách quan sát được, do nhân viên hoặc điểm tiếp xúc số cung cấp. Một cuộc trao đổi hỗ trợ và một phản hồi trạng thái trong ứng dụng đều có thể thuộc lớp này.
4. **Hoạt động hậu trường, backstage:** công việc tạo ra dịch vụ nhưng khách không trực tiếp quan sát, như kiểm tra ngoại lệ, chuẩn bị đơn hoặc điều phối giao hàng.
5. **Quy trình và hệ thống hỗ trợ, support processes:** năng lực giúp các hoạt động trên diễn ra, như quản lý thực đơn, hệ thống thanh toán, công cụ điều phối và quy trình xử lý khiếu nại.

Tên và cách chia lớp có thể được điều chỉnh theo tổ chức, nhưng ranh giới phải có nghĩa rõ ràng. Đừng phân loại một hoạt động là frontstage chỉ vì nó do nhân viên thực hiện, hoặc backstage chỉ vì nó do phần mềm thực hiện. Câu hỏi quan trọng là khách có nhìn thấy tương tác đó trong bối cảnh đang xét không.

### 5.2. Ba ranh giới cần hiểu

- **Ranh giới tương tác, line of interaction:** giữa hành động khách hàng và hoạt động tiếp xúc trực tiếp với khách. Ví dụ, Linh bấm xác nhận và ứng dụng phản hồi kết quả.
- **Ranh giới nhìn thấy, line of visibility:** giữa những hoạt động khách có thể quan sát và công việc hậu trường. Linh thấy trạng thái “đang chuẩn bị”, nhưng thường không thấy quá trình phân công và kiểm tra trong bếp.
- **Ranh giới tương tác nội bộ, line of internal interaction:** giữa công việc trực tiếp thực hiện dịch vụ phía sau và các quy trình hoặc năng lực hỗ trợ nó. Ví dụ, người xử lý sự cố dùng công cụ tra cứu để xác minh trạng thái đơn.

Một blueprint có thể ghi thêm người chịu trách nhiệm, thời gian chờ, điều kiện kích hoạt, dữ liệu bàn giao và điểm có khả năng thất bại. Không cần đưa mọi chi tiết vào cùng một bảng; hãy bổ sung những gì giúp trả lời câu hỏi đang điều tra.

### 5.3. Ví dụ blueprint rút gọn

Đây là thiết kế giả định để học cách liên kết các lớp. Nó chưa mô tả một quy trình vận hành đã được xác minh.

| Lớp | Kiểm tra và chọn bữa | Xác nhận đặt | Chờ và nhận bữa | Báo sự cố |
|---|---|---|---|---|
| Bằng chứng dịch vụ | Thực đơn, vùng phục vụ, khung giao, phí | Tóm tắt đơn, kết quả thanh toán, mã đơn nếu đã xác nhận | Trạng thái, thông báo, món ăn và bao bì | Mã yêu cầu, nội dung trao đổi, kết quả xử lý |
| Hành động khách hàng | Chọn địa chỉ, món và khung giao | Kiểm tra thông tin, xác nhận và thanh toán | Theo dõi, sắp xếp nhận và kiểm tra bữa | Chọn vấn đề, cung cấp thông tin còn thiếu |
| **Ranh giới tương tác** | Khách gửi lựa chọn | Khách gửi xác nhận | Khách nhận thông báo hoặc liên hệ | Khách gửi yêu cầu |
| Frontstage | Ứng dụng cho biết lựa chọn nào khả dụng | Ứng dụng phản hồi kết quả và bước tiếp theo | Trạng thái đơn, giao tiếp với người giao | Kênh hỗ trợ xác nhận đã tiếp nhận và thông báo tiến độ |
| **Ranh giới nhìn thấy** | Dưới đây là phần khách không trực tiếp quan sát | Dưới đây là phần khách không trực tiếp quan sát | Dưới đây là phần khách không trực tiếp quan sát | Dưới đây là phần khách không trực tiếp quan sát |
| Backstage | Kiểm tra món, khả năng phục vụ và năng lực theo khung | Đối chiếu trạng thái thanh toán và ghi nhận đơn theo quy tắc | Chuẩn bị bữa, kiểm tra, bàn giao và điều phối giao | Tra cứu đơn, xác minh vấn đề, quyết định phương án theo chính sách |
| **Ranh giới tương tác nội bộ** | Liên kết công việc phục vụ với năng lực hỗ trợ | Liên kết công việc phục vụ với năng lực hỗ trợ | Liên kết công việc phục vụ với năng lực hỗ trợ | Liên kết công việc phục vụ với năng lực hỗ trợ |
| Quy trình và hệ thống hỗ trợ | Quản lý thực đơn, dữ liệu vùng phục vụ, kế hoạch năng lực | Tích hợp thanh toán, lưu trữ đơn, đối soát | Công cụ bếp, công cụ điều phối, cập nhật tiến độ | Chính sách xử lý, công cụ hỗ trợ, nghiệp vụ hoàn tiền khi áp dụng |

Đọc theo **cột** để hỏi một hành động khách hàng cần những gì phía sau. Đọc theo **hàng** để xem một vai trò hoặc hệ thống tham gia thế nào xuyên suốt quá trình. Với trường hợp trễ đơn, nhóm còn có thể đánh dấu điểm nào phát hiện chậm, ai nhận cảnh báo và ai có quyền thay đổi lời hứa với khách.

### 5.4. Blueprint làm rõ điểm bàn giao

“Thông báo khách nếu đơn có nguy cơ trễ” chưa phải một yêu cầu đủ để triển khai. Blueprint buộc nhóm làm rõ:

- Ai hoặc hệ thống nào nhận biết nguy cơ?
- Trạng thái nào được chuyển từ khâu chuẩn bị sang khâu giao?
- Thông tin cần đến người giao, hỗ trợ và khách vào lúc nào?
- Ai có quyền đề nghị đổi khung, hủy hoặc xử lý theo chính sách?
- Nếu dữ liệu chưa cập nhật, ai chịu trách nhiệm phát hiện và giải quyết?

Nhờ vậy, nhóm có thể phát hiện rằng một lỗi tưởng là “thiếu màn hình theo dõi” lại bắt nguồn từ không có dữ liệu tiến độ hoặc không ai chịu trách nhiệm cập nhật. Thêm giao diện khi năng lực hậu trường chưa sẵn sàng có thể khiến lời hứa rõ hơn nhưng vẫn không đáng tin hơn.

Blueprint cũng không thay thế sơ đồ kiến trúc phần mềm hoặc quy trình nghiệp vụ chi tiết. Nó cho thấy sự liên kết phục vụ trải nghiệm; những thiết kế kỹ thuật, quy tắc quyền hạn hoặc quy trình vận hành sâu hơn cần được mô tả ở tài liệu phù hợp.

## 6. So sánh trên các tiêu chí dễ nhầm

| Tiêu chí | Hành trình khách hàng | User flow | Service blueprint |
|---|---|---|---|
| Góc nhìn chủ đạo | Khách hàng và kết quả họ muốn đạt | Người dùng thực hiện một nhiệm vụ | Mối liên hệ giữa trải nghiệm và hoạt động cung cấp dịch vụ |
| Phạm vi thường gặp | Từ trước khi dùng đến sau khi dùng, qua nhiều kênh | Từ điểm vào đến các kết quả của một nhiệm vụ | Một phần hoặc toàn bộ quá trình phục vụ với nhiều lớp hoạt động |
| Trục tổ chức | Giai đoạn hoặc diễn biến trải nghiệm | Hành động, quyết định và trạng thái | Hành động khách hàng theo thời gian, liên kết các lớp cung cấp dịch vụ |
| Cảm xúc, kỳ vọng | Thường quan trọng khi có căn cứ | Có thể ghi chú nhưng không phải cấu trúc chính | Có thể liên kết với hành trình nhưng trọng tâm là quan hệ thực hiện dịch vụ |
| Nhánh lỗi và phục hồi | Ghi nhận tác động đến trải nghiệm | Mô tả rõ đường đi và trạng thái thay thế | Làm rõ cách phát hiện, bàn giao và xử lý qua vai trò hoặc hệ thống |
| Công việc hậu trường | Không phải trọng tâm | Chỉ thể hiện phản hồi hoặc điều kiện cần hiểu cho nhiệm vụ | Là thành phần cốt lõi |
| Quyết định được hỗ trợ | Nên giải quyết vấn đề nào, cho ai và ở chặng nào | Nhiệm vụ nên diễn ra thế nào để dễ hiểu và hoàn thành được | Cần thay đổi quy trình, năng lực hoặc phối hợp nào để thực hiện lời hứa |

Phạm vi “thường gặp” không phải quy định cứng. Có thể vẽ một hành trình ngắn hoặc blueprint cho một bước rất nhỏ. Độ dài thời gian và số lượng ô không phải tiêu chí đủ để phân biệt ba công cụ.

## 7. Chọn công cụ theo sự không chắc chắn cần giải quyết

### Trường hợp A: chưa biết vì sao khách không quay lại

Nếu nhóm chưa biết vấn đề nằm ở khâu tìm hiểu, đặt hàng, giao hàng hay hỗ trợ, hãy bắt đầu bằng một hành trình được xây từ bằng chứng. Chỉ tối ưu flow đặt lại quá sớm có thể giải quyết một chặng không phải nguyên nhân chính.

Đầu ra cần có là các vấn đề và khoảng trống hiểu biết được gắn với bối cảnh khách hàng, chẳng hạn: “Cần xác minh liệu khách rời bỏ vì khung giao không ổn định hay vì thực đơn không phù hợp.”

### Trường hợp B: người dùng hiểu giá trị nhưng không hoàn tất được nhiệm vụ

Nếu nghiên cứu cho thấy người dùng muốn đặt bữa nhưng lúng túng khi sửa địa chỉ hoặc xử lý thanh toán thất bại, user flow giúp kiểm tra các nhánh và đường phục hồi. Có thể kết hợp prototype và quan sát tác vụ để xác định điểm gây hiểu nhầm.

Đầu ra có thể là một flow mới, các quy tắc trạng thái và kịch bản kiểm thử. Chưa cần vẽ toàn bộ hoạt động bếp nếu vấn đề được giới hạn ở cách người dùng hiểu và thực hiện tương tác.

### Trường hợp C: giao diện dễ dùng nhưng dịch vụ thường không giữ được lời hứa

Nếu khách đặt được đơn nhưng khung giao hiển thị không khớp năng lực thực tế hoặc hỗ trợ không tra được tiến độ, blueprint phù hợp để truy các phụ thuộc. Nhóm cần người từ các khâu liên quan tham gia, không chỉ người thiết kế giao diện.

Đầu ra có thể là điểm bàn giao cần sửa, nguồn dữ liệu cần bổ sung và trách nhiệm vận hành. Từng vấn đề có thể tiếp tục cần flow chi tiết để thiết kế tương tác khách hàng.

### Không bắt buộc vẽ cả ba theo thứ tự

Có thể bắt đầu từ bất kỳ công cụ nào nếu câu hỏi và bằng chứng đã đủ rõ. Khi phát hiện vấn đề vượt ngoài phạm vi, chuyển sang công cụ thích hợp. Ví dụ, từ một nhánh “không xác định được kết quả thanh toán” trong flow, nhóm có thể cần blueprint để xác định cách bộ phận hỗ trợ nhận và xử lý tình huống đó.

## 8. Cách kết hợp ba công cụ trong quản lý sản phẩm

### Bước 1: xác định vấn đề bằng ngôn ngữ khách hàng

Thay vì viết “cần thêm trang theo dõi”, mô tả: “Người đặt cần biết đơn còn đáp ứng khung giờ đã hẹn để quyết định có nên chờ hoặc chọn phương án khác.” Ghi rõ đây là vấn đề đã có bằng chứng hay giả thuyết cần kiểm chứng.

Hành trình giúp đặt vấn đề này vào giai đoạn chờ nhận, đồng thời xem các kỳ vọng đã được tạo ra từ lúc chọn khung giao.

### Bước 2: chọn phần trải nghiệm để mô tả sâu

Flow làm rõ người dùng mở trạng thái từ đâu, thấy gì khi đơn bình thường, thấy gì khi có thay đổi, và có hành động nào khả dụng. Nếu chưa có quyền lựa chọn thay thế, không nên vẽ một nút hủy hoặc đổi đơn như thể doanh nghiệp đã hỗ trợ.

### Bước 3: kiểm tra khả năng thực hiện lời hứa

Blueprint làm rõ dữ liệu cập nhật đến từ đâu, ai quyết định rằng đơn có nguy cơ trễ và ai thực hiện xử lý. Các phụ thuộc này có thể làm thay đổi giải pháp. Ví dụ, trước khi hiển thị một dự đoán chi tiết, nhóm có thể cần ưu tiên tính nhất quán của trạng thái và quy trình thông báo ngoại lệ.

### Bước 4: tách hiện trạng và phương án tương lai

- **Bản hiện trạng, current-state:** mô tả điều đang xảy ra, kể cả bước thủ công, chờ đợi và đường vòng.
- **Bản tương lai, future-state:** mô tả phương án đề xuất, kèm giả định và điều kiện để triển khai.

Không vẽ một phương án mong muốn vào bản hiện trạng rồi dùng nó làm bằng chứng rằng tổ chức đã có khả năng cung cấp. Với ví dụ trong bài, cả ba bản minh họa đều là giả định học tập; một nhóm thật phải xác minh trước khi gọi chúng là hiện trạng.

### Bước 5: chuyển nhận định thành thử nghiệm và quyết định ưu tiên

Một chuỗi suy luận có thể là:

```text
Vấn đề nghi ngờ:
Khách không biết phải làm gì khi khung giao có thay đổi.

Giả thuyết:
Nếu thông tin thay đổi được truyền đạt rõ và có lựa chọn xử lý phù hợp,
khách sẽ giảm việc liên hệ chỉ để hỏi trạng thái và chủ động hơn khi nhận bữa.

Điều cần kiểm chứng:
Khách có hiểu thông tin không?
Lựa chọn xử lý có đáp ứng nhu cầu không?
Dữ liệu và quy trình phía sau có thực hiện được lời hứa không?

Quyết định:
Chọn thử nghiệm hẹp, nêu điều kiện thành công và giới hạn rủi ro;
chỉ mở rộng khi bằng chứng đủ cho quyết định tiếp theo.
```

Bản đồ giúp giải thích tại sao một thay đổi đáng xem xét. Bản đồ không tự xác định ưu tiên. Nhóm vẫn cần cân nhắc tần suất và mức độ ảnh hưởng của vấn đề, giá trị kỳ vọng, độ chắc chắn của bằng chứng, chi phí và phụ thuộc.

### Bước 6: chọn số đo đúng tầng

| Tầng quan sát | Câu hỏi đánh giá | Ví dụ số đo cần định nghĩa rõ |
|---|---|---|
| Nhiệm vụ trong flow | Người dùng có hiểu và hoàn thành thao tác không? | Tỷ lệ hoàn thành nhiệm vụ của nhóm người được quan sát; tỷ lệ lỗi ở bước sửa thông tin |
| Cung cấp dịch vụ trong blueprint | Các khâu có thực hiện lời hứa nhất quán không? | Tỷ lệ đơn đủ điều kiện được giao trong khung đã hẹn; độ trễ cập nhật trạng thái; thời gian bàn giao sự cố |
| Kết quả trải nghiệm trong journey | Khách có đạt điều họ cần và tiếp tục tin dùng không? | Tỷ lệ khách quay lại trong khoảng quan sát đã chọn; phản hồi về độ tin cậy; tỷ lệ liên hệ hỏi trạng thái trên số đơn phù hợp |

Trước khi đo, cần chốt đối tượng, mốc bắt đầu và kết thúc, khoảng quan sát, mẫu số và trường hợp loại trừ. Ví dụ, “giao đúng hẹn” cần biết so với khung đã cam kết nào; không được lặng lẽ thay khung sau khi trễ để làm số liệu đẹp hơn.

Số đo cũng cần đọc cùng nhau. Tăng hoàn tất đặt hàng nhưng tăng hủy vì không đủ năng lực phục vụ không phải một cải thiện bền vững. Giảm số liên hệ hỗ trợ do giấu kênh liên hệ cũng không chứng minh khách đã bớt gặp vấn đề.

## 9. Bằng chứng, giả định và cách làm bản đồ đáng tin

Một bản đồ trình bày đẹp có thể tạo cảm giác mọi người đã thống nhất về thực tế. Để tránh nhầm lẫn, hãy gắn nhận định với loại dữ liệu hỗ trợ:

- **Phỏng vấn hoặc quan sát khách hàng:** giúp hiểu bối cảnh, mục tiêu, cách diễn giải và khó khăn. Không dùng một câu chuyện đơn lẻ để khẳng định mức độ phổ biến của cả thị trường.
- **Dữ liệu hành vi:** giúp thấy đường đi, số lượng và tỷ lệ ở các bước đã đo. Dữ liệu này thường không giải thích đủ động cơ hay cảm xúc.
- **Yêu cầu hỗ trợ và phản hồi:** giúp tìm tình huống lỗi, cách khách mô tả vấn đề và công việc lặp lại. Nhóm liên hệ hỗ trợ có thể khác với nhóm im lặng rời bỏ.
- **Quan sát vận hành và trao đổi với người thực hiện:** giúp xác minh bước thủ công, chờ đợi, phụ thuộc và đường xử lý ngoài quy trình chính thức.
- **Nhật ký hoặc mốc thời gian hệ thống:** giúp kiểm tra thứ tự và độ trễ; cần hiểu đúng ý nghĩa sự kiện trước khi suy luận.

Khi thiếu dữ liệu, vẫn có thể dùng bản đồ giả thuyết để lập kế hoạch nghiên cứu. Gắn nhãn như “đã quan sát”, “khách thuật lại”, “suy luận” hoặc “chưa kiểm chứng”. Đừng vẽ đường cảm xúc đi xuống chỉ vì nhóm nghĩ bước đó “có vẻ khó chịu”.

Mỗi bản đồ cần tối thiểu một phạm vi, thời điểm cập nhật và người duy trì. Những thay đổi về chính sách, kênh hoặc quy trình có thể làm bản đồ cũ không còn đúng. Khi dùng dữ liệu thật, chỉ đưa thông tin cá nhân cần thiết và tránh đưa dữ liệu nhận diện khách vào tài liệu chia sẻ rộng.

## Sản phẩm mẫu: bộ quyết định cải thiện dịch vụ bữa trưa

### Bối cảnh, đầu vào và phạm vi

Tiếp nối tình huống Linh, đây là **phương án tương lai giả định**, không phải hiện trạng đã được nghiên cứu. Linh đặt một suất cho chính mình, cần nhận trong khung 12:00–12:30. Dịch vụ trong ca học tập cho phép kiểm tra địa chỉ trước khi chọn món, xác minh lại khả năng phục vụ khi xác nhận và gửi yêu cầu hỗ trợ gắn với mã đơn. Không giả định có chức năng tự hủy hay tự hoàn tiền.

Đầu vào gồm địa chỉ văn phòng, món đang có, khung giao còn năng lực và kết quả thanh toán từ nguồn đối chiếu. Rủi ro được chọn để kiểm chứng là khách không phân biệt được “đã nhận yêu cầu” với “đã xác nhận đơn”. PM duy trì bộ bản đồ; người phụ trách vận hành xác minh khả năng bàn giao. Phiên bản học tập là v1, cần rà lại trước thử nghiệm thực địa. Toàn bộ nhận định về nhu cầu, cảm xúc và hiệu quả trong bộ này vẫn mang nhãn **chưa kiểm chứng**.

### Đầu ra hoàn chỉnh: từ nhu cầu đến nhận bữa và xử lý ngoại lệ

Bộ đầu ra gồm bản đồ hành trình, quy tắc flow, phần blueprint bàn giao và tiêu chí nghiệm thu liên kết bằng mã. Ba phần không thay thế nhau: hành trình định vị vấn đề; flow mô tả lựa chọn của Linh; blueprint chỉ ra điều kiện để lựa chọn đó được thực hiện.

| Mã chặng | Hành trình: hành động và nhu cầu của Linh | Quy tắc flow tương ứng | Blueprint: trách nhiệm và bằng chứng dịch vụ |
|---|---|---|---|
| J1 — Nhận ra nhu cầu | Xem lịch làm việc; cần bữa trưa trước 12:30 | Chưa có tác vụ trong ứng dụng; không ép mọi bước thành màn hình | PM nghiên cứu cách khách chọn phương án ăn trưa; chưa có lời hứa giao hàng |
| J2 — Tìm hiểu | Nhập địa chỉ, xem món; cần biết có giao được không | F1: địa chỉ không phục vụ → sửa địa chỉ hoặc kết thúc rõ ràng; địa chỉ hợp lệ → chọn món và khung còn năng lực | Ứng dụng hiển thị vùng và khung; bộ phận vận hành duy trì dữ liệu khả năng phục vụ |
| J3 — Đặt bữa | Kiểm tra món, địa chỉ, khung và tổng tiền; cần biết đơn có được nhận chưa | F2: xác minh lại khả dụng trước thanh toán; thay đổi món, khung hoặc tiền → trình bày lại để Linh xác nhận. F3: xử lý kết quả thanh toán theo bảng dưới | Hệ thống đơn đối chiếu thanh toán; bếp chỉ nhận đơn đã xác nhận theo quy tắc của ca; Linh thấy mã đơn và khung đã hẹn khi đủ điều kiện |
| J4 — Chờ và nhận | Theo dõi rồi nhận bữa; cần thông tin đáng tin để sắp xếp | F4: mở lại cùng mã đơn; thấy trạng thái mới nhất cùng thời điểm cập nhật. Có nguy cơ trễ → xem thông tin và gửi yêu cầu hỗ trợ | Bếp cập nhật bàn giao; điều phối nhận mã đơn, khung gốc và tiến độ. Ứng dụng phản ánh dữ liệu có thật, không suy diễn “đã giao” từ việc đã thu tiền |
| J5 — Dùng bữa hoặc báo sự cố | Kiểm tra món; nếu thiếu món, muốn có người chịu trách nhiệm | F5: gửi loại sự cố theo mã đơn → nhận mã yêu cầu → theo dõi cho đến thông báo kết quả xử lý | Hỗ trợ nhận lịch sử đơn và sự cố, xác minh với bếp/điều phối, quyết định theo chính sách rồi ghi kết quả; không bắt Linh kể lại dữ liệu đã có |
| J6 — Quyết định lần sau | Cân nhắc mức tin cậy của dịch vụ sau bữa hoặc sau khi sự cố được xử lý | Có thể xem lại kết quả đơn/yêu cầu; không coi mở lịch sử là bằng chứng chắc chắn sẽ đặt lại | PM kết hợp phản hồi và hành vi quay lại trong khoảng quan sát đã định; chưa kết luận hiệu quả từ bản đồ đề xuất |

**Bảng quyết định F3 và nhánh biên:** áp dụng cho cùng một yêu cầu đặt bữa đang được theo dõi, không phải mỗi lần mở lại là tạo yêu cầu mới.

| Điều kiện đã được xác minh | Phản hồi và hành động của Linh | Xử lý phía dịch vụ | Kết thúc hoặc đường tiếp tục |
|---|---|---|---|
| Thanh toán thành công và đơn đủ điều kiện xác nhận | Thấy xác nhận, mã đơn và khung đã hẹn | Ghi nhận một đơn; bàn giao cho bếp cùng khung cam kết | Tiếp tục J4 |
| Thanh toán thất bại đã xác nhận, chưa có đơn được xác nhận | Thấy lỗi và có thể chọn lại phương thức | Không bàn giao bếp; giữ thông tin lựa chọn nếu còn hợp lệ | Quay lại rà soát khả dụng và tổng tiền trước lần thử mới, hoặc dừng |
| Mất phản hồi, chưa xác định được thanh toán | Thấy “đang kiểm tra”; đóng rồi mở lại vẫn theo dõi cùng yêu cầu; không được mời thanh toán lần nữa khi chưa rõ kết quả | Đối chiếu yêu cầu hiện tại; nếu chưa thể kết luận, chuyển cùng tham chiếu cho hỗ trợ. Kênh tiếp nhận giả định cam kết phản hồi tiến độ trong 10 phút kể từ lúc tạo yêu cầu hỗ trợ, không cam kết đã giải quyết xong | Khi xác minh thành công thì đến J4; khi xác minh thất bại thì trở lại rà soát; khi còn chờ thì giữ trạng thái và cập nhật tiến độ |
| Thanh toán thành công nhưng đối chiếu phát hiện không thể xác nhận đơn | Thấy thông báo sự cố và mã theo dõi; không thấy xác nhận giả hoặc nút yêu cầu trả tiền lại | Hỗ trợ xác minh khoản thu, khả năng cung cấp và phương án theo chính sách; chỉ thông báo hoàn tiền khi có căn cứ thực hiện | Đóng sự cố khi kết quả đã được ghi nhận và thông báo cho Linh; không chuyển sang J4 nếu chưa có đơn hợp lệ |
| Đơn đã xác nhận nhưng có nguy cơ trễ | Thấy khung gốc, cập nhật mới và cách yêu cầu hỗ trợ; không tự động coi Linh đã đồng ý khung mới | Điều phối báo hỗ trợ bằng mã đơn, khung gốc, tiến độ và lý do đã xác minh; hỗ trợ là bên sở hữu sự cố đến khi thông báo kết quả | Tiếp tục theo dõi giao hàng hoặc xử lý theo phương án được chấp thuận; lưu khung gốc để đánh giá đúng hẹn |

**Tiêu chí nghiệm thu Given–When–Then của bộ mẫu:**

1. **AC1 / J2 / F1:** Với địa chỉ ngoài vùng phục vụ, khi Linh kiểm tra địa chỉ, thì sản phẩm giải thích giới hạn, cho sửa hoặc dừng và chưa mời thanh toán. Điều này tránh để khách đầu tư cả quá trình rồi mới biết không được phục vụ.
2. **AC2 / J3 / F2:** Với khung hoặc tổng tiền thay đổi lúc xác nhận, khi kiểm tra lại phát hiện thay đổi, thì Linh được xem bản tóm tắt mới và xác nhận trước thanh toán; không giữ một lời hứa đã mất hiệu lực.
3. **AC3 / J3 / F3:** Với kết quả thanh toán chưa rõ, khi Linh mở lại ứng dụng, thì vẫn thấy trạng thái của cùng yêu cầu và cách theo dõi/hỗ trợ; không tự tạo đơn mới. Đây là kiểm tra nhánh gián đoạn, không chỉ đường thành công.
4. **AC4 / J4 / F4:** Với đơn có nguy cơ trễ đã được xác minh, khi điều phối bàn giao, thì hỗ trợ nhận được mã đơn, khung gốc và tiến độ; Linh thấy thông tin có thời điểm cập nhật cùng cách liên hệ. Không sửa khung gốc để biến đơn trễ thành đúng hẹn trên báo cáo.
5. **AC5 / J5 / F5:** Với một yêu cầu thiếu món đã gửi, khi hỗ trợ tiếp nhận, thì Linh thấy mã yêu cầu và không phải nhập lại thông tin đơn sẵn có; khi có quyết định xử lý thì kết quả được ghi và thông báo trước khi đóng yêu cầu.

### Phân tích thiết kế và kế hoạch kiểm chứng

- **Giữ góc nhìn riêng nhưng liên kết được:** J1 và J6 tồn tại trong journey dù không cần màn hình tương ứng. Mã J/F/AC giúp kiểm tra tác động từ trải nghiệm đến thao tác và trách nhiệm, thay vì ép ba công cụ thành một sơ đồ duy nhất.
- **Đặt kiểm tra khả dụng ở hai thời điểm:** kiểm tra sớm giúp khách loại phương án không phù hợp; kiểm tra lại lúc xác nhận xử lý việc năng lực thay đổi. Hai bước giải quyết hai rủi ro khác nhau, không phải lặp vô ích.
- **Tách “chưa rõ” khỏi “thất bại”:** nhánh chờ cần đối chiếu và hỗ trợ, không chỉ nút thử lại. Quy tắc này bảo vệ Linh khỏi đặt trùng và buộc blueprint xác định người nhận tình huống chưa có kết quả.
- **Giữ lời hứa gốc và quyền quyết định:** ghi khung gốc, dữ liệu bàn giao và người sở hữu sự cố giúp đo đúng chất lượng dịch vụ. Không đưa nút hủy hoặc lời hứa hoàn tiền vào flow khi chính sách và năng lực chưa được xác minh.

Thử trước bằng tác vụ có nhánh thanh toán chờ và nguy cơ trễ để quan sát Linh có giải thích đúng trạng thái, bước tiếp theo và kênh hỗ trợ hay không. Sau đó diễn tập bàn giao với bếp, điều phối và hỗ trợ để xác minh dữ liệu có đến đúng người, kể cả khi khách đóng ứng dụng. Chỉ thử thực địa khi hai nhóm kiểm tra này đạt các AC liên quan.

Số đo kết quả cho thử tác vụ là số người tự nói đúng trạng thái và bước tiếp theo chia cho tổng người đã gặp tình huống đó, báo riêng từng nhánh. Số đo bảo vệ là số yêu cầu tạo đơn trùng được phát hiện chia cho tổng yêu cầu đặt bữa trong thử nghiệm; theo dõi thêm tỷ lệ thực hiện khung gốc trên tất cả đơn đã xác nhận trong kỳ. Đơn trễ hoặc bị dịch vụ hủy không được âm thầm bỏ khỏi mẫu số để làm đẹp kết quả. Chưa có dữ liệu đầu ra nên bộ mẫu này không tuyên bố mức cải thiện.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng hành trình như phễu bán hàng: chỉ có nhận biết → cân nhắc → mua → giữ chân | Lấy mục tiêu doanh nghiệp làm trục nên không biết khách làm gì hoặc gặp khó ở ngoài kênh bán | Giữ các nhãn nếu hữu ích nhưng bổ sung hành động, nhu cầu và điểm chạm của Linh, kể cả xem lịch trước đặt và báo thiếu món sau nhận |
| Gọi danh sách màn hình là flow: trang chủ → giỏ → thanh toán → thành công | Chỉ mô tả đường thuận nên thiếu điều kiện chặn, trạng thái chờ và đường phục hồi | Thêm quyết định địa chỉ có phục vụ, kết quả thanh toán thành công/thất bại/chưa rõ và đường quay lại; không cần vẽ từng lần chạm không ảnh hưởng nhiệm vụ |
| Gọi sơ đồ tổ chức hoặc hệ thống là blueprint: chỉ nối Bếp → Giao hàng → Hỗ trợ | Tên bộ phận không cho biết hoạt động đó phục vụ bước khách nào, che khuất bàn giao thất bại | Đặt hành động khách làm trục; bổ sung frontstage, backstage, support, ranh giới nhìn thấy và dữ liệu/người nhận mỗi bàn giao |
| Coi cảm xúc của khách là kết luận: ghi “rất thất vọng” theo phỏng đoán của nhóm | Suy luận bị trình bày như bằng chứng có thể làm ưu tiên sai; cảm xúc một bước bị coi là kết quả toàn hành trình | Ghi nhãn giả thuyết; tìm quan sát, phỏng vấn hoặc nhật ký phù hợp; tách cảm xúc tại bước chờ khỏi nhận định sau toàn trải nghiệm |
| Quy mọi vấn đề thành thay đổi giao diện: cứ trạng thái sai là thêm màn hình hoặc thông báo | Nguồn dữ liệu không cập nhật hoặc không có người sở hữu vẫn còn, làm lời hứa rõ hơn nhưng không đáng tin hơn | Dùng flow kiểm tra cách hiểu; dùng blueprint truy nguồn cập nhật, điều kiện phát hiện và người xử lý trước khi chốt giải pháp |
| Trộn mọi vai trò và ngoại lệ vào một hàng “người dùng” | Người mua, người nhận và nhân viên vận hành có mục tiêu khác nhau; bản đồ quá rộng không còn hỗ trợ quyết định cụ thể | Tách phạm vi đặt một suất cho bản thân khỏi đặt nhiều suất cho cuộc họp; giữ liên kết giữa các bản đồ và các flow ngoại lệ thay vì dồn vào một hình |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, đều dùng dữ kiện giả định để học. Giải từng ca theo đầu vào riêng, không cộng dồn số liệu hoặc mặc định ca sau đã triển khai phương án của ca trước.

### Bài 1 — Chọn bản đồ cho đúng câu hỏi

Tiếp tục dùng dịch vụ bữa trưa giả định. Giả sử nhóm nhận ba tín hiệu cần điều tra:

1. Một số khách xem món nhưng chưa rõ có thể nhận vào khung giờ mình cần hay không.
2. Trong một buổi thử tác vụ, người tham gia không biết quay lại sửa địa chỉ từ bước xác nhận.
3. Nhân viên hỗ trợ phải hỏi nhiều bên mới biết một đơn đang ở khâu nào.

Các tín hiệu trên là dữ kiện học tập, chưa cung cấp tần suất trong toàn bộ khách hàng và chưa đủ để kết luận nguyên nhân.

Hãy thực hiện:

- Với mỗi tín hiệu, chọn công cụ nên bắt đầu và giải thích câu hỏi mà nó giúp trả lời.
- Chọn một tín hiệu, ghi phạm vi theo vai trò, mục tiêu, điểm bắt đầu và kết thúc.
- Viết ít nhất hai giả định cần kiểm chứng và nêu loại bằng chứng phù hợp.
- Chỉ ra khi nào cần chuyển sang công cụ thứ hai.
- Đề xuất một số đo kết quả và một số đo bảo vệ để tránh cải thiện cục bộ gây hại cho toàn trải nghiệm.

### Bài 2 — Thiết kế nhánh sửa địa chỉ

Linh đã chọn một món, khung 12:00–12:30 và chưa thanh toán. Cô sửa địa chỉ tại bước rà soát. Quy tắc của ca: địa chỉ mới có thể ngoài vùng; nếu được phục vụ, phí hoặc khung khả dụng có thể khác; mọi thay đổi cần khách xác nhận lại. Khi kiểm tra địa chỉ chưa xong, không được coi địa chỉ mới đã hợp lệ.

**Đầu ra:** một flow ít nhất sáu nút, có nhánh hợp lệ/ngoài vùng/đang kiểm tra, cách quay lại địa chỉ cũ và điểm tái xác nhận trước thanh toán. Viết hai AC Given–When–Then kiểm tra việc đổi phí/khung và trạng thái chờ. Chỉ ra phần nào cần blueprint nếu nguồn khả năng phục vụ cập nhật chậm.

### Bài 3 — Làm rõ bàn giao khi tiến độ bị thiếu

Một đơn đã xác nhận có khung 12:00–12:30. 11:55 bếp ghi “sẵn sàng”, nhưng điều phối chưa có dữ liệu nhận bàn giao; hỗ trợ chỉ thấy “đang chuẩn bị”. Chưa có bằng chứng rằng món đã rời bếp hoặc sẽ giao trễ. Chính sách của ca yêu cầu điều phối tiếp nhận việc xác minh vị trí đơn; hỗ trợ liên lạc với khách, không tự đổi khung.

**Đầu ra:** blueprint rút gọn ba cột “phát hiện → xác minh → thông báo”, mỗi cột đủ hành động khách, frontstage, backstage và support. Ghi người giao/nhận, dữ liệu và dấu hiệu xác nhận tiếp nhận cho hai điểm bàn giao. Đề xuất một thông điệp không khẳng định quá dữ kiện và một cách kiểm chứng hiện trạng trước khi sửa hệ thống.

### Bài 4 — Kết hợp bản đồ để chọn thử nghiệm

Một ca riêng quan sát 10 người lần đầu đặt bữa: 4 người hiểu “đã nhận yêu cầu” là “đã xác nhận đơn”; chưa có dữ liệu để suy rộng tỷ lệ thị trường. Rà soát vận hành cho thấy hỗ trợ có thể tra trạng thái và nhận yêu cầu gắn tham chiếu, nhưng chưa có chức năng tự hủy hoặc tự hoàn tiền. PM có thể thử prototype sửa cách phân biệt ba trạng thái “chờ đối chiếu / đã xác nhận / thất bại đã xác minh”.

**Đầu ra:** viết vấn đề không định sẵn giải pháp, chọn công cụ bắt đầu và phạm vi, nối một điểm đau journey với một nhánh flow và một phụ thuộc blueprint. Đề xuất thử nghiệm có điều kiện qua/không qua nêu rõ là ngưỡng học tập tự chọn; xác định một số đo kết quả, một số đo bảo vệ với tử/mẫu số và hai điều chưa được phép kết luận sau thử nghiệm.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1 — Đáp án và lý do**

**Tín hiệu 1:** Có thể bắt đầu bằng hành trình để xem khách hình thành nhu cầu về khung giờ ở đâu, đang dùng kênh nào và thiếu thông tin gì. Nếu đã có bằng chứng rõ rằng vấn đề chỉ nằm ở cách chọn khung trong ứng dụng, có thể bắt đầu bằng flow. Cần giải thích phạm vi, không có quy tắc rằng mọi vấn đề tìm hiểu đều phải vẽ hành trình dài.

**Tín hiệu 2:** Flow phù hợp để xem đường sửa địa chỉ, điều kiện quay lại và ảnh hưởng đến món, phí hoặc khung giao. Thử tác vụ giúp kiểm tra cách hiểu. Nếu địa chỉ mới không thể được kiểm tra kịp do phụ thuộc vận hành, blueprint có thể giúp truy phần cung cấp dữ liệu và quy tắc phục vụ.

**Tín hiệu 3:** Blueprint phù hợp để lần theo dữ liệu và điểm bàn giao từ chuẩn bị đến giao hàng và hỗ trợ. Cần xác minh với người thực hiện và dấu vết xử lý đơn, không chỉ vẽ theo quy trình lý tưởng. Flow có thể được dùng tiếp để thiết kế tác vụ tra cứu của nhân viên hỗ trợ.

Ví dụ giả định cần kiểm chứng: “Khách cần biết khung giao trước khi chọn món” và “thông tin năng lực theo khung có thể được cung cấp đủ tin cậy ở thời điểm đó”. Giả định đầu cần bằng chứng về hành vi và nhu cầu khách; giả định sau cần bằng chứng về dữ liệu, quy tắc và vận hành.

Ví dụ cặp số đo cho thay đổi hiển thị khung giao: đánh giá mức độ khách hiểu đúng khung đã cam kết, đồng thời theo dõi tỷ lệ thực hiện được cam kết đó trong các đơn đủ điều kiện. Đừng chỉ dùng số lượt bấm vào khung giao, vì bấm được chưa có nghĩa là hiểu đúng hoặc được phục vụ đúng.

Phạm vi mẫu cho tín hiệu 2: người lần đầu đặt cho mình, muốn sửa địa chỉ trước thanh toán; bắt đầu từ bản rà soát, kết thúc khi đã xác nhận lại thông tin phù hợp hoặc dừng mà chưa tạo đơn. Phạm vi này tránh kéo cả trải nghiệm giao hàng vào một bài kiểm tra thao tác sửa địa chỉ.

**Bài 2 — Đáp án và lý do**

Một flow dạng mô tả nút hợp lệ: Rà soát → Chọn sửa → Nhập địa chỉ mới → Đang kiểm tra → Kết quả kiểm tra. Từ kết quả, “ngoài vùng” → giải thích → sửa lại hoặc quay về địa chỉ cũ; “được phục vụ” → tải lại món/khung/phí → rà soát thông tin mới → xác nhận lại → thanh toán. Nếu người dùng quay về địa chỉ cũ, vẫn kiểm tra lại khả dụng trước khi xác nhận, vì năng lực có thể đã đổi trong lúc sửa. Khi còn chờ kiểm tra, cho quay về địa chỉ cũ hoặc tiếp tục chờ nhưng chưa mở bước thanh toán theo địa chỉ mới.

- **AC đổi phí/khung:** Given địa chỉ mới được phục vụ nhưng phí tăng hoặc khung cũ không còn, When có kết quả kiểm tra, Then hiển thị thay đổi, yêu cầu chọn khung còn khả dụng nếu cần và xác nhận bản tóm tắt mới trước thanh toán. Không thể lấy sự đồng ý với địa chỉ cũ làm đồng ý với lời hứa mới.
- **AC trạng thái chờ:** Given kết quả kiểm tra chưa về, When Linh chọn tiếp tục, Then hiển thị còn kiểm tra, chưa xác nhận địa chỉ mới và chưa cho thanh toán theo dữ liệu chưa có. Cách này không đánh đồng chưa biết với hợp lệ hoặc không phục vụ.

Nếu dữ liệu chậm, blueprint cần truy nơi cung cấp vùng/khung, người duy trì, thời điểm cập nhật và cách báo lỗi cho frontstage. Đổi câu chữ trong flow không tự làm dữ liệu đúng hơn.

**Bài 3 — Đáp án và lý do**

| Lớp | Phát hiện | Xác minh | Thông báo |
|---|---|---|---|
| Hành động khách | Mở trạng thái hoặc hỏi hỗ trợ | Chờ có thông tin, không phải kể lại mã đơn | Đọc cập nhật và quyết định có cần hỏi thêm |
| Frontstage | Hiển thị trạng thái cùng mốc cập nhật, chưa nói đã giao | Hỗ trợ xác nhận đang kiểm tra với điều phối | Hỗ trợ gửi kết quả đã xác minh và bước tiếp theo |
| Backstage | Hỗ trợ so dấu vết “sẵn sàng” với dữ liệu điều phối còn thiếu | Điều phối tiếp nhận, đối chiếu bếp và người nhận bàn giao | Điều phối ghi kết quả; hỗ trợ tiếp nhận trước khi phản hồi |
| Support | Công cụ tra mã đơn và lịch sử trạng thái | Nhật ký bàn giao, công cụ ghi người tiếp nhận/yêu cầu xác minh | Công cụ cập nhật và lưu nội dung đã thông báo |

Bàn giao 1: hỗ trợ → điều phối, gồm mã đơn, khung gốc, mốc bếp 11:55, dữ liệu thiếu và yêu cầu xác minh; điều phối ghi xác nhận nhận việc cùng người sở hữu. Bàn giao 2: điều phối → hỗ trợ, gồm vị trí/trạng thái đã xác minh, nguồn và thời điểm xác minh, bước tiếp theo; hỗ trợ ghi nhận đã tiếp nhận và liên kết thông báo với yêu cầu. Đây là dấu hiệu bàn giao, không chỉ một mũi tên giữa phòng ban.

Thông điệp phù hợp: “Thông tin tiến độ của đơn chưa được cập nhật đầy đủ. Bộ phận hỗ trợ đang kiểm tra với điều phối; bạn có thể theo dõi tiếp tại mã yêu cầu này.” Không nói “đã rời bếp” hay “chắc chắn trễ” khi chưa xác minh. Cần quan sát một lượt bàn giao thực và đối chiếu nhật ký với người thực hiện để tìm nguồn lệch, vì tài liệu quy trình không chứng minh điều đã diễn ra.

**Bài 4 — Đáp án và lý do**

Vấn đề có thể viết: “Một số người lần đầu đặt chưa phân biệt được kết quả đơn với việc dịch vụ nhận yêu cầu, nên chưa biết nên chờ hay làm gì tiếp.” Bắt đầu từ user flow vì tác vụ và nhầm lẫn đã được quan sát; phạm vi từ gửi yêu cầu đến hiểu đúng kết quả và bước tiếp theo. Gắn nhánh chờ với điểm đau journey “có thể tin bữa đã được nhận phục vụ chưa”, rồi kiểm tra qua blueprint rằng hỗ trợ tra được cùng tham chiếu và đối chiếu kết quả, không hứa hủy/hoàn tiền tự động.

Một thử nghiệm học tập có thể dùng 10 người mới, mỗi người gặp đủ ba tình huống được thay đổi thứ tự. Ngưỡng **tự chọn cho ca học tập**, không phải chuẩn ngành: ở mỗi nhánh có ít nhất 8/10 người tự giải thích đúng trạng thái và hành động phù hợp; không ai chọn trả tiền lại khi trạng thái còn chờ. Số đo kết quả ở từng nhánh = số người nói đúng cả trạng thái lẫn bước tiếp theo / 10 người gặp nhánh đó. Số đo bảo vệ = số người chọn thanh toán lại khi còn chờ / 10 người gặp nhánh chờ; yêu cầu 0/10 trong vòng thử này. Nếu chưa đạt, sửa và kiểm tra lại; nếu đạt, vẫn phải xác minh bàn giao trước thử thực địa.

Không được kết luận tỷ lệ nhầm lẫn toàn thị trường là 40% chỉ từ 4/10 người, hoặc tuyên bố prototype đã làm giảm đơn trùng/đảm bảo giao đúng hẹn ngoài thực tế. Thử tác vụ kiểm tra cách hiểu và lựa chọn; kết quả vận hành cần phép đo khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sơ đồ có nhiều giai đoạn vẫn có thể chưa phải bản đồ hành trình khách hàng hữu ích?
2. Khách hàng trả tiền khác người dùng thao tác thì có nên ghép hành trình mua và flow sử dụng vào cùng một vai trò không? Vì sao?
3. Một phản hồi tự động trong ứng dụng có thể là frontstage không? Dựa trên ranh giới nào để quyết định?
4. Vì sao trạng thái thanh toán “chưa rõ” không thể dùng chung đường thử lại với “thất bại đã xác nhận”?
5. Điều gì sai khi đưa phương án thông báo trễ dự kiến vào bản đồ hiện trạng mà không đánh dấu?
6. Số liên hệ hỗ trợ giảm sau khi ẩn nút liên hệ có chứng minh trải nghiệm tốt hơn không? Cần kiểm tra thêm điều gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Nhiều cột không bảo đảm có góc nhìn khách hàng. Nếu thiếu vai trò, bối cảnh, hành động, nhu cầu và bằng chứng, hình đó có thể chỉ là phễu hoặc kế hoạch nội bộ; phải bổ sung nội dung để hỗ trợ một quyết định cụ thể.
2. Không nên ghép thành một vai trò khi mục tiêu khác nhau. Người mua cần quyết định chi phí/gia hạn; người dùng cần hoàn thành công việc. Tách rồi liên kết giúp tránh gán nỗi đau hay kết quả của người này cho người kia.
3. Có. Frontstage được xác định bởi tương tác khách quan sát được, không bởi có nhân viên hay phần mềm. Ranh giới nhìn thấy tách phản hồi trên giao diện khỏi công việc đối chiếu phía sau.
4. “Chưa rõ” nghĩa là lần thanh toán trước có thể đã thành công; thử lại ngay có thể tạo khoản thu hoặc đơn trùng. Cần đối chiếu cùng yêu cầu và có đường theo dõi/hỗ trợ; chỉ khi thất bại đã được xác minh mới thiết kế lần thử mới theo quy tắc.
5. Nó biến mong muốn thành bằng chứng giả về năng lực đang có. Phải tách current-state khỏi future-state, gắn giả định và điều kiện triển khai; nếu không, nhóm sẽ bỏ sót công việc tạo ra khả năng thông báo đó.
6. Không. Rào cản liên hệ có thể khiến khách im lặng bỏ đi dù vấn đề chưa được xử lý. Cần xem khả năng tìm trợ giúp, tỷ lệ giải quyết, phản hồi và chất lượng thực hiện lời hứa, cùng mẫu số/khoảng quan sát rõ ràng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản đồ ghi rõ vai trò, mục tiêu, bối cảnh và điểm đầu–cuối, không trộn người mua với người thao tác.
- [ ] Câu hỏi cần quyết định được ghi trước khi chọn journey, flow hoặc blueprint; giải thích được vì sao công cụ đó phù hợp.
- [ ] Journey bao gồm các điểm chạm ngoài ứng dụng có ảnh hưởng đến mục tiêu, kể cả trước đặt và sau nhận bữa.
- [ ] Nhận định về cảm xúc/điểm đau có nguồn bằng chứng hoặc nhãn chưa kiểm chứng; không coi lời giả định là trích dẫn khách thật.
- [ ] Flow có kết quả thành công, dừng, lỗi đã xác minh, chờ và đường phục hồi phù hợp; mở lại ứng dụng không mặc nhiên tạo yêu cầu mới.
- [ ] Blueprint liên kết hành động khách với frontstage, backstage và support, làm rõ ranh giới nhìn thấy thay vì chỉ liệt kê phòng ban.
- [ ] Mỗi bàn giao trọng yếu có bên giao, bên nhận, dữ liệu cần chuyển và dấu hiệu đã tiếp nhận, kể cả nhánh sự cố.
- [ ] Current-state và future-state được tách/đánh dấu; nút hủy, đổi khung hoặc hoàn tiền chỉ xuất hiện khi quy tắc và năng lực được xác minh.
- [ ] Các AC liên kết được với chặng trải nghiệm, nhánh flow và phụ thuộc phục vụ; đã kiểm tra ít nhất một ca chờ hoặc dữ liệu thiếu.
- [ ] Số đo có tử số, mẫu số, khoảng quan sát và số đo bảo vệ; khung cam kết gốc không bị sửa để che đơn trễ.
- [ ] Có người duy trì, phiên bản/mốc rà soát và kế hoạch cập nhật; dữ liệu khách trong bản đồ chia sẻ đã được giảm thiểu hoặc ẩn danh phù hợp.

## 10. Kết luận

Hành trình khách hàng giúp hiểu mục tiêu và trải nghiệm qua các chặng. User flow làm rõ cách hoàn thành một nhiệm vụ cùng các nhánh lựa chọn và phục hồi. Service blueprint nối phần khách nhìn thấy với hoạt động, vai trò và hệ thống tạo ra dịch vụ.

Trong quản lý sản phẩm, giá trị của ba công cụ nằm ở quyết định chúng giúp cải thiện: chọn đúng vấn đề, thiết kế nhiệm vụ rõ ràng và bảo đảm tổ chức thực hiện được lời hứa. Hãy bắt đầu từ câu hỏi cần trả lời, ghi rõ bằng chứng và giả định, rồi dùng công cụ vừa đủ để đi đến bước kiểm chứng tiếp theo.

## Tài liệu tham khảo

- [Nielsen Norman Group — Journey Mapping 101](https://www.nngroup.com/articles/journey-mapping-101/): Tra định nghĩa, thành phần của bản đồ hành trình và cách dùng bản đồ để tìm cơ hội thay vì chỉ liệt kê điểm chạm.
- [Nielsen Norman Group — User Journeys vs. User Flows](https://www.nngroup.com/articles/user-journeys-vs-user-flows/): Tra khác biệt về phạm vi, mục tiêu và phương pháp thu thập dữ liệu cho journey và flow; dùng khi chọn công cụ cho câu hỏi nghiên cứu.
- [Nielsen Norman Group — Service Blueprints: Definition](https://www.nngroup.com/articles/service-blueprints-definition/): Tra các lớp, ranh giới và quan hệ giữa hành động khách với hoạt động cung cấp dịch vụ trong blueprint.
- [GOV.UK Service Manual — Creating an experience map](https://www.gov.uk/service-manual/user-research/creating-an-experience-map): Tra hướng dẫn tổng hợp trải nghiệm từ nghiên cứu và rà soát bản đồ với các bên tham gia; dùng bổ trợ cách gắn nhận định với dữ liệu, không đồng nhất mọi experience map với journey map của một vai trò cụ thể.
