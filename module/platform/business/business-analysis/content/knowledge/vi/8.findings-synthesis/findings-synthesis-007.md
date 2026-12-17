# Mô hình hóa hành trình khách hàng và các điểm tiếp xúc

Một quy trình nội bộ có thể hoàn tất đúng nhưng khách hàng vẫn không biết kết quả, phải gửi lại yêu cầu hoặc liên hệ hỗ trợ. Bản đồ hành trình giúp BA nhìn công việc từ mục tiêu và trải nghiệm của khách hàng qua nhiều thời điểm, kênh và điểm tiếp xúc. Nó làm rõ nơi thông tin đứt đoạn, kỳ vọng chưa được đáp ứng và công việc bị chuyển sang khách hàng.

Trong module BUSINESS_ANALYSIS, bản đồ hành trình kết nối phát hiện khảo sát với nhu cầu, phạm vi và yêu cầu. Khi cần mô tả cách tổ chức xử lý, BA phân tích tiếp bằng BPMN, quy tắc, dữ liệu, giao tiếp hoặc tiêu chí nghiệm thu. Bài này dùng tình huống giả lập hoàn tiền để phân biệt kết quả giao dịch với kết quả khách hàng nhận biết.

Sau bài học, bạn có thể:

- Chọn nhóm khách hàng, mục tiêu và kịch bản cho một hành trình có ranh giới rõ.
- Mô tả giai đoạn, hành động, điểm tiếp xúc, thông tin và điểm khó dựa trên bằng chứng.
- Tách trải nghiệm quan sát được, cảm nhận do khách hàng cung cấp và giả thuyết của BA.
- Tìm cơ hội cải thiện mà không coi mỗi điểm khó đều cần một tính năng mới.
- Liên kết hành trình với quy trình nội bộ, đo lường và nghiệm thu.

## 1. Hành trình trả lời câu hỏi nào?

Bản đồ hành trình mô tả một người hoặc nhóm đang cố đạt mục tiêu qua các giai đoạn. Nó có thể bắt đầu trước khi họ mở một hệ thống và kết thúc sau khi hệ thống đã ghi nhận xử lý xong.

Ví dụ, mục tiêu khách hàng là “biết khoản hoàn của mình đã được xử lý đúng và hiểu số tiền còn lại”, rộng hơn thao tác “bấm gửi yêu cầu hoàn”. Nếu bản đồ dừng ở nút gửi, BA có thể bỏ sót việc chờ thông báo, xem số sai hoặc phải liên hệ hỗ trợ.

### Phân biệt với các mô hình khác

| Mô hình | Trọng tâm | Câu hỏi điển hình |
|---|---|---|
| Hành trình khách hàng | Mục tiêu, hành động, thông tin và trải nghiệm qua thời gian | Khách hàng cố làm gì, nhận biết kết quả ra sao và vướng ở đâu? |
| Quy trình/BPMN | Hoạt động, vai trò, sự kiện, điều kiện và bàn giao | Tổ chức và các bên thực hiện bước nào, khi nào? |
| Mô hình điểm chạm và vận hành phía sau | Quan hệ giữa tương tác khách hàng, phục vụ trực tiếp và hỗ trợ nội bộ | Điều gì phía sau tạo ra trải nghiệm ở điểm này? |
| Dòng thời gian giao dịch | Các sự kiện và trạng thái của một trường hợp | Yêu cầu được nhận, xử lý và xác nhận vào lúc nào? |
| Luồng giao diện | Các màn hình và thao tác trên một kênh | Người dùng đi từ màn hình này sang đâu? |

Các mô hình bổ sung cho nhau. Bản đồ hành trình không thay quy tắc giao dịch, còn một sơ đồ màn hình chưa bao phủ mọi kênh hỗ trợ hoặc kỳ vọng trước và sau thao tác.

## 2. Chọn nhóm, mục tiêu và kịch bản

### 2.1. Xác định nhóm có liên quan

Không nên gộp mọi khách hàng vào một bản đồ nếu mục tiêu, điều kiện sử dụng hoặc quyền lợi khác nhau đáng kể. Có thể cần phân biệt người mới/quen thao tác, kênh sử dụng, tình huống thông thường/ngoại lệ hoặc cách tiếp cận.

