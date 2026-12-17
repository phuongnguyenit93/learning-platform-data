# Cân đối năng lực nhóm, phụ thuộc và nhu cầu bảo trì

> **Trọng tâm bài học:** Chọn phạm vi lộ trình dựa trên năng lực thực tế theo kỹ năng và thời điểm, các đầu vào phụ thuộc có bằng chứng, cùng nhu cầu bảo trì đã biết. **Nguyên tắc cốt lõi:** Một phương án chỉ vừa tổng ngày-người chưa đủ để nhận vào kế hoạch; cần bảo vệ điều kiện phát hành an toàn và điều chỉnh phạm vi hoặc dự báo khi điều kiện thay đổi.

## Mục tiêu học tập

- Chuyển số người trong nhóm thành một khoảng năng lực có thể dùng để lập kế hoạch.
- Phát hiện một kế hoạch vừa tổng nguồn lực nhưng quá tải ở một kỹ năng hoặc một thời điểm.
- Phân biệt công việc bảo trì đã biết, vận hành lặp lại và phần dự phòng cho phát sinh.
- Ghi rõ phụ thuộc, người điều phối, bằng chứng sẵn sàng và phương án khi phụ thuộc đến muộn.
- Đề xuất phương án giảm phạm vi, đổi trình tự hoặc hoãn một sáng kiến mà vẫn giữ mục tiêu sản phẩm.
- Giải thích đánh đổi với các bên liên quan bằng kết quả người dùng, rủi ro và giới hạn nguồn lực.

## 1. Bối cảnh và ranh giới của bài toán

Một lộ trình sản phẩm chỉ có ý nghĩa khi nhóm có khả năng biến định hướng thành kết quả. Danh sách cơ hội có giá trị cao vẫn có thể tạo thành một kế hoạch không khả thi nếu tất cả đều cần cùng một chuyên gia, cùng chờ một hệ thống khác hoặc chiếm hết thời gian vốn phải dành cho vận hành.

Trong quản lý sản phẩm, cân đối nguồn lực không phải là lấp đầy lịch của mọi người. Mục đích là chọn một tập hợp công việc có cơ hội tạo ra giá trị, giữ sản phẩm hoạt động an toàn và cho phép nhóm điều chỉnh khi giả thuyết hoặc điều kiện thay đổi. Bài học này hướng dẫn cách đưa ba yếu tố đó vào quyết định lộ trình: năng lực thực tế, quan hệ phụ thuộc và công việc bảo trì.

Lộ trình thể hiện hướng đi và các lựa chọn quan trọng theo thời gian. Kế hoạch thực thi chi tiết thể hiện ai làm gì, trong khoảng nào. Hai lớp này phải liên hệ được với nhau nhưng không cần giống nhau: lộ trình có thể nói “giảm lỗi thanh toán trong kỳ tới”, trong khi kế hoạch nhóm chứa các bước sửa API, thay giao diện, kiểm thử và phát hành giới hạn.

Product Manager không tự quyết định ước lượng kỹ thuật hoặc áp đặt mức sử dụng thời gian cho từng người. Vai trò của họ là làm rõ giá trị và thứ tự ưu tiên, cùng đại diện kỹ thuật, thiết kế, dữ liệu và vận hành tìm một phương án khả thi, rồi làm cho đánh đổi trở nên minh bạch.

## 2. Năng lực thực tế khác với số người có mặt

### 2.1. Ba lớp năng lực

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Năng lực danh nghĩa | Nếu chỉ tính lịch làm việc, có bao nhiêu thời gian? | 5 người × 20 ngày làm việc = 100 ngày-người |
| Năng lực có thể lập kế hoạch | Sau các khoản đã biết và dự phòng, còn bao nhiêu cho công việc dự kiến? | Còn 56 ngày-người cho bảo trì có kế hoạch và sáng kiến sản phẩm |
| Năng lực hoàn thành và phát hành | Công việc có đi hết thiết kế, phát triển, kiểm thử, vận hành và học hỏi không? | Mã đã xong nhưng thiếu kiểm thử tích hợp thì chưa phải một kết quả đã giao |

Một ngày-người là một đơn vị công sức. Nó không tương đương một ngày lịch. Công việc cần 10 ngày-người chưa chắc hoàn thành trong hai ngày với năm người, vì có phần không thể chia nhỏ, thời gian phối hợp và các bước phải làm lần lượt.

### 2.2. Lập sổ năng lực, tránh trừ hai lần

Có thể bắt đầu bằng cách tính:

```text
Năng lực cho công việc dự kiến
= Năng lực danh nghĩa
- Vắng mặt đã biết
- Hoạt động tổ chức và phối hợp
- Vận hành định kỳ
- Dự phòng cho công việc chưa biết
```

Sau đó mới phân bổ năng lực còn lại cho:

```text
Bảo trì có kế hoạch + Khám phá/kiểm chứng + Phát triển sản phẩm
```

Mỗi khoản phải có định nghĩa để không bị tính trùng. Nếu lịch trực hỗ trợ đã được trừ trong “vận hành định kỳ”, không tiếp tục trừ đúng số giờ đó ở phần dự phòng. Nếu sửa một lỗi đã biết được đưa vào danh sách bảo trì có kế hoạch, không vừa tính nó ở danh sách ấy vừa coi là phát sinh chưa biết.

Dự phòng là một lựa chọn quản trị rủi ro, không phải phần thời gian vô chủ. Căn cứ có thể là mức phát sinh ở các kỳ tương tự, số thay đổi hạ tầng đang diễn ra, lịch phát hành hoặc mức độ bất định của sản phẩm. Không có một tỷ lệ cố định phù hợp cho mọi nhóm.

### 2.3. Năng lực phải có chiều kỹ năng và chiều thời gian

Tổng 40 ngày-người còn trống không giúp được một sáng kiến nếu nó cần 18 ngày backend nhưng nhóm chỉ còn 14 ngày backend phù hợp.

Với mỗi nhóm kỹ năng quan trọng, kiểm tra:

```text
Tổng nhu cầu công việc ở kỹ năng k
≤ Năng lực khả dụng của kỹ năng k trong kỳ
```

Đây là điều kiện cần, chưa phải điều kiện đủ. Còn phải kiểm tra thời điểm. Một chuyên gia có thể rảnh tuần cuối nhưng phần việc của họ là đầu vào bắt buộc cho kiểm thử ở tuần thứ hai. Kế hoạch cộng tổng vẫn “vừa” nhưng trình tự không thể thực hiện.

Chỉ phân tách đến mức giúp ra quyết định. Một nhóm có thể cần theo dõi backend, giao diện và kiểm thử; nhóm khác cần thêm pháp chế, an toàn thông tin, nội dung hoặc vận hành. Không biến bảng năng lực thành công cụ theo dõi từng phút hay đánh giá hiệu suất cá nhân.

### 2.4. Dùng dữ liệu đã hoàn thành để kiểm tra ước lượng

Các kỳ trước giúp phát hiện kế hoạch quá lạc quan:

- Nhóm thường hoàn thành bao nhiêu hạng mục tương tự, với cách chia nhỏ tương tự?
- Từ lúc bắt đầu đến khi phát hành mất bao lâu, trong đó bao nhiêu là chờ?
- Bao nhiêu công việc chưa dự kiến đã chen vào?
- Công việc thường kẹt ở bước nào?