Nhóm được chọn phải dựa trên câu hỏi và dữ liệu phù hợp. Không tự gán tính cách, năng lực hoặc cảm xúc theo tuổi, nghề hay nhãn nhóm. Khi cần cách tham gia hoặc hỗ trợ khác, hãy tìm hiểu điều kiện thực tế.

### 2.2. Viết kịch bản có ranh giới

Một mô tả nên có:

- Khách hàng hoặc nhóm nào đang được xem xét.
- Mục tiêu và sự kiện khởi đầu.
- Bối cảnh có ảnh hưởng: kênh, thời gian, thông tin đã có.
- Điểm kết thúc đủ để biết mục tiêu có đạt không.
- Loại bản đồ: hành trình hiện tại có bằng chứng hay hành trình dự kiến cần kiểm chứng.

Ví dụ:

> Khách hàng theo dõi hai khoản hoàn một phần cho đơn O900; sau lần yêu cầu thứ hai chưa thấy xác nhận rõ, họ gửi lại và cần biết tiền đã hoàn chính xác. Bản đồ từ yêu cầu đầu đến khi kết quả được đối soát và truyền đạt rõ.

Đây là một kịch bản ngoại lệ cụ thể, chưa đại diện mọi khách hàng hoặc mọi lần hoàn.

## 3. Thu thập bằng chứng cho từng lớp trải nghiệm

| Lớp thông tin | Nguồn có thể dùng | Giới hạn |
|---|---|---|
| Khách hàng làm gì | Quan sát, phỏng vấn theo trường hợp, dấu vết thao tác | Lời nhớ lại và log có thể cần đối chiếu |
| Khách hàng thấy/nghe gì | Giao diện, thông báo, trao đổi hỗ trợ, hồ sơ liên quan | Cần đúng phiên bản và thời điểm của trường hợp |
| Khách hàng muốn biết gì | Phỏng vấn và nhiệm vụ cụ thể | Không tự suy ra chỉ từ số lần bấm |
| Cảm nhận | Lời khách hàng cung cấp hoặc nghiên cứu phù hợp | Không gán cảm xúc dựa trên hành động hoặc ý kiến của BA |
| Kết quả nghiệp vụ | Giao dịch, trạng thái và đối soát | Hệ thống thành công chưa chứng minh khách hàng đã biết |
| Mức phổ biến | Dữ liệu và thiết kế khảo sát phù hợp | Một hành trình đơn lẻ chưa cho tỷ lệ toàn tập |

Có thể lập bản đồ nháp từ giả thuyết để chuẩn bị khảo sát. Phải đánh dấu rõ từng phần chưa được kiểm chứng, nhất là cảm nhận và nguyên nhân.

### Ghi nguồn theo từng điểm

Không chỉ ghi “nguồn: phỏng vấn” ở cuối bản đồ. Những điểm quan trọng nên liên kết được tới trường hợp, đoạn lời kể, màn hình hoặc mã sự kiện. Nếu một suy luận được dùng để nối các nguồn, nêu điều kiện của suy luận đó.

## 4. Cấu trúc bản đồ hành trình

Một bản đồ có thể gồm:

| Thành phần | Nội dung |
|---|---|
| Giai đoạn | Các chặng theo mục tiêu của khách hàng, chưa cần trùng tên phòng ban |
| Mục tiêu nhỏ/câu hỏi | Khách hàng muốn làm hoặc biết gì ở chặng đó? |
| Hành động | Việc họ thực hiện, gồm cả chờ, tìm thông tin và liên hệ hỗ trợ |
| Điểm tiếp xúc | Nơi tương tác với tổ chức, đối tác hoặc kết quả dịch vụ |
| Thông tin/kết quả nhìn thấy | Điều được truyền đạt tại điểm đó |
| Điểm khó và tác động | Khoảng cách với nhu cầu, công việc phát sinh hoặc chưa rõ kết quả |
| Cảm nhận nếu có bằng chứng | Lời cung cấp hoặc kết quả nghiên cứu, không suy đoán |
| Bằng chứng và trạng thái | Nguồn, phạm vi và phần còn là giả thuyết |
| Cơ hội/câu hỏi | Điều cần làm rõ hoặc hướng đáp ứng để kiểm chứng |

Không bắt buộc dùng mọi hàng cho mọi nhiệm vụ. Chọn lớp giúp trả lời quyết định. Một bản đồ quá rộng có thể che điểm quan trọng; có thể tách phần tổng quan và một hành trình chi tiết cho ngoại lệ.

### Điểm tiếp xúc khác kênh

Kênh là phương tiện hoặc môi trường, như cổng khách hàng, thư điện tử hoặc hỗ trợ trực tiếp. Điểm tiếp xúc là một lần hoặc loại tương tác có ý nghĩa trong hành trình, như xem kết quả hoàn, nhận yêu cầu bổ sung hoặc hỏi trạng thái.

Một kênh có nhiều điểm tiếp xúc; một mục tiêu có thể đi qua nhiều kênh. Cần xem thông tin có nhất quán khi khách hàng chuyển kênh không.

## 5. Tình huống hoàn tiền giả lập

### 5.1. Dữ kiện nghiệp vụ bắt buộc

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Có hai yêu cầu hoàn độc lập: `R01` với **300.000 đồng**, `R02` với **200.000 đồng**.
- **Yêu cầu thứ hai R02 được gửi trùng** một lần, cùng định danh và nội dung.
- Trong bài, cặp `(order_id, request_id)` nhận diện một yêu cầu nghiệp vụ.

Một lần gửi lại không tự tạo một ý định hoàn thứ ba. Nhật ký nhận chưa tự chứng minh tiền đã chuyển. Để xác định kết quả, phần tiếp theo cung cấp sổ giao dịch đã đối soát cùng dữ kiện bổ sung cho hành trình.

### 5.2. Dữ kiện bổ sung cho bài thực hành

Tất cả các mốc thuộc cùng một ngày, cùng múi giờ. Đến T0 = **09:25**, sổ đã đối soát xác nhận chỉ có:

| Giao dịch | Yêu cầu | Số tiền, đồng | Trạng thái | Thời điểm thành công |
|---|---|---:|---|---|
| F01 | R01 | 300.000 | SUCCEEDED | 09:02:00 |
| F02 | R02 | 200.000 | SUCCEEDED | 09:05:02 |

Mỗi mã giao dịch có một dòng; trạng thái xác nhận thành công. Không có giao dịch hoàn, khoản đang chờ hoặc điều chỉnh nào khác tại T0. Phần giá trị đơn chưa hoàn được tính bằng giá trị đơn trừ tổng hoàn thành công; đại lượng đó chưa xác định quyền hoàn thêm theo chính sách thực tế.

Dòng thời gian khách hàng và thông tin họ nhận:

| Thời điểm | Dữ kiện của kịch bản |
|---|---|
| 09:00 | Khách hàng gửi R01; nhật ký nhận một lần, số tiền 300.000 đồng |
| 09:03 | Cổng khách hàng hiển thị xác nhận khoản R01 đã thành công |
| 09:05:00 | Khách hàng gửi R02; nhật ký nhận, số tiền 200.000 đồng |
| 09:05:03 | Khách hàng gửi lại R02 vì chưa thấy xác nhận trên cổng; nhật ký nhận cùng mã/nội dung lần thứ hai |
| 09:06 | Cổng hiển thị “đã hoàn 700.000 đồng”, lấy từ báo cáo cộng từng lần nhận yêu cầu |
| 09:10 | Khách hàng liên hệ hỗ trợ để hỏi tổng tiền hoàn |
| 09:12 | Hỗ trợ phản hồi đầu tiên, nhắc lại con số 700.000 đồng từ cùng báo cáo, chưa đối soát giao dịch |
| 09:25 | Sau đối soát F01/F02, hỗ trợ xác nhận tổng 500.000 đồng; cổng hiển thị kết quả đúng trong kịch bản này |

Lời khách hàng được cung cấp để dùng làm bằng chứng cảm nhận: “Khi màn hình hiện 700.000 đồng, tôi lo không biết yêu cầu thứ hai có bị xử lý thêm lần nữa không.” Không có dữ liệu cảm nhận ở các mốc khác.