Không so điểm ước lượng của hai nhóm như một đơn vị năng suất chung. Nếu dùng story point, giữ việc so sánh trong ngữ cảnh nhóm và cách ước lượng ổn định. Nếu dùng ngày-người như trong ví dụ của bài, vẫn phải thể hiện độ không chắc chắn; số đo dễ đọc không làm ước lượng trở thành lời hứa chính xác.

## 3. Đưa bảo trì vào cùng bàn quyết định với tính năng

### 3.1. Tách các loại công việc thường bị gộp chung

| Loại công việc | Ví dụ | Cách đưa vào kế hoạch |
|---|---|---|
| Vận hành định kỳ | Trực hỗ trợ, xử lý yêu cầu lặp lại, kiểm tra hệ thống | Trừ khỏi năng lực trước khi nhận thêm việc |
| Khắc phục khẩn cấp | Sự cố gây gián đoạn thanh toán hoặc mất khả năng truy cập | Dùng cơ chế ưu tiên khẩn cấp; cập nhật lại phần đã cam kết |
| Bảo trì phòng ngừa | Thay thành phần sắp hết hỗ trợ, gia cố sao lưu, bổ sung cảnh báo | Có hạng mục, phạm vi, người chịu trách nhiệm và điều kiện hoàn thành |
| Cải thiện khả năng phát triển | Giảm thời gian chạy kiểm thử, tách điểm nghẽn khi phát hành | Gắn với trở ngại đo được và giả thuyết cải thiện |
| Sửa lỗi đã biết | Sửa lỗi xác nhận đơn khiến người dùng thao tác lại | Cân nhắc tác động người dùng, tần suất, mức nghiêm trọng và chi phí trì hoãn |

Tên gọi có thể khác giữa các tổ chức. Điều quan trọng là biết khoản nào đã có trong năng lực, khoản nào là việc cụ thể và khoản nào chỉ là dự phòng.

### 3.2. Viết bảo trì thành một đề xuất có thể quyết định

“Dọn nợ kỹ thuật” quá rộng để so với “tăng tỷ lệ hoàn tất thanh toán”. Hãy mô tả theo chuỗi:

```text
Hiện trạng → Tác động/rủi ro → Phạm vi can thiệp → Bằng chứng hoàn thành
```

Ví dụ giả định:

> Bộ kiểm thử thanh toán hiện bỏ qua trường hợp gửi yêu cầu lặp. Một thay đổi ở luồng thử lại có thể tạo đơn trùng. Trong kỳ này, nhóm bổ sung kiểm thử cho yêu cầu lặp và xử lý chống trùng ở phạm vi xác nhận đơn. Hoàn thành khi các trường hợp đã thống nhất chạy được trên môi trường tích hợp, có cảnh báo liên quan và có phương án quay lui được kiểm tra.

Đề xuất này cho biết người dùng được bảo vệ khỏi điều gì và tại sao việc bảo trì có liên hệ với sáng kiến sắp làm. Không cần quy đổi mọi rủi ro thành doanh thu nếu thiếu bằng chứng. Có thể ghi rõ mức độ nghiêm trọng, số luồng bị ảnh hưởng và độ chắc chắn của nhận định.

### 3.3. Không coi mọi khoản bảo trì là tùy chọn

Một số công việc là điều kiện để tiếp tục cung cấp dịch vụ hoặc để phát hành an toàn. Chúng có thể trở thành ràng buộc đầu vào của lộ trình, thay vì chỉ là một mục cạnh tranh theo điểm số với tính năng.

Ngược lại, nhãn “nợ kỹ thuật” không tự tạo quyền ưu tiên vô hạn. Với một cuộc tái cấu trúc lớn, cần hỏi:

- Nó đang cản trở mục tiêu sản phẩm cụ thể nào?
- Có cách giảm rủi ro bằng một phần việc nhỏ hơn không?
- Có thể làm theo từng lát trong lúc chuyển đổi hay phải dừng toàn bộ?
- Dấu hiệu nào cho biết nên tiếp tục, thu hẹp hoặc dừng?

Giữ kinh phí thời gian cho bảo trì không có nghĩa là mọi kỳ đều phải tiêu hết đúng tỷ lệ. Phân bổ cần được xem lại cùng mức rủi ro và kết quả đã quan sát.

## 4. Quản lý phụ thuộc bằng bằng chứng, không bằng kỳ vọng

### 4.1. Nhận diện phụ thuộc thực sự

A phụ thuộc B khi A không thể đạt một điều kiện cần thiết nếu B chưa cung cấp đầu vào tương ứng. Ví dụ:

- Giao diện cần hợp đồng API đã thống nhất để tích hợp đúng dữ liệu.
- Tính năng phân tích cần sự kiện đo lường và quy tắc tính được xác nhận.
- Phát hành cần một quyền truy cập hoặc đánh giá kiểm soát đã hoàn tất.
- Một nhóm chỉ có thể dùng nền tảng sau khi nhóm nền tảng cung cấp phiên bản tương thích.

“Hai nhóm cùng quan tâm” chưa chắc là phụ thuộc. “Đã mở một cuộc họp” cũng chưa chứng minh đầu vào sẵn sàng. Việc phân biệt này giúp tránh đưa mọi quan hệ phối hợp vào đường găng.

### 4.2. Một sổ phụ thuộc tối thiểu

| Trường | Điều cần ghi |
|---|---|
| Đầu vào cần nhận | Tài liệu, dữ liệu, khả năng hệ thống hoặc quyết định cụ thể |
| Công việc bị chặn | Hạng mục nào không thể bắt đầu hoặc hoàn tất |
| Người điều phối | Người theo dõi, làm rõ và báo động khi có thay đổi |
| Bên cung cấp | Nhóm hoặc vai trò chịu trách nhiệm tạo đầu vào |
| Mốc cần có | Thời điểm muộn nhất còn giữ được phương án hiện tại |
| Điều kiện sẵn sàng | Bằng chứng kiểm tra được, không chỉ một lời xác nhận chung |
| Độ tin cậy và tình trạng | Đã xác nhận, còn giả định, đang chặn hoặc đã giải quyết |
| Phương án thay thế | Giảm phạm vi, đổi trình tự, thử nghiệm giới hạn hoặc hoãn |

Người điều phối không nhất thiết là người làm phần việc phụ thuộc. Họ chịu trách nhiệm giúp vấn đề được nhìn thấy và có quyết định, không thể tự bảo đảm thời gian hoàn thành của một bên khác.

Ví dụ, thay “API sẽ xong tuần sau” bằng:

> Nhóm thanh toán cung cấp hợp đồng API và tài khoản thử nghiệm. Nhóm sản phẩm cần hai đầu vào này trước khi bắt đầu tích hợp. Được coi là sẵn sàng khi một giao dịch thử đi qua các trạng thái thành công, thất bại và thử lại trên môi trường tích hợp. Nếu thiếu đầu vào tại điểm kiểm tra đã thỏa thuận, chuyển sang phần giao diện độc lập và đánh giá lại mốc phát hành.

### 4.3. Vẽ luồng để thấy đường găng và điểm hội tụ

```mermaid
flowchart LR
    A["Hợp đồng API đã thống nhất"] --> B["Backend"]
    A --> C["Giao diện"]
    B --> E["Tích hợp"]
    C --> E
    D["Tài khoản thử nghiệm từ đối tác"] --> E
    E --> F["Kiểm thử toàn luồng"]
    M["Bảo trì chống trùng đã kiểm chứng"] --> F
    F --> G["Phát hành giới hạn khi đủ điều kiện"]
    G --> H["Theo dõi kết quả và chỉ số bảo vệ"]
```

Các nhánh có thể làm song song nhưng vẫn phải gặp nhau ở bước tích hợp. Một nhánh hoàn thành sớm không bù được đầu vào còn thiếu ở nhánh khác.

Trong một mạng công việc đã xác định, đường găng là chuỗi phụ thuộc có tổng thời lượng chi phối thời điểm hoàn tất sớm nhất. Khi nhiều chuỗi dùng chung một chuyên gia, xung đột nguồn lực có thể kéo dài lịch thực tế; chỉ nhìn mũi tên phụ thuộc là chưa đủ. Cần đặt chuỗi công việc cạnh lịch năng lực của nhóm.

Có thể dùng dữ liệu giả lập hoặc hợp đồng API để làm trước một phần việc. Tuy nhiên, “đã chạy với dữ liệu giả” không đồng nghĩa “đã tích hợp thật”. Ghi riêng rủi ro tích hợp và thời gian kiểm chứng còn lại.

### 4.4. Đầu tư để giảm phụ thuộc lặp lại

Nếu cùng một phụ thuộc liên tục làm lỡ kế hoạch, không chỉ tăng số cuộc họp. Có thể cân nhắc:

- Làm rõ giao diện và quyền sở hữu giữa các nhóm.
- Cung cấp môi trường thử nghiệm tự phục vụ.
- Tách phạm vi để một nhóm giao được một lát giá trị trọn vẹn.
- Chia sẻ kiến thức để giảm phụ thuộc vào một người.
- Xây dữ liệu mẫu hoặc công cụ kiểm tra tương thích.

Đây cũng là công việc dùng năng lực. Cần nêu chi phí hiện tại và kết quả mong đợi, thay vì mặc định mọi thay đổi tổ chức hoặc nền tảng sẽ có lợi ngay.

## 5. Quy trình cân đối trước khi đưa một sáng kiến vào lộ trình

### Bước 1: Giữ mục tiêu, chưa chốt giải pháp quá sớm

Bắt đầu từ vấn đề và kết quả mong muốn, chẳng hạn giảm số lần người dùng phải thử lại khi thanh toán. Ghi mức bằng chứng hiện có và điều cần kiểm chứng. Nếu nhu cầu còn chưa rõ, dành một phần năng lực cho phỏng vấn, thử nguyên mẫu hoặc phân tích dữ liệu trước khi nhận toàn bộ chi phí xây dựng.

### Bước 2: Xác định các ràng buộc phải bảo vệ

Liệt kê vận hành tối thiểu, bảo trì bắt buộc, giới hạn phát hành và điều kiện an toàn. Phân biệt mốc thật sự không thể thay đổi với mốc chỉ là kỳ vọng nội bộ. Nếu có hạn chót bên ngoài, ghi nguồn xác nhận và phạm vi bị ràng buộc; không tự biến một dự báo thành cam kết.

### Bước 3: Ước lượng theo các nhóm kỹ năng liên quan

Mời người có chuyên môn đánh giá công việc phát triển, tích hợp, kiểm thử, dữ liệu, phát hành và theo dõi sau phát hành. Với phần chưa rõ, ghi khoảng ước lượng hoặc tạo nhiệm vụ tìm hiểu có giới hạn. Đừng chỉ tính phần viết mã rồi để những bước còn lại vào “thời gian trống”.

### Bước 4: Ghép năng lực với phụ thuộc

Kiểm tra đồng thời ba câu hỏi:

1. Tổng công sức có nằm trong năng lực đã trừ các khoản khác không?
2. Từng kỹ năng có đủ trong đúng khoảng thời gian cần dùng không?
3. Đầu vào phụ thuộc có thể đến trước khi công việc bị chặn không?

Nếu một câu trả lời là “chưa biết”, đánh dấu điều kiện và người phụ trách kiểm chứng. Không tô hạng mục thành chắc chắn chỉ vì bảng tổng có số dương.

### Bước 5: Tạo các phương án đánh đổi

Khi quá tải, thử theo thứ tự phù hợp với hoàn cảnh:

- Bỏ phần chưa cần để kiểm chứng giả thuyết chính.
- Chia một sáng kiến thành các lát có thể phát hành và đo được.
- Giảm số sáng kiến chạy đồng thời, hoàn tất việc đang làm trước.
- Đổi trình tự để tháo một phụ thuộc quan trọng sớm hơn.
- Giảm tác vụ vận hành lặp lại bằng một cải tiến nhỏ.
- Hoãn hạng mục có giá trị thấp hơn hoặc độ tin cậy thấp hơn.
- Bổ sung người hoặc hỗ trợ từ nhóm khác nếu thực sự có kỹ năng và thời gian phù hợp.

Thêm người không tạo năng lực tức thì. Cần tính thời gian hướng dẫn, phối hợp, quyền truy cập và phần việc có thể tách ra. Không dùng làm thêm giờ kéo dài như giả định nền để hợp thức hóa lộ trình.

### Bước 6: Ghi lại quyết định và điểm xem xét lại

Mỗi lựa chọn quan trọng nên lưu được: chọn gì, chưa chọn gì, vì sao, giả định nào chi phối và điều kiện nào khiến phải cân đối lại. Kỳ xem lại có thể theo nhịp làm việc của nhóm, nhưng sự cố lớn hoặc phụ thuộc trễ có thể đòi hỏi quyết định sớm hơn.

## 6. Sản phẩm mẫu: lộ trình bốn tuần của một sản phẩm đặt hàng

Toàn bộ số liệu sau là giả định phục vụ học tập. Đây là một sản phẩm đặt hàng có luồng thanh toán và xuất hóa đơn. Nhóm muốn cải thiện trải nghiệm giao dịch, đồng thời xử lý các điểm yếu đã biết trong hệ thống. Không suy ra định mức nhân sự từ ví dụ này.

### 6.1. Tính phần có thể nhận vào kế hoạch

Nhóm có 2 kỹ sư backend, 2 kỹ sư giao diện và 1 người chuyên kiểm thử. Kỳ kế hoạch có 20 ngày làm việc.

| Khoản | Ngày-người | Diễn giải |
|---|---:|---|
| Năng lực danh nghĩa | 100 | 5 × 20 |
| Vắng mặt đã biết | −8 | Các ngày đã xác nhận không làm việc |
| Hoạt động tổ chức và phối hợp | −12 | Không bao gồm phần vận hành ở dòng tiếp theo |
| Vận hành định kỳ | −10 | Hỗ trợ thường kỳ, không gồm sự cố bất ngờ |
| Còn trước dự phòng | 70 | 100 − 8 − 12 − 10 |
| Dự phòng phát sinh | −14 | Dựa trên giả định rủi ro của kỳ học tập này |
| Năng lực cho công việc dự kiến | **56** | 70 − 14 |

Sau khi xem lịch từng người và phân bổ các khoản trên, nhóm có bảng năng lực sau. Mỗi ngày chỉ được tính vào một cột nguồn lực; không cộng lại cùng một người ở nhiều kỹ năng.

| Phân bổ | Backend | Giao diện | Kiểm thử | Tổng |
|---|---:|---:|---:|---:|
| Năng lực cho công việc dự kiến | 24 | 22 | 10 | 56 |
| Bảo trì có kế hoạch | 10 | 4 | 2 | 16 |
| Còn cho các sáng kiến | **14** | **18** | **8** | **40** |

Gói bảo trì 16 ngày-người gồm gia cố xử lý yêu cầu lặp ở thanh toán, bổ sung kiểm thử liên quan và cập nhật phần theo dõi lỗi. Đây là các việc đã được định nghĩa, không phải phần dự phòng 14 ngày-người. Trong ví dụ, nhóm coi gói này là điều kiện cần trước khi mở rộng luồng thanh toán.