Các chi tiết về kênh, lý do gửi lại và mốc thông báo là dữ liệu bổ sung giả lập của bài, không mô tả hành vi mọi hệ thống hoàn tiền.

## 6. Thực hành: xây bản đồ hành trình và cơ hội cải thiện

### Đề bài

Dùng toàn bộ dữ kiện ở phần 5. Hãy thực hiện:

1. Viết nhóm khách hàng, mục tiêu, ranh giới và loại hành trình.
2. Chia giai đoạn theo mục tiêu, không chỉ theo tên hệ thống.
3. Với từng giai đoạn, ghi hành động, điểm tiếp xúc, thông tin nhìn thấy và điểm khó có căn cứ.
4. Đặt lời cảm nhận vào đúng điểm; đánh dấu các cảm nhận chưa có dữ liệu thay vì tự điền.
5. Tính tổng hoàn, phần giá trị đơn chưa hoàn, thời gian từ gửi R02 đến xác nhận đúng, thời gian hỗ trợ phản hồi đầu và thời gian từ liên hệ đến xác nhận đúng.
6. Nêu ba cơ hội cải thiện, giả định cần kiểm tra và đầu ra BA tiếp theo.
7. Viết các kết luận chưa được phép suy rộng từ một kịch bản.

### Tự đối chiếu: nhóm, mục tiêu và bản đồ

Bản đồ là hành trình hiện trạng của **kịch bản giả lập**: một khách hàng theo dõi hai khoản hoàn một phần, gặp thiếu xác nhận và số tổng sai, rồi liên hệ hỗ trợ. Mục tiêu là hiểu đúng khoản hoàn và biết kết quả. Ranh giới từ 09:00 đến xác nhận đúng lúc 09:25.

| Giai đoạn | Mục tiêu/câu hỏi của khách hàng | Hành động và điểm tiếp xúc | Thông tin nhận được | Điểm khó hoặc phát hiện |
|---|---|---|---|---|
| Thực hiện khoản hoàn đầu | R01 đã được xử lý chưa? | Gửi trên cổng, xem xác nhận | Xác nhận lúc 09:03 | Chưa có dữ kiện cho thấy khó ở chặng này |
| Thực hiện khoản hoàn tiếp | R02 đã được nhận và xử lý chưa? | Gửi, chưa thấy xác nhận, gửi lại cùng mã | Chưa thấy kết quả tại thời điểm gửi lại | Khoảng cách giữa xử lý thành công và khả năng nhận biết |
| Kiểm tra tổng tiền | Tổng đã hoàn là bao nhiêu? | Xem cổng lúc 09:06 | 700.000 đồng, số liệu sai nghĩa “đã hoàn” | Thông tin gây không chắc chắn; có lời lo lắng được cung cấp |
| Tìm sự trợ giúp | Yêu cầu có bị xử lý thêm không? | Liên hệ hỗ trợ lúc 09:10 | Phản hồi đầu nhắc lại 700.000 | Chuyển kênh chưa tạo thêm xác nhận đáng tin |
| Nhận kết quả đối soát | Kết quả cuối và số tổng đúng là gì? | Nhận hỗ trợ xác nhận, xem cổng | 500.000 đồng lúc 09:25 | Kết quả được làm rõ trong kịch bản; chưa có dữ liệu cảm nhận sau đó |

Không điền “vui” ở 09:25 chỉ vì số đã đúng. Có thể kỳ vọng điều đó nhưng phải đánh dấu giả thuyết hoặc hỏi thêm. Không điền “khó chịu” ở mọi chặng dựa trên một lời lo lắng tại 09:06.

### Tự đối chiếu: phân biệt hai dòng thời gian

F02 đã thành công lúc 09:05:02, trước lần gửi lại 09:05:03. Khách hàng chưa thấy xác nhận tại thời điểm đó. Đây là sự khác biệt giữa kết quả giao dịch và thông tin khách hàng tiếp cận, không phải bằng chứng hoàn thứ ba.

Nhật ký có ba lần nhận, nhưng chỉ hai yêu cầu nghiệp vụ và hai giao dịch thành công. Báo cáo cộng từng lần nhận nên ghi 700.000 đồng. Hỗ trợ nhắc lại cùng nguồn chưa tạo bằng chứng độc lập về tiền chuyển.