### 6.2. Các lựa chọn sản phẩm

Các sáng kiến đã được thu hẹp để có thể thử nghiệm. Con số dưới đây là ước lượng trung tâm cho bài tập, chưa thay thế việc kiểm tra trình tự thực hiện.

| Mã | Sáng kiến và kết quả cần kiểm chứng | Backend | Giao diện | Kiểm thử | Tổng |
|---|---|---:|---:|---:|---:|
| R1 | Cải thiện thông báo và luồng thử lại thanh toán, kiểm chứng khả năng giảm người dùng phải thao tác lại | 8 | 10 | 4 | 22 |
| R2 | Xuất hóa đơn tự phục vụ cho nhóm khách hàng đang phải nhờ hỗ trợ | 10 | 4 | 2 | 16 |
| R3 | Hiển thị trạng thái đơn rõ hơn để giảm yêu cầu hỏi tiến độ | 2 | 4 | 2 | 8 |

Giả định nghiên cứu và dữ liệu hiện có khiến R1 là ưu tiên sản phẩm cao nhất. R2 cũng có giá trị nhưng còn cần một đầu vào về dữ liệu hóa đơn. R3 ít công sức backend hơn và có thể phát hành độc lập với R2.

Nếu chọn R1 + R2:

```text
Tổng công sức: 22 + 16 = 38 ≤ 40
Backend:       8 + 10 = 18 > 14  → vượt 4 ngày-người
Giao diện:    10 +  4 = 14 ≤ 18
Kiểm thử:      4 +  2 =  6 ≤  8
```

Tổng còn 2 ngày-người nhưng phương án vẫn không khả thi với cơ cấu năng lực hiện tại. Thời gian trống của giao diện hoặc kiểm thử không tự động chuyển thành thời gian backend. Nếu muốn chuyển giao công việc, nhóm phải xác nhận có người đủ kỹ năng và tính cả chi phí phối hợp.

Một phương án ban đầu là bảo vệ bảo trì, chọn R1 + R3 và chưa nhận R2 vào phần dự kiến thực hiện:

```text
Sáng kiến: 22 + 8 = 30 ngày-người
Bảo trì:           16 ngày-người
Tổng dự kiến:      46 ngày-người
Năng lực dự kiến:  56 ngày-người
Còn chưa phân bổ:  10 ngày-người
```

Kiểm tra theo kỹ năng cho tổng bảo trì + R1 + R3:

| Kỹ năng | Nhu cầu | Năng lực | Còn lại |
|---|---:|---:|---:|
| Backend | 10 + 8 + 2 = 20 | 24 | 4 |
| Giao diện | 4 + 10 + 4 = 18 | 22 | 4 |
| Kiểm thử | 2 + 4 + 2 = 8 | 10 | 2 |
| Tổng | **46** | **56** | **10** |

10 ngày-người chưa phân bổ này nằm ngoài dự phòng phát sinh đã trừ từ đầu. Nhóm có thể dùng một phần cho khám phá R2 hoặc để linh hoạt xử lý bất định đã nhận diện, nhưng phải quyết định rõ trước khi tiêu dùng. Không tự động nhận thêm toàn bộ R2 chỉ để làm đầy bảng.

### 6.3. Kiểm tra phụ thuộc trước khi coi là phương án khả thi

| Hạng mục | Phụ thuộc | Bằng chứng cần có | Ảnh hưởng nếu trễ |
|---|---|---|---|
| R1 | Xử lý chống trùng từ gói bảo trì | Kịch bản gửi lặp được kiểm tra ở môi trường tích hợp | Chưa đủ điều kiện mở luồng thử lại cho người dùng |
| R1 | Tài khoản thử nghiệm từ bên cung cấp thanh toán | Chạy được các trạng thái giao dịch đã thống nhất | Có thể làm trước một phần giao diện nhưng chưa hoàn tất kiểm thử tích hợp |
| R2 | Quy tắc và dữ liệu hóa đơn được xác nhận | Bộ mẫu có kết quả mong đợi được người phụ trách nghiệp vụ kiểm tra | Chưa đủ cơ sở xác nhận đầu ra xuất hóa đơn đúng |
| R3 | Trạng thái đơn hiện có ổn định | Dữ liệu mẫu và quy tắc chuyển trạng thái được xác nhận | Cần giới hạn phạm vi trạng thái hiển thị |

Sau đó, nhóm dựng trình tự dự kiến:

1. Ưu tiên phần bảo trì đang chặn R1 và kiểm tra đầu vào từ bên cung cấp.
2. Làm phần giao diện R1 có thể tách độc lập, không coi đó là hoàn tất tích hợp.
3. Chỉ mở bước kiểm thử trọn luồng khi cả backend, giao diện và tài khoản thử nghiệm đủ điều kiện.
4. Bố trí R3 sao cho không tranh người kiểm thử đúng lúc R1 cần hoàn tất.
5. Chừa thời gian theo dõi phát hành giới hạn, không đặt mọi việc xây dựng kết thúc vào ngày cuối cùng.

Bảng tổng chưa chứng minh từng bước trên đều xếp vừa lịch. Nhóm phải xác nhận lịch chi tiết và độ dài các bước nối tiếp trước khi đưa ra một cửa sổ phát hành đáng tin cậy. Nếu chưa có xác nhận phụ thuộc bên ngoài, R1 cần mang nhãn có điều kiện.

### 6.4. Thể hiện trên lộ trình

Một cách biểu đạt phù hợp cho ví dụ:

| Khoảng định hướng | Kết quả ưu tiên | Phạm vi và điều kiện |
|---|---|---|
| Hiện tại | Giảm lỗi và thao tác lại khi thanh toán | Bảo trì chống trùng và R1; phát hành giới hạn sau khi đủ điều kiện tích hợp |
| Kế tiếp | Giảm việc hỏi trạng thái đơn | R3, bố trí theo năng lực kiểm thử còn lại |
| Sau đó | Giảm yêu cầu hỗ trợ xuất hóa đơn | R2 chưa cam kết xây dựng trong kỳ; cần xác nhận dữ liệu và năng lực backend |

Nếu hai hạng mục thực sự chạy đồng thời, lộ trình có thể thể hiện chúng trong cùng cửa sổ. Các nhãn “hiện tại, kế tiếp, sau đó” thể hiện thứ tự và độ chắc chắn tương đối, không tự tạo một ngày hoàn thành.

### 6.5. Sản phẩm đầu ra: bản ghi quyết định có điều kiện

Bản ghi sau là đầu ra hoàn chỉnh cho **quyết định phạm vi**, không phải xác nhận rằng sản phẩm đã được phát hành. Các vai trò điều phối và quy tắc nghiệm thu dưới đây là giả định thiết kế thêm của tình huống học tập.