Bản đồ giúp nhìn hậu quả trải nghiệm của số sai: khách hàng phải kiểm tra, chuyển sang hỗ trợ và chờ làm rõ. Muốn xác định nguyên nhân nền tảng của việc chọn công thức hoặc thông báo chậm, cần khảo sát tiếp, không suy ra từ bản đồ.

### Tự đối chiếu: phép tính

```text
Tiền hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng

Từ gửi R02 đến xác nhận đúng = 09:25 − 09:05 = 20 phút
Từ liên hệ đến phản hồi đầu = 09:12 − 09:10 = 2 phút
Từ liên hệ đến xác nhận đúng = 09:25 − 09:10 = 15 phút
```

Ba khoảng thời gian có ý nghĩa khác nhau. Phản hồi đầu trong hai phút không tự chứng minh giải quyết nhanh hoặc đúng vì phản hồi đó lặp lại số sai. Khoản hoàn đã thành công sớm hơn xác nhận đúng; không gọi 20 phút là thời gian thực hiện giao dịch F02.

Các số mô tả một trường hợp giả lập. Chưa đủ dữ liệu tính trung bình, tỷ lệ gặp vấn đề hoặc mục tiêu dịch vụ toàn tổ chức.

### Tự đối chiếu: cơ hội và đầu ra BA

| Cơ hội | Giả định/câu hỏi cần kiểm chứng | Đầu ra BA phù hợp |
|---|---|---|
| Làm rõ việc nhận và trạng thái R02 | Thông tin nào giúp khách hàng biết đã nhận/đang xử lý mà không hiểu sai? | Nhu cầu trạng thái, bản mẫu nhỏ và thử theo nhiệm vụ |
| Báo tổng tiền từ kết quả phù hợp | Nguồn, trạng thái và định danh nào xác nhận tiền hoàn, có lịch sử hoặc dữ liệu trễ không? | Định nghĩa chỉ số, yêu cầu dữ liệu, đối soát SQL và ca nghiệm thu |
| Hỗ trợ tra cứu đúng kết quả | Người hỗ trợ cần mã, trạng thái và nguồn nào để không chỉ lặp báo cáo sai? | Quy trình hỗ trợ, trách nhiệm, thông tin và kịch bản ngoại lệ |
| Xử lý yêu cầu gửi lại nhất quán | Cách nhận diện cùng yêu cầu và phản hồi ở trạng thái chờ/thành công là gì? | Quy tắc, mô hình luồng và tiêu chí không phát sinh khoản mới chỉ vì gửi lại |

Có thể chọn ba trong bốn hướng với lý do. Không mặc định phải cấm gửi lại: khi chưa nhận phản hồi, khả năng tìm lại kết quả hoặc gửi lại an toàn có thể cần thiết. Cách giải quyết phải được đặc tả và kiểm chứng theo bối cảnh.

### Tự đối chiếu: giới hạn

Chưa được kết luận mọi khách hàng đều gửi lại, mọi yêu cầu gửi lại đều gây hoàn thừa, hỗ trợ luôn dùng số sai hoặc giải pháp dự kiến chắc chắn giảm 20 phút. Cũng chưa biết cảm nhận của khách hàng sau xác nhận cuối.

Hành trình này xác nhận một cơ chế và trải nghiệm trong dữ kiện giả lập. Muốn biết mức phổ biến, cần dữ liệu hoặc khảo sát được thiết kế cho phạm vi rộng hơn.

## 7. Chuyển từ hành trình hiện tại sang hành trình dự kiến

Hành trình dự kiến mô tả cách tổ chức mong khách hàng đạt mục tiêu. Phải đánh dấu là đề xuất, tách khỏi bản đã có bằng chứng.

Có thể làm theo trình tự:

1. Chọn điểm khó có tác động và căn cứ rõ.
2. Nêu kết quả trải nghiệm mong muốn, chưa khóa một tính năng.
3. Đề xuất cách tổ chức hoặc kênh đáp ứng.
4. Xác định dữ liệu, quy tắc và trách nhiệm phía sau.
5. Thử tình huống hoặc bản mẫu phù hợp.
6. Đưa phần được xác nhận vào yêu cầu và tiêu chí nghiệm thu.
7. Lập cách theo dõi kết quả sau thay đổi.