| Trường quyết định | Nội dung chốt cho phương án PM-RM-04 |
|---|---|
| Mục tiêu giữ lại | Ưu tiên giảm thao tác lại khi thanh toán; tiếp theo giảm yêu cầu hỏi trạng thái đơn |
| Phạm vi dự kiến | Gói bảo trì chống trùng 16 ngày-người, R1 22 ngày-người và R3 8 ngày-người; chưa nhận xây dựng R2 |
| Năng lực sử dụng | 46/56 ngày-người; backend 20/24, giao diện 18/22, kiểm thử 8/10 |
| Phần chưa phân bổ | Backend 4, giao diện 4, kiểm thử 2 ngày-người; mọi việc khám phá R2 phải được duyệt trong giới hạn này |
| Dự phòng tách riêng | 14 ngày-người đã trừ trước khi có mức 56; không cộng vào phần chưa phân bổ 10 |
| Chủ trì quyết định | PM ghi lựa chọn và tác động; đại diện kỹ thuật xác nhận ước lượng/lịch, người phụ trách kiểm thử xác nhận bằng chứng chất lượng |
| Phụ thuộc còn mở của R1 | Đại diện tích hợp thanh toán điều phối tài khoản thử nghiệm; cần trước bước tích hợp; sẵn sàng khi chạy được các trạng thái thành công, thất bại và thử lại |
| Điều kiện mở phát hành R1 | Hoàn tất chống trùng, kiểm thử toàn luồng và kiểm tra phương án quay lui; xác nhận lịch còn thời gian theo dõi sau phát hành |
| Phương án nếu đầu vào trễ | Giữ R1 ở trạng thái có điều kiện; chỉ chuyển R3 lên khi trạng thái đơn đã được xác nhận và lịch kiểm thử không xung đột; không bỏ điều kiện chống trùng |
| Việc chưa chọn và hệ quả | R2 tiếp tục cần hỗ trợ xuất hóa đơn thủ công; PM ghi rõ đánh đổi này để xem lại sau khi đủ dữ liệu và năng lực backend |
| Bằng chứng học hỏi | Theo dõi tỷ lệ người phải thao tác lại trong các phiên thanh toán thuộc phạm vi R1; đối chiếu thêm số đơn trùng và lỗi giao dịch trong cùng phạm vi, cùng cửa sổ quan sát |
| Tín hiệu cân đối lại | Trước tích hợp nếu chưa đủ đầu vào; ngay khi phát sinh vượt dự phòng hoặc có sự cố chất lượng; sau phát hành giới hạn trước khi mở rộng |

**Quy tắc nghiệm thu quyết định** giúp người khác áp dụng nhất quán, kể cả khi điều kiện thay đổi:

| Given: điều kiện đầu vào | When: tình huống cần quyết định | Then: quyết định và bằng chứng cần lưu |
|---|---|---|
| Sau bảo trì còn backend 14, giao diện 18, kiểm thử 8 ngày-người | Đề nghị chọn R1 + R2 với nhu cầu 18, 14, 6 | Không nhận nguyên gói; ghi thiếu 4 backend, chọn R1 + R3 như phương án hiện tại hoặc ước lượng lại một lát khác trước khi đổi phạm vi |
| R1 cần tài khoản thử nghiệm trước tích hợp, nhưng chưa chạy được các trạng thái đã thống nhất | Đến điểm kiểm tra đầu vào | Không đánh dấu tích hợp sẵn sàng; đại diện tích hợp ghi chặn và PM cập nhật dự báo, chỉ đẩy R3 lên nếu đủ điều kiện riêng |
| Phát sinh thực tế 20 thay vì 14 ngày-người, phần vượt gồm 4 backend và 2 giao diện | Cân đối lại phần công việc dự kiến | Dùng năng lực mới 20, 20, 10; gói đã chọn vẫn vừa nhưng backend không còn dư, tạm chưa duyệt thêm khám phá dùng backend cho tới khi kiểm tra lại lịch |
| Chống trùng và kiểm thử đã đạt, đầu vào đủ, lịch và phương án quay lui đã xác nhận | Xét phát hành R1 giới hạn | Cho phép chuyển sang bước phát hành giới hạn theo quyết định của người chịu trách nhiệm; theo dõi cả kết quả và chất lượng, không tự động mở rộng chỉ vì mã đã xong |

Ba lựa chọn thiết kế cần giữ khi dùng lại mẫu:

1. **Chọn theo kỹ năng, không chỉ theo tổng:** R1 + R3 giữ được ưu tiên thanh toán mà không giả định người giao diện có thể bù 4 ngày backend còn thiếu của R1 + R2.
2. **Bảo vệ điều kiện chống trùng:** Bảo trì gắn trực tiếp với an toàn của R1, nên cắt nó để nhận tính năng khác sẽ làm mất cơ sở phát hành, không chỉ đổi tỷ lệ phân bổ.
3. **Tách quyết định phạm vi khỏi cam kết ngày:** Bản ghi cho phép chốt việc dự kiến làm ngay cả khi còn chờ xác nhận tài khoản thử nghiệm và lịch tích hợp; người đọc nhìn thấy rõ điều kiện và điểm xem lại thay vì nhận một ngày thiếu căn cứ.

## 7. Cân đối lại khi điều kiện thay đổi

### 7.1. Khi phát sinh dùng hết dự phòng

Giả sử sự cố trong kỳ tiêu thụ 20 ngày-người thay vì mức dự phòng 14. Phần vượt là 6 ngày-người, gồm 4 backend và 2 giao diện. Không trừ cả 20 lần nữa vì kế hoạch ban đầu đã trừ 14.

```text
Năng lực công việc dự kiến mới = 56 − (20 − 14) = 50
Backend mới = 24 − 4 = 20
Giao diện mới = 22 − 2 = 20
Kiểm thử mới = 10
```

Gói bảo trì + R1 + R3 vẫn cần 46 ngày-người và còn nằm trong giới hạn từng kỹ năng: backend 20, giao diện 18, kiểm thử 8. Tuy nhiên, backend không còn dư. Những phần chưa phân bổ phải giảm tương ứng; không thể vừa giữ nguyên toàn bộ phần khám phá bổ sung vừa nói rằng sự cố đã được hấp thụ mà chưa kiểm tra.

Ngay cả khi tổng vẫn vừa, sự cố xảy ra đúng tuần tích hợp có thể khiến lịch không còn vừa. Vì vậy phải kiểm tra lại thứ tự, mức độ gián đoạn và thời gian phục hồi ngữ cảnh, không chỉ cập nhật phép trừ.

### 7.2. Khi phụ thuộc đến muộn

Nếu tài khoản thử nghiệm R1 không sẵn sàng tại mốc đã thỏa thuận:

- Xác nhận phần nào thực sự bị chặn và phần nào có thể hoàn thành độc lập.
- Không mở rộng phạm vi giao diện chỉ để giữ người bận.
- Đánh giá có nên đẩy R3 lên trước mà không tạo thêm xung đột kiểm thử.
- Cập nhật dự báo R1 hoặc thu hẹp lát phát hành nếu vẫn kiểm chứng được giả thuyết an toàn.
- Báo rõ thay đổi điều kiện, lựa chọn và tác động đến kỳ vọng lộ trình.

Không nên “gỡ chặn” bằng cách bỏ qua kiểm thử thanh toán hoặc bỏ điều kiện chống trùng vốn được xác định là cần thiết.

### 7.3. Khi có yêu cầu mới được coi là khẩn cấp

Yêu cầu mới cần đi kèm một quyết định thay thế:

> Nếu nhận việc này ngay, công việc nào dừng hoặc chuyển ra sau? Năng lực ở kỹ năng nào bị sử dụng? Có điều kiện an toàn nào không được cắt?

Tạo cơ chế ưu tiên khẩn cấp với tiêu chí rõ ràng, chẳng hạn tác động nghiêm trọng đang diễn ra. Nếu mọi yêu cầu đều được gắn nhãn khẩn cấp, lộ trình sẽ trở thành lịch phản ứng và nhóm không còn khả năng kiểm chứng các giả thuyết dài hơn.

## 8. Truyền đạt đánh đổi để các bên có thể quyết định

Một thông báo thay đổi lộ trình cần đủ bốn ý: mục tiêu giữ lại, giới hạn đã xác nhận, lựa chọn đề xuất và tác động đến việc chưa làm.

Ví dụ dựa trên tình huống giả định:

> Đề xuất kỳ này là giữ gói bảo trì thanh toán, triển khai R1 và R3. R1 + R2 tuy chỉ cần 38 trên 40 ngày-người cho sáng kiến nhưng vượt năng lực backend 4 ngày-người. R2 vì vậy chưa nằm trong phạm vi xây dựng của kỳ này. Phần thời gian còn lại có thể dùng để làm rõ dữ liệu hóa đơn sau khi nhóm xác nhận phân bổ. Dự báo phát hành R1 vẫn phụ thuộc tài khoản thử nghiệm và việc hoàn tất kiểm thử trọn luồng.

Cách nói này không đổ lỗi cho một nhóm và không hứa rằng thêm người sẽ tự giải quyết được vấn đề. Nó làm rõ lựa chọn đang chờ quyết định và điều kiện của dự báo.

Một bản ghi quyết định ngắn có thể dùng mẫu:

```text
Mục tiêu sản phẩm:
Phương án được chọn và phạm vi:
Bảo trì/điều kiện an toàn được bảo vệ:
Năng lực dùng và kỹ năng giới hạn:
Phụ thuộc chưa giải quyết, người điều phối, mốc cần có:
Việc chưa chọn và hệ quả:
Giả định và mức độ tin cậy:
Thời điểm hoặc tín hiệu để cân đối lại:
```

Cập nhật nơi các bên đang dùng để theo dõi lộ trình, thay vì chỉ thông báo trong một cuộc họp rồi để bản kế hoạch cũ tiếp tục lưu hành.

## 9. Theo dõi cả giá trị, khả năng giao hàng và sức khỏe sản phẩm

Không dùng tỷ lệ bận rộn của từng người làm thước đo chính cho chất lượng lộ trình. Một nhóm kín lịch vẫn có thể không phát hành được gì nếu các việc cùng chờ một đầu vào.

| Góc nhìn | Dấu hiệu nên quan sát | Quyết định có thể hỗ trợ |
|---|---|---|
| Giá trị sản phẩm | Tỷ lệ hoàn tất tác vụ, yêu cầu hỗ trợ, phản hồi sau phát hành | Tiếp tục, chỉnh hoặc dừng giải pháp |
| Luồng hoàn thành | Công việc đang làm đồng thời, thời gian chờ, thời gian từ bắt đầu đến phát hành | Giảm việc mở mới, tháo điểm nghẽn |
| Phát sinh | Công sức ngoài kế hoạch theo nguyên nhân | Điều chỉnh dự phòng hoặc xử lý nguồn phát sinh |
| Phụ thuộc | Việc bị chặn, thời gian chặn, đầu vào trễ lặp lại | Đổi trình tự, thỏa thuận đầu vào, đầu tư giảm phụ thuộc |
| Chất lượng và vận hành | Sự cố, lỗi tái diễn, mức đáp ứng mục tiêu độ tin cậy đã thống nhất | Bảo vệ hoặc tăng phần bảo trì |
| Khả năng dự báo | Chênh lệch dự báo với thực tế và nguyên nhân | Cải thiện cách chia nhỏ, ước lượng và cập nhật điều kiện |

Chọn ít chỉ số đủ phục vụ quyết định và thống nhất định nghĩa. Ví dụ “công việc bị chặn” cần chỉ rõ bắt đầu ghi nhận khi nào và kết thúc khi nào. Không thưởng cho việc đổi nhãn để làm số đẹp hơn.

Với một sáng kiến vừa phát hành, kiểm tra cả chỉ số mục tiêu lẫn chỉ số bảo vệ. Trong R1, giảm thao tác lại sẽ không có ý nghĩa nếu đi kèm tăng đơn trùng hoặc lỗi giao dịch. Cân đối năng lực còn bao gồm thời gian theo dõi và sửa sau phát hành, không kết thúc ngay khi bật tính năng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao gây vấn đề | Cách xử lý |
|---|---|---|
| Lấy số người nhân ngày rồi nhận đủ việc | Bỏ qua nghỉ phép, phối hợp, vận hành và phát sinh | Lập các khoản trừ không trùng nhau; trong mẫu, nhận việc dự kiến theo 56 chứ không theo 100 ngày-người |
| Chỉ so tổng công sức | Che mất kỹ năng khan hiếm và xung đột thời điểm | Chặn R1 + R2 vì thiếu 4 backend dù tổng 38 nhỏ hơn 40; sau đó kiểm tra lịch từng bước |
| Gộp toàn bộ bảo trì vào dự phòng | Không còn thời gian cho việc đã biết phải làm | Tách gói bảo trì 16 có đầu ra cụ thể khỏi dự phòng phát sinh 14; ghi rõ khoản nào được dùng khi phát sinh |
| Cắt bảo trì đầu tiên khi có yêu cầu mới | Chuyển chi phí hiện tại thành rủi ro vận hành về sau | Giữ chống trùng là điều kiện R1; hoãn hoặc thu hẹp sáng kiến khác trước, ghi rủi ro nếu đề xuất thay đổi điều kiện |
| Coi lời hứa đầu vào là đã sẵn sàng | Phát hiện chặn quá muộn ở tích hợp | Đặt mốc trước tích hợp và yêu cầu bản ghi chạy các trạng thái thành công, thất bại, thử lại thay cho nhãn “đã có tài khoản” |
| Mở thêm việc khi đang bị chặn | Tăng việc dở dang và tranh nguồn lực khi mọi thứ cùng được mở khóa | Ưu tiên tháo chặn; chỉ kéo R3 lên khi người kiểm thử còn lịch và việc đó có thể hoàn thành độc lập |
| Ép mọi người sử dụng hết 100% lịch | Không còn chỗ hấp thụ biến động và hỗ trợ nhau | Giữ phần chưa phân bổ 4/4/2 có chủ đích; duyệt công việc khám phá trong giới hạn đó, không nhận cả R2 để làm đầy lịch |
| Dùng tăng ca như năng lực thường xuyên | Che kế hoạch thiếu thực tế và khó duy trì | Hoãn xây dựng R2 hoặc ước lượng lại lát nhỏ hơn; không cộng thời gian ngoài lịch như năng lực chắc chắn |
| Giữ ngày cũ sau khi điều kiện đã thay đổi | Tạo cam kết không còn cơ sở | Khi tài khoản thử nghiệm trễ, ghi R1 có điều kiện, kiểm tra lại lịch tích hợp và cập nhật dự báo ở nơi đang công bố lộ trình |
| Chỉ hỏi “xong chưa?” | Không thấy điều đang ngăn hoàn tất hoặc giá trị sau phát hành | Hỏi đang thiếu bằng chứng đầu vào nào, ai cần quyết định và sau phát hành R1 có giảm thao tác lại mà không tăng đơn trùng không |

## Bài thực hành

Sáu bài dưới đây có thể giải độc lập, tăng dần từ tính năng lực đến ra quyết định và truyền đạt. Mỗi bài dùng số liệu giả định; không thêm người, tăng ca hoặc chuyển kỹ năng nếu đề chưa cho phép. Các bộ ba số luôn theo thứ tự **backend / giao diện / kiểm thử**, đơn vị ngày-người.