Ví dụ kết quả mong muốn là “khách hàng hiểu yêu cầu R02 đã được nhận và có cách lấy lại trạng thái của cùng yêu cầu”. Một thông báo, một trang tra cứu hoặc cách hỗ trợ khác là các hướng có thể kiểm chứng; bản đồ không tự chọn tối ưu.

### Tiêu chí nghiệm thu cần kiểm tra cả trải nghiệm và kết quả

Với gửi lại R02, có thể cần hai nhóm kiểm tra:

- Khách hàng nhận thông tin nhất quán, biết trạng thái và bước tiếp theo.
- Cùng yêu cầu/nội dung không tự tạo thêm giao dịch; tổng hoàn theo sổ thành công vẫn là 500.000 đồng trong ca mẫu.

Một màn hình dễ hiểu chưa chứng minh tiền không bị xử lý thêm. Ngược lại, giao dịch đúng nhưng thông báo sai vẫn không đáp ứng đầy đủ nhu cầu của hành trình.

## 8. Liên kết điểm tiếp xúc với vận hành phía sau

Với mỗi điểm khó, có thể bổ sung:

| Điểm tiếp xúc | Khả năng nội bộ cần làm rõ | Bên cần tham gia |
|---|---|---|
| Gửi và nhận trạng thái hoàn | Nhận diện yêu cầu, trạng thái và phản hồi | Nghiệp vụ, phát triển/tích hợp, vận hành |
| Xem tổng tiền | Định nghĩa giao dịch thành công, tổng hợp, thời điểm chốt | Chủ chỉ số, dữ liệu và bên quản lý giao dịch |
| Hỏi hỗ trợ | Tra cứu, đối soát, trách nhiệm và cách giải thích | Hỗ trợ, chủ quy trình, dữ liệu/đối tác nếu có |
| Nhận xác nhận cuối | Nguồn kết quả, cập nhật các kênh và dấu vết | Các bên sở hữu nguồn và kênh liên quan |

Trách nhiệm phải được xác nhận thực tế, không tự giao cho một nhóm chỉ vì họ có tên trong sơ đồ. Khi xử lý đi qua nhiều hệ thống, cần làm rõ bên nào cung cấp bằng chứng và ai quyết định khi dữ liệu chưa khớp.

BPMN có thể giúp mô tả luồng xử lý, còn quy tắc hoặc DMN giúp diễn đạt điều kiện khi phù hợp. Tài liệu dữ liệu và SQL hỗ trợ đối soát theo định danh. Hành trình giữ câu hỏi về giá trị và trải nghiệm mà các sản phẩm chi tiết phải đáp ứng.

## 9. Kiểm tra chất lượng bản đồ

Trước khi dùng để quyết định, hỏi:

- Nhóm, mục tiêu, kịch bản và ranh giới có rõ không?
- Bản đồ hiện tại và dự kiến có được phân biệt không?
- Giai đoạn được đặt theo mục tiêu khách hàng hay chỉ tên phòng ban?
- Điểm tiếp xúc ngoài hệ thống chính, gồm hỗ trợ hoặc đối tác, có bị thiếu không?
- Hành động, thông tin, cảm nhận và suy luận có trạng thái cùng nguồn không?
- Có nhầm hoàn tất kỹ thuật với khách hàng nhận biết kết quả không?
- Chỉ số có đúng đơn vị và khoảng thời gian cần đo không?
- Cơ hội cải thiện có giả định, phụ thuộc và cách kiểm chứng không?
- Kết luận có vượt một kịch bản hoặc mẫu đã thu thập không?

Một bản đồ hành trình dùng được giúp nhóm nhìn rõ khách hàng đang cố đạt điều gì, họ gặp khoảng thiếu ở đâu và tổ chức cần làm rõ khả năng nào phía sau. Nó trở thành cầu nối từ phát hiện khảo sát đến yêu cầu và cách đánh giá có ý nghĩa với bên nhận giá trị.