1. **Kiểm tra phương án sáng kiến.** Sau bảo trì, năng lực cho sáng kiến là 14/18/8, tổng 40. R1 cần 8/10/4 và R2 cần 10/4/2. Lập bảng nhu cầu, năng lực, phần dư hoặc thiếu theo từng kỹ năng và tổng; kết luận có thể nhận nguyên phương án R1 + R2 hay không, kèm lý do.
2. **Phân biệt khoản linh hoạt.** Năng lực công việc dự kiến là 24/22/10, tổng 56, đã trừ dự phòng 14. Bảo trì cần 10/4/2, R1 cần 8/10/4, R3 cần 2/4/2. Tính phần chưa phân bổ theo kỹ năng và tổng. Viết hai câu giải thích vì sao không được báo còn 24 ngày-người trống để nhận thêm việc dự kiến.
3. **Xử lý phát sinh vượt mức.** Năng lực dự kiến ban đầu là 24/22/10 sau khi đã trừ dự phòng 14. Sự cố thực tế tiêu thụ 20, phần vượt gồm 4 backend và 2 giao diện. Bảo trì vẫn cần 10/4/2, R1 + R3 cần 10/14/6. Xuất bảng năng lực mới, phần còn sau bảo trì, nhu cầu sáng kiến và phần dư; kết luận phương án có vừa cơ cấu nguồn lực không và còn điều kiện nào phải kiểm tra trước khi giữ dự báo.
4. **Xử lý phụ thuộc trễ.** R1 cần tài khoản thử nghiệm thanh toán đi được ba trạng thái thành công, thất bại và thử lại. Giả định tích hợp dự kiến bắt đầu ngày làm việc thứ 6 của kỳ; R3 chỉ làm trước được nếu không tranh lịch kiểm thử. Viết một dòng sổ phụ thuộc đủ đầu vào, công việc bị chặn, người điều phối theo vai trò, bên cung cấp, bằng chứng sẵn sàng, mốc cần có và phương án nếu trễ. Nêu rõ mốc kiểm tra bạn chọn là giả định, không phải cam kết của đối tác.
5. **Phản biện cắt điều kiện an toàn.** Sau bảo trì, backend chỉ còn 14; R1 + R2 cần 18 backend. Bảo trì gồm chống trùng và kiểm thử là điều kiện phát hành R1. Một bên liên quan đề nghị bỏ kiểm thử chống trùng để đưa R2 vào kỳ. Viết phản hồi 3–5 câu, đưa ra phương án thay thế vẫn giữ mục tiêu thanh toán, chỉ rõ việc hoãn/thu hẹp và bằng chứng phải có nếu đổi phạm vi. Không giả định thời gian kiểm thử thay thế được backend.
6. **Tổng hợp thông báo lộ trình.** PM đang đề xuất bảo trì + R1 + R3, dùng 46/56 ngày-người, còn 4/4/2; R2 chưa được chọn vì R1 + R2 vượt 4 backend sau bảo trì. Tài khoản thử nghiệm và lịch tích hợp R1 chưa xác nhận; cần xem lại khi đầu vào trễ hoặc phát sinh vượt dự phòng. Viết thông báo tối đa sáu câu có mục tiêu, lựa chọn, việc chưa nhận, giới hạn, phụ thuộc và tín hiệu cân đối lại. Không biến dự báo có điều kiện thành ngày cam kết.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.**

| Nguồn lực | R1 + R2 | Năng lực | Phần còn |
|---|---:|---:|---:|
| Backend | 18 | 14 | −4 |
| Giao diện | 14 | 18 | 4 |
| Kiểm thử | 6 | 8 | 2 |
| Tổng | 38 | 40 | 2 |

Không nhận nguyên phương án: dư tổng 2 không bù được thiếu 4 backend. Muốn thay đổi kết luận phải thu hẹp rồi ước lượng lại hoặc xác nhận thêm năng lực backend thực sự, không tự chuyển thời gian giữa các kỹ năng.

**Bài 2.** Tổng nhu cầu là 20/18/8, bằng 46; phần còn là 4/4/2, bằng 10. Khoản 10 nằm trong năng lực 56 sau khi đã trừ dự phòng, nên là phần chưa phân bổ cho công việc dự kiến. Cộng 14 dự phòng để báo còn 24 trống sẽ tiêu cả khoản bảo vệ phát sinh, làm thay đổi chính sách rủi ro mà không nói rõ; hai khoản không đồng nhất.

**Bài 3.** Chỉ trừ phần vượt 20 − 14 = 6 vì dự phòng đã được tính từ đầu:

| Phân bổ | Backend | Giao diện | Kiểm thử | Tổng |
|---|---:|---:|---:|---:|
| Năng lực dự kiến mới | 20 | 20 | 10 | 50 |
| Bảo trì cần giữ | 10 | 4 | 2 | 16 |
| Còn cho sáng kiến | 10 | 16 | 8 | 34 |
| Nhu cầu R1 + R3 | 10 | 14 | 6 | 30 |
| Còn sau toàn bộ phương án | 0 | 2 | 2 | 4 |

Phương án vẫn vừa tổng và từng kỹ năng, nhưng backend không còn dư. Phải kiểm tra thời điểm sự cố, khả năng quay lại công việc, lịch tích hợp và phụ thuộc trước khi giữ dự báo; công sức vừa không chứng minh lịch còn vừa.

**Bài 4.** Một dòng mẫu hợp lệ:

| Đầu vào / công việc bị chặn | Điều phối / bên cung cấp | Bằng chứng sẵn sàng | Mốc cần có / tình trạng | Nếu trễ |
|---|---|---|---|---|
| Tài khoản thử nghiệm; chặn tích hợp toàn luồng R1 | Đại diện tích hợp thanh toán / bộ phận tích hợp của nhà cung cấp | Tài khoản đúng quyền trên môi trường thử nghiệm, có bản ghi chạy các trạng thái thành công, thất bại và thử lại | Giả định kiểm tra cuối ngày làm việc thứ 5, trước bước tích hợp ngày 6; chưa có xác nhận của nhà cung cấp | Ghi chặn, báo PM xem lại dự báo R1; tiếp tục phần độc lập hoặc đẩy R3 lên chỉ khi dữ liệu trạng thái và lịch kiểm thử cho phép |

Mốc kiểm tra đứng trước bước cần dùng và điều kiện sẵn sàng có bằng chứng thực thi, thay vì chỉ có lời hứa “đã tạo tài khoản”. Nếu thời gian khắc phục cần dài hơn khoảng cách giữa hai mốc, phải đưa điểm kiểm tra sớm hơn hoặc đổi lịch tích hợp.

**Bài 5.** “Tôi đề xuất giữ phần chống trùng và kiểm thử vì đây là điều kiện an toàn để mở R1. Bỏ kiểm thử không tự tạo thêm 4 ngày backend còn thiếu của R1 + R2. Ta giữ ưu tiên thanh toán, tiếp tục hoãn xây dựng R2 và chỉ làm rõ dữ liệu hóa đơn bằng phần năng lực được duyệt. Nếu muốn nhận một lát R2 nhỏ hơn, cần xác nhận giá trị độc lập, ước lượng lại theo kỹ năng và kiểm tra lịch trước khi đổi phạm vi.” Phản hồi đưa ra lựa chọn khả thi thay vì chỉ từ chối, đồng thời không dùng điều kiện an toàn làm khoản bù nguồn lực.

**Bài 6.** “Mục tiêu kỳ này là giảm thao tác lại khi thanh toán và giảm yêu cầu hỏi trạng thái đơn. Đề xuất giữ bảo trì chống trùng, làm R1 và R3, sử dụng 46 trên 56 ngày-người. R2 chưa nhận xây dựng vì R1 + R2 vượt 4 ngày backend sau bảo trì. Phần chưa phân bổ là 4 backend, 4 giao diện và 2 kiểm thử, không phải phần dự phòng phát sinh đã trừ. Dự báo R1 còn phụ thuộc tài khoản thử nghiệm, lịch tích hợp và bằng chứng phát hành an toàn. Nhóm sẽ cân đối lại khi đầu vào trễ hoặc phát sinh vượt dự phòng.” Sáu câu tách rõ quyết định phạm vi khỏi dự báo có điều kiện, không tạo ngày cam kết giả.

</details>

## Câu hỏi tự kiểm tra

1. Công việc được ước lượng 10 ngày-người có nhất thiết xong trong hai ngày lịch nếu có năm người không? Vì sao?
2. PM và đại diện kỹ thuật chịu trách nhiệm khác nhau thế nào khi cân đối lộ trình?
3. Hai nhóm cùng quan tâm một tính năng có đủ để gọi là phụ thuộc không? Cần chỉ ra điều gì để ghi vào sổ phụ thuộc?
4. Vì sao giao diện chạy với dữ liệu giả không phải bằng chứng rằng sáng kiến đã tích hợp xong?
5. Tại sao không nên dùng story point để xếp hạng năng suất giữa các nhóm?
6. Sau phát hành giới hạn R1, người dùng ít phải thao tác lại hơn nhưng đơn trùng tăng. Có nên mở rộng chỉ vì chỉ số mục tiêu tốt lên không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

**Câu 1.** Không. Ngày-người đo công sức, còn ngày lịch chịu ảnh hưởng của các bước nối tiếp, kỹ năng, chờ đợi và phối hợp; không phải mọi phần việc đều chia đều được cho năm người.

**Câu 2.** PM làm rõ mục tiêu, ưu tiên và đánh đổi, rồi truyền đạt lựa chọn. Đại diện kỹ thuật cùng nhóm chuyên môn xác nhận ước lượng, điều kiện kỹ thuật và lịch khả thi; PM không tự áp đặt các giá trị này để ép lộ trình vừa.

**Câu 3.** Chưa đủ. Cần một đầu vào cụ thể từ bên cung cấp mà thiếu nó thì một bước của bên nhận không thể đạt điều kiện cần thiết; ghi công việc bị chặn và bằng chứng sẵn sàng để phân biệt phụ thuộc với việc chỉ cần phối hợp.

**Câu 4.** Dữ liệu giả chỉ kiểm chứng phần hành vi trong những giả định đã mô phỏng. Hợp đồng thực, quyền truy cập và các trạng thái lỗi có thể khác, nên còn phải kiểm thử với đầu vào và môi trường tích hợp đã thống nhất.

**Câu 5.** Story point là ước lượng tương đối theo quy ước và ngữ cảnh của nhóm, không có tỷ lệ chuyển đổi chung giữa các nhóm. Xếp hạng như vậy có thể thưởng cho việc đổi thang điểm, thay vì cải thiện giá trị hay luồng hoàn thành.

**Câu 6.** Không. Đơn trùng là chỉ số bảo vệ của luồng thanh toán, nên kết quả mục tiêu tốt hơn chưa đủ điều kiện mở rộng. Nhóm cần dừng bước mở rộng, điều tra và xử lý theo điều kiện an toàn/phương án quay lui đã thống nhất trước khi xem xét tiếp.

</details>

## Checklist nghiệm thu

- [ ] Xác định được mục tiêu người dùng và kết quả cần kiểm chứng cho từng sáng kiến được chọn.
- [ ] Tính lại năng lực danh nghĩa, vắng mặt, phối hợp, vận hành và dự phòng; mỗi khoản chỉ được trừ một lần.
- [ ] Tách rõ bảo trì có kế hoạch, dự phòng chưa biết và phần năng lực chưa phân bổ; kiểm tra tổng các khoản khớp sổ năng lực.
- [ ] So nhu cầu với năng lực ở từng kỹ năng, không chỉ ở cột tổng; không tính cùng một người toàn thời gian vào hai kỹ năng.
- [ ] Kiểm tra công việc nối tiếp và xung đột theo thời điểm, có thời gian tích hợp, kiểm thử và theo dõi sau phát hành.
- [ ] Gói bảo trì được bảo vệ có phạm vi, người phụ trách và bằng chứng hoàn thành cụ thể, không chỉ mang nhãn “nợ kỹ thuật”.
- [ ] Mỗi phụ thuộc có đầu vào, công việc bị chặn, bên cung cấp, người điều phối và mốc cần có được ghi rõ.
- [ ] Điều kiện sẵn sàng dùng bằng chứng có thể kiểm tra; không lấy lời hứa hoặc kết quả chạy dữ liệu giả làm bằng chứng tích hợp thật.
- [ ] Có phương án khi phụ thuộc trễ, chỉ rõ việc đổi trình tự/hoãn và điều kiện an toàn không được bỏ.
- [ ] Thử tính lại tình huống phát sinh vượt dự phòng, chỉ trừ phần vượt và kiểm tra lại cả kỹ năng lẫn lịch.
- [ ] Bản ghi quyết định nêu việc chọn/chưa chọn, giả định chưa xác nhận, tín hiệu xem lại; lộ trình đang lưu hành phản ánh đúng bản ghi.
- [ ] Chốt định nghĩa chỉ số kết quả và chỉ số bảo vệ, phạm vi/cửa sổ quan sát và người quyết định mở rộng hoặc quay lui.

## Điểm cần nhớ

Lộ trình khả thi được tạo từ lựa chọn, không phải từ phép cộng mọi yêu cầu. Trước khi nhận một sáng kiến, cần nhìn thấy năng lực thực tế theo kỹ năng và thời gian, đầu vào phụ thuộc có thể kiểm tra, cùng phần bảo trì cần để sản phẩm tiếp tục vận hành và phát triển.

Khi điều kiện thay đổi, điều chỉnh phạm vi, trình tự hoặc dự báo một cách công khai. Giữ mục tiêu người dùng và điều kiện an toàn làm điểm tựa; dùng dữ liệu giao hàng, chất lượng và kết quả sản phẩm để cải thiện lần cân đối tiếp theo.

## Tài liệu tham khảo

1. [Atlassian Agile Coach: Agile roadmaps](https://www.atlassian.com/agile/product-management/roadmaps). Tra cứu cách rà soát lộ trình theo năng lực nhóm, phụ thuộc nội bộ/liên nhóm và điều chỉnh kế hoạch; đây là hướng dẫn thực hành của nhà cung cấp, không phải chuẩn bắt buộc.
2. [Ken Schwaber và Jeff Sutherland: The Scrum Guide, 2020](https://scrumguides.org/scrum-guide.html?lang=en). Xem mục Sprint Planning về dự báo dựa trên kết quả trước đây, năng lực sắp tới và Definition of Done; chỉ áp dụng các trách nhiệm Scrum khi nhóm thực sự dùng Scrum.
3. [Google: The Site Reliability Workbook, Example Error Budget Policy](https://sre.google/workbook/error-budget-policy/). Tra cứu ví dụ chính sách cân đối độ tin cậy với phát triển sản phẩm. Error budget đo mức lỗi được chấp nhận theo mục tiêu dịch vụ, không phải dự phòng ngày-người; không đồng nhất hai khái niệm hay sao chép tỷ lệ của ví dụ thành định mức cho mọi nhóm.
