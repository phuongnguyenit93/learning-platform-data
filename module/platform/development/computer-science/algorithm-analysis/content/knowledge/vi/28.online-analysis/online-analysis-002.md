# Quyết định trực tuyến và khả năng lưu dữ liệu là hai đặc điểm độc lập

Một thuật toán trực tuyến (online algorithm) nhận dữ liệu theo thời gian và phải đưa ra quyết định khi chỉ biết phần đầu vào đã xuất hiện. Một thuật toán ngoại tuyến (offline algorithm) được phép biết toàn bộ đầu vào trước khi quyết định. Đây là khác biệt về **thông tin sẵn có và thời điểm cam kết quyết định**.

Khả năng lưu dữ liệu lại là một vấn đề khác. Chương trình có thể lưu toàn bộ lịch sử, chỉ giữ một trạng thái nhỏ, hoặc ghi dữ liệu ra bộ nhớ ngoài để đọc lại sau. Một thuật toán trực tuyến vẫn có thể lưu mọi dữ liệu đã nhận; một thuật toán ngoại tuyến vẫn có thể bị giới hạn RAM và phải xử lý dữ liệu theo nhiều lượt trên đĩa.

Vì vậy, không thể suy ra “online thì ít bộ nhớ” hay “offline thì phải giữ toàn bộ dữ liệu trong RAM”. Muốn phân tích đúng, cần mô tả hai trục riêng: thuật toán biết trước tương lai đến đâu và thuật toán được phép lưu/đọc lại dữ liệu như thế nào.

Bài học thuộc chương **Phân tích trực tuyến** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thuật toán online và offline theo thông tin đầu vào và thời điểm ra quyết định.
- Phân biệt khả năng lưu trữ, dung lượng bộ nhớ và quyền đọc lại dữ liệu.
- Mô tả bốn tổ hợp giữa quyết định online/offline và lưu trữ đầy đủ/bị giới hạn.
- Phân tích ví dụ thuê/mua, lập lịch, xử lý luồng và sắp xếp ngoài bộ nhớ.
- Xác định khi nào buffering làm thay đổi độ trễ và tính chất quyết định.
- So sánh thuật toán bằng thời gian, bộ nhớ, I/O và competitive ratio.

## 1. Hai câu hỏi khác nhau

Khi thiết kế thuật toán cho dữ liệu đến theo thời gian, cần trả lời hai câu hỏi độc lập.

**Câu hỏi về quyết định:** tại thời điểm phải hành động, thuật toán có biết phần dữ liệu tương lai hay không? Nếu phải cam kết trước khi thấy tương lai, bài toán có tính trực tuyến. Nếu toàn bộ đầu vào đã sẵn sàng để lập kế hoạch trước, ta có mô hình ngoại tuyến.

**Câu hỏi về lưu trữ:** thuật toán có thể giữ lại bao nhiêu dữ liệu, trong bao lâu và có thể đọc lại dữ liệu cũ hay không? Bộ nhớ có thể không giới hạn trong mô hình lý thuyết, bị giới hạn theo n, hoặc được mở rộng bằng tệp và bộ nhớ ngoài.

Hai câu hỏi không kéo theo nhau. Một bộ định tuyến có thể quyết định chuyển tiếp gói ngay khi gói đến nhưng đồng thời ghi mọi gói vào nhật ký. Một chương trình sắp xếp có thể biết toàn bộ tệp đầu vào nhưng chỉ có RAM nhỏ, nên phải tạo các run trên đĩa và trộn nhiều lượt.

### 1.1. Online là giới hạn về thông tin và cam kết

Giả sử đầu vào là một dãy:

~~~text
x_1, x_2, ..., x_n
~~~

Khi xử lý x_t, thuật toán online chỉ được dựa trên tiền tố đã nhận:

~~~text
x_1, x_2, ..., x_t
~~~

và trạng thái nội bộ mà nó đã duy trì. Nó không được dùng x_(t+1), ..., x_n nếu các phần tử đó chưa được tiết lộ.

Trong nhiều bài toán online, quyết định ở thời điểm t phải được thực hiện ngay hoặc trước một hạn chót. Ví dụ, khi một yêu cầu đến máy chủ, hệ thống phải chấp nhận, từ chối hoặc định tuyến yêu cầu trước khi biết toàn bộ tải trong tương lai. Quyết định đã cam kết có thể không được sửa sau khi thấy các yêu cầu tiếp theo.

Một thuật toán có thể biết toàn bộ tiền tố, lưu tiền tố đó và vẫn là online. Lưu lịch sử không cung cấp thông tin về tương lai.

### 1.2. Offline là quyền biết toàn bộ đầu vào

Thuật toán offline được cung cấp toàn bộ dãy hoặc có quyền truy cập vào bản mô tả đầy đủ của nó trước khi đưa ra kế hoạch. Nó có thể sắp xếp lại thứ tự xử lý, lập lịch toàn cục hoặc chọn quyết định hiện tại dựa trên các phần tử tương lai.

Offline không nhất thiết có nghĩa toàn bộ dữ liệu phải nằm trong RAM. Dữ liệu có thể nằm trên đĩa hoặc thiết bị lưu trữ và thuật toán đọc theo các lượt. Điều quan trọng là thông tin về toàn bộ đầu vào đã sẵn sàng cho quá trình lập kế hoạch.

### 1.3. Lưu trữ là giới hạn về tài nguyên

Khả năng lưu dữ liệu gồm nhiều khía cạnh:

- **Dung lượng:** có thể giữ O(1), O(log n), O(n) hoặc một lượng byte giới hạn.
- **Thời gian lưu:** giữ dữ liệu trong suốt phiên chạy hay chỉ trong một cửa sổ gần nhất.
- **Khả năng đọc lại:** dữ liệu cũ có thể được truy cập ngẫu nhiên, đọc tuần tự nhiều lượt, hay chỉ được xem một lần.
- **Vị trí lưu:** thanh ghi, RAM, cache, SSD, đĩa hoặc dịch vụ lưu trữ từ xa.
- **Chi phí truy cập:** lưu trên đĩa tăng dung lượng nhưng có thể làm I/O trở thành nút thắt.

Vì vậy, phát biểu “bộ nhớ O(n)” cần chỉ rõ đang tính RAM, bộ nhớ phụ, bộ nhớ ngoài hay tổng dung lượng lưu trữ.

## 2. Bốn tổ hợp có thể xảy ra

Hai trục tạo thành bốn tổ hợp. Cả bốn đều xuất hiện trong hệ thống thực tế.

| Quyền biết trước đầu vào | Khả năng lưu dữ liệu | Ví dụ |
| --- | --- | --- |
| Online | Lưu được nhiều hoặc toàn bộ lịch sử | Dịch vụ nhận yêu cầu, quyết định ngay và ghi nhật ký đầy đủ |
| Online | Bộ nhớ bị giới hạn | Bộ định tuyến hoặc thuật toán streaming chỉ giữ bộ đếm/tóm tắt |
| Offline | Lưu được nhiều dữ liệu trong RAM | Sắp xếp mảng đã có sẵn, quy hoạch động trên bảng vừa bộ nhớ |
| Offline | RAM hạn chế, dùng lưu trữ ngoài hoặc nhiều lượt | External-memory sorting trên tệp lớn |

### 2.1. Online và lưu được toàn bộ lịch sử

Một hệ thống xử lý giao dịch có thể nhận từng giao dịch, quyết định chấp nhận hoặc từ chối ngay, rồi ghi giao dịch vào log bền vững. Khi giao dịch thứ t xuất hiện, hệ thống không biết các giao dịch tương lai; quyết định vẫn là online. Log giúp kiểm toán, khôi phục và phân tích sau này nhưng không biến quyết định trước đó thành offline.

Nếu hệ thống được phép xem lại lịch sử đã ghi để tính trạng thái mới, nó có thể tận dụng nhiều dữ liệu quá khứ. Điều đó vẫn không cho phép dự đoán các yêu cầu chưa đến.

### 2.2. Online và bộ nhớ giới hạn

Bộ định tuyến mạng có thể cập nhật bộ đếm theo luồng, quyết định chuyển tiếp từng gói và chỉ giữ bảng trạng thái có kích thước giới hạn. Thuật toán streaming cũng có thể đọc dữ liệu một lượt và giữ một bản tóm tắt nhỏ thay vì lưu mọi phần tử.

Ở đây có đồng thời hai ràng buộc: quyết định hoặc cập nhật phải theo thứ tự đến, và trạng thái lưu trữ bị giới hạn. Nhưng đây là hai giả định riêng; thay đổi một giả định không tự động thay đổi giả định kia.

### 2.3. Offline và lưu được toàn bộ dữ liệu

Nếu một mảng đã nằm trong RAM trước khi thuật toán bắt đầu, thuật toán có thể xem toàn bộ phần tử, chọn pivot, sắp xếp hoặc lập kế hoạch toàn cục. Đây là tình huống offline với khả năng lưu trữ đủ lớn cho dữ liệu.

Việc có thể đọc trước toàn bộ dữ liệu không đảm bảo thuật toán nhanh. Độ phức tạp thời gian, bộ nhớ phụ và cấu trúc dữ liệu vẫn cần được phân tích.

### 2.4. Offline nhưng RAM hạn chế

Một tệp nhiều terabyte có thể đã tồn tại trên SSD trước khi sắp xếp. Thuật toán biết toàn bộ tập dữ liệu và có thể lập kế hoạch xử lý, nhưng RAM chỉ đủ giữ một phần nhỏ. External-memory sorting chia dữ liệu thành các run vừa RAM, ghi ra đĩa rồi trộn các run theo khối.

Đây là offline về thông tin đầu vào, nhưng bị giới hạn bộ nhớ trong. Thuật toán tối ưu số phép so sánh chưa chắc tối ưu số lần đọc/ghi khối; mô hình I/O cần được xét riêng.

## 3. Mô hình hóa hai trục một cách chính xác

Để tránh nhập nhằng, hãy mô tả thuật toán bằng hai nhóm giả định.

### 3.1. Mô hình thông tin và thời điểm quyết định

Một bài toán online thường có:

- Dãy yêu cầu hoặc sự kiện đến theo thứ tự x_1, x_2, ... .
- Thời điểm tiết lộ từng x_t.
- Tập quyết định được phép tại thời điểm t.
- Hạn chót phải trả lời hoặc cam kết quyết định.
- Quy tắc có cho phép sửa quyết định cũ hay không.

Một thuật toán A online tạo quyết định a_t dựa trên tiền tố x_1,...,x_t và trạng thái S_t. Nó không được dùng các yêu cầu chưa đến. Nếu quyết định có thể trì hoãn đến khi nhận thêm một cửa sổ dữ liệu, cửa sổ đó phải được tính vào độ trễ và mô hình thông tin.

Thuật toán offline có thể tối ưu toàn bộ dãy x_1,...,x_n cùng lúc. Kết quả tối ưu offline thường dùng làm chuẩn để đánh giá thuật toán online, vì nó có lợi thế biết trước tương lai.

### 3.2. Mô hình lưu trữ và truy cập

Cần ghi rõ thuật toán được phép:

- Giữ mọi phần tử đã nhận hay chỉ giữ một trạng thái nén.
- Đọc lại dữ liệu cũ từ RAM hay từ tệp.
- Thực hiện một lượt hay nhiều lượt qua dữ liệu.
- Truy cập ngẫu nhiên hay chỉ đọc tuần tự.
- Dùng bộ nhớ phụ có giới hạn hay dung lượng lưu trữ lớn.

Một mô hình có thể giới hạn bộ nhớ làm việc S(n) bit nhưng vẫn cho phép ghi toàn bộ dữ liệu ra đĩa. Khi đó RAM có thể là O(S(n)), còn dung lượng lưu trữ phụ là O(n) hoặc lớn hơn. Hai con số mô tả hai tài nguyên khác nhau.

### 3.3. Bảng giả định nên ghi trong báo cáo

| Thành phần | Câu hỏi cần trả lời | Ví dụ mô tả |
| --- | --- | --- |
| Tiết lộ đầu vào | Biết phần tử tương lai không? | Chỉ biết tiền tố đã đến |
| Thời điểm quyết định | Có phải cam kết ngay không? | Chấp nhận/từ chối tại lúc nhận yêu cầu |
| Sửa quyết định | Có được đổi quyết định cũ không? | Không thể thu hồi gói đã chuyển tiếp |
| RAM | Trạng thái tối đa là bao nhiêu? | O(log n) bit hoặc O(k) từ |
| Lưu trữ ngoài | Có được ghi và đọc lại không? | Log trên SSD, nhiều lượt tuần tự |
| Số lượt | Dữ liệu được đọc mấy lần? | Một lượt hoặc nhiều lượt |
| Chi phí I/O | Đơn vị truyền là gì? | Block B byte |

Nếu không nêu các giả định này, hai thuật toán được gọi là “online” có thể đang được so sánh dưới những giới hạn bộ nhớ hoàn toàn khác nhau.

## 4. Online không đồng nghĩa với streaming

Hai khái niệm thường xuất hiện cùng nhau nhưng không đồng nghĩa.

**Online algorithm** nhấn mạnh quyết định phải được đưa ra khi chưa biết tương lai, thường có tính không thể đảo ngược. **Streaming algorithm** nhấn mạnh dữ liệu được xử lý theo luồng với bộ nhớ nhỏ và số lượt quét hạn chế. Một thuật toán streaming có thể chỉ cập nhật bản tóm tắt rồi đưa ra kết quả cuối khi luồng kết thúc; nó không nhất thiết phải đưa ra quyết định tối ưu hóa không thể đảo ngược sau mỗi phần tử.

Ví dụ tính tổng:

~~~text
sum = 0
for each x in stream:
    sum = sum + x
return sum
~~~

Thuật toán chỉ giữ biến tổng, nên bộ nhớ trạng thái nhỏ và có thể xử lý một lượt. Nó cập nhật theo từng phần tử nhưng chưa phải ví dụ điển hình của bài toán online có quyết định cam kết như lập lịch hoặc thuê/mua. Kết quả cuối cùng chỉ được xuất sau khi luồng kết thúc.

Ngược lại, một bộ lập lịch online có thể phải gán một công việc vào máy ngay khi công việc đến. Dù hệ thống có lưu log đầy đủ trên đĩa, quyết định gán máy vẫn không thể dùng thông tin về các công việc tương lai.

### 4.1. Streaming với bộ nhớ giới hạn

Một thuật toán streaming thường được mô tả bởi:

- Kích thước luồng n.
- Kích thước miền giá trị hoặc số lượng khóa phân biệt.
- Số lượt đọc p.
- Bộ nhớ làm việc S(n) bit.
- Sai số cho phép nếu thuật toán xấp xỉ.

Ví dụ, tính tổng n số nguyên có giá trị tuyệt đối không quá U có thể duy trì tổng và bộ đếm. Bộ nhớ cần O(log(nU)) bit cho tổng và O(log n) bit cho số phần tử, thay vì lưu O(n) số. Nếu cần trả lời mọi truy vấn về phần tử thứ t hoặc khôi phục toàn bộ đầu vào, trạng thái tổng đơn giản không đủ.

### 4.2. Lưu log không biến streaming thành offline

Một bộ thu thập log có thể vừa cập nhật thống kê online vừa ghi mọi sự kiện ra kho lưu trữ. Phần cập nhật tức thời vẫn chỉ biết tiền tố. Nhưng một công việc phân tích chạy sau đó có thể đọc log hoàn chỉnh và thực hiện phân tích offline. Cùng một hệ thống có thể chứa cả hai giai đoạn với hai mô hình khác nhau.

Cần phân loại từng tác vụ, không gắn một nhãn online/offline duy nhất cho toàn bộ hệ thống nếu các giai đoạn có quyền thông tin và thời điểm quyết định khác nhau.

## 5. Ví dụ online: bài toán thuê hay mua

Một người cần dùng thiết bị trong một số ngày T chưa biết trước. Mỗi ngày thuê tốn 1 đơn vị; mua thiết bị tốn B đơn vị và sau khi mua thì không cần thuê nữa. Thuật toán phải quyết định từng ngày có tiếp tục thuê hay mua. Nó không biết T, tức tổng số ngày sử dụng trong tương lai.

Nếu biết trước T, thuật toán offline chọn phương án rẻ hơn:

~~~text
OPT(T) = min(T, B)
~~~

Nếu T nhỏ hơn B, thuê toàn bộ T ngày rẻ hơn. Nếu T ít nhất B, mua ngay từ đầu có chi phí B.

### 5.1. Một chiến lược online

Chiến lược đơn giản là thuê đến gần ngưỡng B rồi mua:

~~~text
rent_cost = 0
each day:
    if rent_cost < B - 1:
        rent for one day
        rent_cost += 1
    else:
        buy the device
        stop paying rent
~~~

Nếu mùa sử dụng kết thúc trước ngày mua, thuật toán chỉ trả tiền thuê và tổng chi phí không vượt OPT. Nếu mùa kéo dài đến ngày mua, thuật toán đã trả tối đa B-1 tiền thuê rồi trả B để mua, tổng chi phí không quá 2B-1. Vì OPT trong trường hợp này bằng B, chi phí thuật toán nhỏ hơn 2B.

Do đó chiến lược có competitive ratio không quá 2:

~~~text
ALG(T) <= 2 * OPT(T)
~~~

Đây là bảo đảm cho mọi T trong mô hình chi phí đã nêu. Thuật toán chỉ cần giữ số ngày đã thuê hoặc tổng chi phí thuê, tức O(log B) bit để lưu bộ đếm nếu B được biểu diễn nhị phân. Nó không cần lưu toàn bộ lịch sử từng ngày.

### 5.2. Vì sao lưu toàn bộ lịch sử không giúp biết T?

Thuật toán có thể ghi lại mọi ngày thuê vào log. Log cho biết đã sử dụng bao nhiêu ngày trong quá khứ, nhưng không tiết lộ mùa sẽ kết thúc vào ngày mai hay kéo dài thêm nhiều tháng. Giới hạn chính là thiếu thông tin tương lai, không phải thiếu chỗ lưu quá khứ.

Nếu bài toán cho phép biết trước dự báo T hoặc có tín hiệu đáng tin cậy về thời điểm kết thúc, mô hình thông tin thay đổi. Nếu chỉ tăng dung lượng bộ nhớ mà không thêm thông tin tương lai, lợi thế quyết định không thay đổi.

## 6. Ví dụ online: lập lịch và chấp nhận công việc

Giả sử các công việc đến lần lượt. Mỗi công việc j có thời gian xử lý p_j, thời hạn d_j và giá trị v_j. Hệ thống phải quyết định chấp nhận hoặc từ chối ngay khi công việc đến, vì khách hàng cần phản hồi tức thời.

Một thuật toán online chỉ biết các công việc đã đến. Nó có thể giữ lịch hiện tại, danh sách công việc đã chấp nhận và log đầy đủ trên đĩa. Tuy nhiên, khi chấp nhận công việc mới, nó không biết một công việc có giá trị cao hơn sẽ đến sau đó.

Một thuật toán offline biết toàn bộ tập công việc có thể chọn tập con và thứ tự thực hiện để tối đa hóa giá trị hoặc số công việc hoàn thành. Đây là chuẩn so sánh lý tưởng, nhưng có thể không triển khai được trong hệ thống cần phản hồi ngay.

### 6.1. Quyết định và lưu trạng thái

Trạng thái online có thể gồm:

- Các công việc đã được chấp nhận nhưng chưa hoàn thành.
- Tài nguyên còn trống theo từng khoảng thời gian.
- Tổng giá trị đã cam kết.
- Các hạn chót và bộ đếm đang hoạt động.

Nếu chỉ cần lịch hiện tại, có thể xóa thông tin công việc đã hoàn tất. Nếu cần kiểm toán, hệ thống ghi log đầy đủ. Cả hai cách đều có thể giữ cùng một chính sách chấp nhận online; chúng chỉ khác về khả năng lưu trữ và mục đích phục hồi.

### 6.2. Hậu quả của cam kết không thể đảo ngược

Nếu chấp nhận công việc chiếm tài nguyên trong một khoảng dài, thuật toán có thể mất khả năng nhận một công việc tốt hơn đến sau. Nếu được phép hủy hoặc di chuyển công việc cũ, bài toán trở thành một mô hình online có khả năng tái tối ưu (recourse); chi phí hủy và số lần sửa phải được đưa vào mô hình.

Không nên so sánh một thuật toán online không được phép hủy với một thuật toán online được phép sửa quyết định mà không nêu rõ quyền khác nhau.

## 7. Đánh giá thuật toán online bằng competitive analysis

Với bài toán tối ưu hóa online, thường không thể yêu cầu thuật toán luôn đạt nghiệm tối ưu cho từng tiền tố vì nó chưa biết tương lai. Thay vào đó, ta so sánh chi phí của thuật toán online với chi phí của nghiệm offline tối ưu trên cùng một dãy đầu vào.

Với bài toán tối thiểu hóa, gọi ALG(I) là chi phí thuật toán online trên dãy I và OPT(I) là chi phí tối ưu offline. Thuật toán là c-competitive nếu tồn tại hằng số β không âm sao cho:

~~~text
ALG(I) <= c * OPT(I) + beta
~~~

với mọi dãy đầu vào hợp lệ I. Nếu β = 0, bất đẳng thức không cần hằng số cộng. Với bài toán tối đa hóa, cách định nghĩa thường dùng đảo chiều tỷ số hoặc so sánh giá trị thu được; phải nêu quy ước trước khi tính.

Competitive ratio đo mức thiệt hại do không biết tương lai trong mô hình đã chọn. Nó không đo bộ nhớ. Một thuật toán có thể dùng O(n) bộ nhớ và vẫn có competitive ratio tốt; thuật toán khác dùng O(1) bộ nhớ nhưng có ratio kém. Cần báo cáo cả hai.

### 7.1. Đối thủ tạo đầu vào khó

Một cách chứng minh cận dưới competitive ratio là xây dựng dãy đầu vào khiến thuật toán online phải quyết định mà không biết phần tiếp theo. Đối thủ có thể chọn yêu cầu tiếp theo dựa trên hành vi trước đó của thuật toán (adaptive adversary), hoặc chọn trước một dãy cố định (oblivious adversary). Hai mô hình đối thủ có sức mạnh khác nhau và phải được ghi rõ.

Trong bài toán thuê/mua, nếu thuật toán mua quá sớm, đối thủ có thể kết thúc mùa ngay sau đó để khiến chi phí mua cao hơn thuê. Nếu thuật toán thuê quá lâu, đối thủ có thể kéo dài mùa để tiền thuê vượt giá mua. Chiến lược cân bằng ngưỡng thuê là cách kiểm soát hai loại rủi ro.

### 7.2. Thuật toán ngẫu nhiên

Thuật toán online có thể dùng ngẫu nhiên để chọn quyết định. Khi đó thường đánh giá chi phí kỳ vọng:

~~~text
E[ALG(I)] <= c * OPT(I) + beta
~~~

Cần nói rõ kỳ vọng lấy theo lựa chọn ngẫu nhiên của thuật toán, và đối thủ được phép biết gì về các lựa chọn đó. Ngẫu nhiên có thể cải thiện competitive ratio trong một số mô hình, nhưng không tự loại bỏ giới hạn thông tin tương lai.

### 7.3. Competitive ratio không thay thế phân tích tài nguyên

Một báo cáo đầy đủ có thể nêu đồng thời:

- Competitive ratio hoặc cận chi phí so với OPT.
- Thời gian xử lý mỗi yêu cầu và tổng thời gian.
- Bộ nhớ trạng thái trong RAM.
- Dung lượng log hoặc dữ liệu lưu ngoài.
- Số lượt đọc lại và tổng I/O.
- Độ trễ phản hồi, throughput và khả năng mở rộng.

Hai thuật toán có cùng competitive ratio có thể khác nhau lớn về bộ nhớ, I/O hoặc độ trễ.

## 8. Offline với bộ nhớ hạn chế: xử lý dữ liệu ngoài bộ nhớ

Một thuật toán offline có thể biết toàn bộ tệp đầu vào nhưng không đủ RAM để nạp tất cả dữ liệu. Đây là tình huống phổ biến khi xử lý log, giao dịch, dữ liệu khoa học hoặc tập bản ghi lớn.

### 8.1. External-memory sorting

Giả sử có N bản ghi, RAM chứa được M bản ghi và một lần I/O truyền B bản ghi. Một cách sắp xếp ngoài bộ nhớ gồm hai pha:

1. Đọc từng đoạn tối đa M bản ghi vào RAM, sắp xếp đoạn đó và ghi thành một run đã sắp xếp.
2. Trộn nhiều run theo khối, giữ một buffer cho mỗi run đang trộn và ghi kết quả ra tệp mới.

Thuật toán biết toàn bộ tệp đầu vào trước khi bắt đầu nên là offline. Nhưng RAM vẫn bị giới hạn M; dữ liệu được lưu trên đĩa và truy cập theo block. Chi phí quan trọng là số lần I/O, không chỉ số phép so sánh.

Trong mô hình external-memory comparison sorting chuẩn, dưới các điều kiện điển hình N >= M >= 2B, số I/O có bậc:

~~~text
Theta((N/B) * log_(M/B)(N/B))
~~~

Công thức thể hiện lợi ích của việc tận dụng RAM để xử lý theo block. Một thuật toán đọc từng bản ghi ngẫu nhiên có thể tốn nhiều I/O hơn dù số phép toán CPU thấp.

### 8.2. Vì sao offline không có nghĩa là giữ tất cả trong RAM?

Offline nói rằng thuật toán có quyền biết dữ liệu nào tồn tại và có thể lập kế hoạch dựa trên toàn bộ dữ liệu. Dữ liệu có thể vẫn nằm trên SSD, đĩa hoặc kho lưu trữ phân tán. Thuật toán có thể sắp xếp chỉ mục, lập lịch lượt đọc và xử lý từng phần để tôn trọng giới hạn RAM.

### 8.3. Khi cần đọc nhiều lượt

Một thuật toán ngoại tuyến có thể quét tệp nhiều lần. Mỗi lượt đọc có thể tính một thống kê, xây một chỉ mục hoặc lọc một phần dữ liệu. Số lượt và tổng số byte truyền phải được tính vào chi phí. Nếu tệp nằm trên lưu trữ chậm, một lượt quét thêm có thể đắt hơn nhiều phép toán trong RAM.

## 9. Online có lưu trữ ngoài và xử lý theo cửa sổ

Một hệ thống online không bị buộc phải quên dữ liệu. Nó có thể ghi sự kiện vào log, lưu snapshot định kỳ và truy vấn lịch sử sau đó. Tuy nhiên, quyết định tại thời điểm t vẫn chỉ dựa trên dữ liệu đã đến và các thông tin hợp lệ khác.

### 9.1. Log và trạng thái tóm tắt

Một kiến trúc thường gặp là tách hai thành phần:

- **Trạng thái nóng:** bộ đếm, chỉ mục nhỏ hoặc dữ liệu cần để trả lời yêu cầu ngay.
- **Lịch sử bền vững:** log đầy đủ để kiểm toán, khôi phục hoặc phân tích offline.

Trạng thái nóng có thể được tái tạo bằng cách đọc log, nhưng việc tái tạo tốn I/O và thời gian. Nếu quyết định online yêu cầu độ trễ thấp, hệ thống thường cập nhật trạng thái nóng đồng thời với việc ghi log.

### 9.2. Buffering và lookahead hữu hạn

Một thuật toán có thể giữ B yêu cầu trong buffer trước khi xử lý. Nó được phép quan sát một cửa sổ nhỏ thay vì chỉ một yêu cầu mới nhất. Điều này có thể giúp sắp xếp batch, gộp I/O hoặc chọn thứ tự xử lý tốt hơn.

Buffering tạo ra ba chi phí hoặc giới hạn:

1. Bộ nhớ buffer tăng theo B.
2. Độ trễ tăng vì yêu cầu có thể phải chờ batch đầy hoặc hết thời gian chờ.
3. Thuật toán chỉ biết B yêu cầu trong cửa sổ, không biết toàn bộ tương lai.

Mô hình này thường gọi là online với lookahead hoặc buffer giới hạn. Nếu thuật toán chờ đến khi toàn bộ đầu vào kết thúc rồi mới quyết định, nó đã chuyển phần quyết định đó sang mô hình offline.

### 9.3. Batching không tự tạo ra thông tin tương lai

Batching có thể cải thiện locality và giảm số lần I/O bằng cách gom các yêu cầu gần nhau. Nhưng nó chỉ tối ưu trong phạm vi batch đã quan sát. Các yêu cầu đến sau vẫn chưa biết, và hệ thống phải cân bằng hiệu quả batch với hạn chót phản hồi.

## 10. Bộ nhớ, thời gian và khả năng lưu lịch sử

Khi thuật toán lưu nhiều dữ liệu hơn, nó có thể trả lời thêm loại truy vấn hoặc tránh tính toán lại. Nhưng việc lưu trữ làm tăng chi phí bộ nhớ, I/O và đôi khi cả thời gian cập nhật.

### 10.1. Lưu toàn bộ lịch sử

Nếu có n sự kiện, mỗi sự kiện chiếm s byte, lưu toàn bộ lịch sử cần O(ns) byte, chưa tính chỉ mục và metadata. Lợi ích là có thể phát lại, kiểm toán, tái tính thống kê và trả lời truy vấn lịch sử.

### 10.2. Chỉ lưu trạng thái

Nếu bài toán chỉ cần tổng hoặc số lượng, có thể cập nhật một trạng thái nhỏ thay vì giữ từng sự kiện. Ví dụ, tổng n số nguyên có độ lớn không quá U cần khoảng O(log(nU)) bit để lưu tổng, cộng số bit cho bộ đếm. Nhưng trạng thái này không đủ để khôi phục thứ tự hoặc từng phần tử đã nhận.

### 10.3. Lưu tóm tắt có mất thông tin

Một số thuật toán streaming giữ sketch, histogram hoặc mẫu đại diện để trả lời gần đúng truy vấn. Chúng tiết kiệm bộ nhớ nhưng có thể tạo sai số. Khi phân tích phải nêu:

- Dung lượng tóm tắt theo n và tham số sai số ε.
- Xác suất bảo đảm nếu thuật toán ngẫu nhiên.
- Loại truy vấn mà tóm tắt hỗ trợ.
- Những thông tin không thể khôi phục từ tóm tắt.

Không thể kết luận thuật toán “lưu đủ dữ liệu” chỉ vì nó trả lời được một số truy vấn thống kê. Một bản tóm tắt có thể bảo toàn một đại lượng nhưng làm mất nhiều thông tin khác.

### 10.4. Lưu trữ bền vững và bộ nhớ làm việc

RAM, cache, SSD và kho lưu trữ có độ bền, độ trễ và dung lượng khác nhau. Ghi log ra đĩa giúp dữ liệu tồn tại sau khi tiến trình dừng, nhưng không làm dữ liệu truy cập nhanh như trạng thái trong RAM. Phân tích nên tách:

- Bộ nhớ làm việc cần để ra quyết định.
- Dung lượng lưu trữ lịch sử.
- Buffer I/O và chỉ mục.
- Chi phí ghi đồng bộ, flush và đọc lại.

## 11. Khi nào có thể chuyển bài toán online thành offline?

Một số hệ thống có thể trì hoãn quyết định hoặc gom yêu cầu để có thêm thông tin. Việc này có thể cải thiện chất lượng quyết định nhưng làm thay đổi yêu cầu dịch vụ.

Các cách thường gặp:

- **Batching:** chờ một nhóm yêu cầu rồi tối ưu thứ tự xử lý trong nhóm.
- **Buffering:** giữ một cửa sổ yêu cầu để có lookahead hữu hạn.
- **Hẹn giờ:** gom yêu cầu đến trong một khoảng thời gian rồi xử lý chung.
- **Lập kế hoạch theo dự báo:** dùng dự báo tương lai nhưng phải mô hình hóa sai số dự báo.
- **Reoptimization:** cho phép sửa quyết định cũ với một chi phí hủy hoặc di chuyển.

Không cách nào trong số này tự động biến một luồng không giới hạn thành offline hoàn toàn. Batching chỉ cung cấp thông tin trong batch; dự báo không phải dữ liệu tương lai chắc chắn; reoptimization thêm chi phí và ràng buộc.

### Ví dụ gom yêu cầu ghi

Một dịch vụ ghi từng bản ghi ngay khi nhận có thể phát sinh nhiều thao tác I/O nhỏ. Nếu gom 1.000 bản ghi vào một buffer rồi ghi thành batch, throughput có thể tăng nhờ I/O tuần tự. Đổi lại, bản ghi đầu tiên phải chờ các bản ghi khác hoặc hết thời gian flush. Hệ thống cần chọn kích thước batch và thời gian chờ theo yêu cầu độ trễ.

### Ví dụ lập lịch có lookahead

Một bộ lập lịch online có thể nhìn trước 5 công việc đã đến trong buffer và chọn thứ tự xử lý tốt hơn. Nó vẫn không biết công việc thứ sáu chưa đến. Nếu buffer lớn hơn, chất lượng có thể tăng nhưng RAM và độ trễ cũng tăng.

## 12. Cách phân tích một thuật toán online và khả năng lưu trữ

Dùng quy trình sau khi đọc đặc tả hoặc thiết kế hệ thống:

1. **Xác định luồng đầu vào:** phần tử nào đến, theo thứ tự nào và có thể đến vô hạn hay không.
2. **Xác định thông tin tại thời điểm quyết định:** thuật toán biết tiền tố, cửa sổ lookahead hay toàn bộ đầu vào.
3. **Xác định hạn chót:** quyết định phải trả lời ngay, trong một batch hay sau khi kết thúc luồng.
4. **Xác định khả năng sửa:** quyết định cũ có thể thay đổi, hủy hoặc bù trừ không.
5. **Đo bộ nhớ trạng thái:** số bit hoặc số từ cần giữ theo n, số khóa, kích thước cửa sổ và sai số.
6. **Xác định lưu trữ ngoài:** dữ liệu có được ghi log, đọc lại, truy cập ngẫu nhiên hay quét nhiều lượt.
7. **Chọn mô hình chi phí:** thời gian, bộ nhớ, I/O, độ trễ và throughput.
8. **Chọn chuẩn so sánh:** OPT offline, cận dưới, nghiệm tối ưu theo cửa sổ hoặc SLA của hệ thống.
9. **Phân tích worst-case và xác suất:** xét dãy đối kháng, phân bố đầu vào và ngẫu nhiên của thuật toán.
10. **Nêu đánh đổi:** chất lượng quyết định, bộ nhớ, độ trễ, chi phí lưu trữ và khả năng khôi phục.

### Mẫu mô tả ngắn

~~~text
Information model: online / offline / lookahead-k
Decision deadline: immediate / batched / end-of-input
Revisions allowed: yes / no; revision cost = ...
Working memory: ... bits or words
Persistent storage: ... bytes; reread passes = ...
I/O model: sequential/random; block size = ...
Quality metric: competitive ratio / approximation / error
Time and latency: ...
~~~

Mẫu này giúp người đọc biết chính xác thuật toán đang được đánh giá dưới giả định nào.

## 13. Phân tích chi phí theo cả hai trục

Một thuật toán có thể có thời gian xử lý mỗi phần tử nhỏ nhưng cần bộ nhớ tăng theo toàn bộ lịch sử. Thuật toán khác có thể giữ trạng thái rất nhỏ nhưng phải đọc lại dữ liệu hoặc chấp nhận sai số. Vì vậy, cần lập mô hình chi phí dạng vector thay vì chỉ ghi một độ phức tạp duy nhất.

### 13.1. Các đại lượng cần tách

Gọi n là số sự kiện hoặc yêu cầu đã nhận, S(n) là bộ nhớ làm việc, D(n) là dung lượng lịch sử được lưu, P là số lượt đọc lại và I(n) là tổng lượng dữ liệu I/O. Một mô tả có thể gồm:

~~~text
T(n) = total processing time
S(n) = peak working memory
D(n) = persistent data retained
P    = number of passes over stored input
I(n) = total bytes or blocks transferred
L    = response latency
~~~

Các đại lượng không thể thay thế lẫn nhau. Ghi toàn bộ lịch sử có thể làm D(n) = O(n) nhưng S(n) vẫn O(1) hoặc O(log n) nếu thuật toán chỉ cập nhật một trạng thái nhỏ. Ngược lại, giữ một chỉ mục lớn trong RAM có thể làm S(n) tăng dù không lưu log đầy đủ.

### 13.2. Ví dụ: đếm sự kiện

Giả sử cần đếm tổng số sự kiện đã đến:

~~~text
count = 0
for each event in stream:
    count += 1
~~~

Nếu chỉ cần kết quả cuối, bộ nhớ cho bộ đếm là O(log n) bit. Nếu phải lưu mọi sự kiện để kiểm toán, dung lượng lưu trữ tăng O(n*s), với s là số byte mỗi sự kiện. Hai yêu cầu có thể được đáp ứng đồng thời bằng cách cập nhật count và ghi event vào log.

Nếu sau đó cần trả lời “sự kiện thứ 42.000 có trường nào?”, bộ đếm không đủ; phải giữ log hoặc một cấu trúc chỉ mục cho phép truy cập. Loại truy vấn sau này quyết định khả năng lưu trữ cần thiết, không phải nhãn online.

### 13.3. Ví dụ: cửa sổ trượt

Một hệ thống có thể chỉ cần số yêu cầu trong 10 phút gần nhất. Nó không cần giữ lịch sử vô hạn; có thể dùng hàng đợi thời gian hoặc bucket theo khoảng thời gian để xóa dữ liệu hết hạn. Bộ nhớ phụ thuộc tốc độ đến cực đại trong cửa sổ, không phụ thuộc toàn bộ số sự kiện từ lúc hệ thống khởi động.

Thuật toán vẫn cập nhật online khi sự kiện đến. Việc bỏ dữ liệu cũ là quyết định lưu trữ theo yêu cầu truy vấn; nó không làm thuật toán offline.

## 14. Lưu ý khi dùng competitive ratio

Competitive ratio phù hợp với bài toán tối ưu hóa online, nơi có thể xác định chi phí ALG và nghiệm tối ưu offline OPT trên cùng một dãy. Nó không phải thước đo chung cho mọi bộ xử lý luồng hoặc mọi dịch vụ trực tuyến.

### 14.1. Phải định nghĩa chi phí

Trong bài toán thuê/mua, chi phí là tổng tiền thuê và tiền mua. Trong lập lịch, chi phí có thể là tổng thời gian hoàn thành, số công việc trễ hạn hoặc giá trị bị mất. Trong bộ nhớ đệm, chi phí có thể là số lần cache miss hoặc tổng chi phí nạp trang. Nếu không định nghĩa chi phí, phát biểu “competitive ratio bằng 2” không có ý nghĩa rõ ràng.

### 14.2. Phải dùng cùng một dãy đầu vào

ALG(I) và OPT(I) phải được đánh giá trên cùng dãy I. OPT được phép biết toàn bộ I trước khi quyết định, còn ALG chỉ thấy tiền tố. Không được so ALG trên một workload với OPT trên một workload khác rồi gọi tỷ số đó là competitive ratio.

### 14.3. Trường hợp OPT bằng 0

Nếu OPT(I) có thể bằng 0, tỷ số ALG(I)/OPT(I) không xác định. Khi đó thường dùng dạng có hằng số cộng:

~~~text
ALG(I) <= c * OPT(I) + beta
~~~

hoặc giới hạn miền đầu vào để OPT luôn dương. Phải nêu quy ước trong định lý.

### 14.4. Randomized competitive analysis

Với thuật toán ngẫu nhiên, cần phân biệt đối thủ oblivious chọn trước dãy đầu vào và đối thủ adaptive có thể phản ứng với hành vi của thuật toán. Bảo đảm kỳ vọng dưới hai mô hình này có thể khác nhau. Cần nêu rõ kỳ vọng lấy theo ngẫu nhiên nào và đối thủ được quan sát những gì.

## 15. Những lỗi thường gặp

- **Đồng nhất online với bộ nhớ nhỏ:** online chỉ giới hạn thông tin tương lai và thời điểm quyết định; nó vẫn có thể lưu toàn bộ quá khứ.
- **Đồng nhất offline với giữ toàn bộ trong RAM:** offline có thể đọc tệp đã biết trước bằng nhiều lượt với RAM hạn chế.
- **Coi mọi streaming algorithm là online optimization:** một thuật toán streaming có thể chỉ cập nhật tóm tắt và trả kết quả cuối, không cam kết quyết định cho từng phần tử.
- **Cho rằng ghi log làm quyết định trở thành offline:** log chỉ lưu quá khứ, không tiết lộ tương lai.
- **Bỏ qua hạn chót:** nếu thuật toán trì hoãn quyết định để gom batch, độ trễ và kích thước buffer phải được tính.
- **Không nêu quyền sửa quyết định:** cho phép hủy hoặc di chuyển quyết định cũ làm thay đổi mô hình online.
- **Chỉ báo cáo competitive ratio:** bỏ qua bộ nhớ, I/O, latency và throughput.
- **So sánh với OPT không cùng đầu vào:** ALG và OPT phải chạy trên cùng một dãy yêu cầu.
- **Không nêu đối thủ:** deterministic và randomized online algorithms có thể được đánh giá dưới mô hình đối thủ khác nhau.
- **Trộn RAM với lưu trữ bền vững:** dung lượng log trên đĩa không đồng nghĩa với bộ nhớ làm việc sẵn sàng cho quyết định tức thời.

## 16. Bài tập tự kiểm tra

### Bài 1: Phân loại hai trục

Một dịch vụ nhận yêu cầu, quyết định chấp nhận ngay, đồng thời ghi mọi yêu cầu vào SSD. Dịch vụ thuộc tổ hợp nào? Vì sao?

**Gợi ý trả lời:** online và có khả năng lưu lịch sử đầy đủ. Quyết định chỉ dựa trên yêu cầu đã đến; ghi log không tiết lộ tương lai.

### Bài 2: Offline nhưng RAM nhỏ

Một tệp đã có sẵn trên đĩa. Chương trình sắp xếp tệp bằng cách chia thành run vừa RAM rồi trộn nhiều lượt. Đây là online hay offline? Tài nguyên nào bị giới hạn?

**Gợi ý trả lời:** offline vì toàn bộ tệp đã sẵn sàng trước khi lập kế hoạch. RAM bị giới hạn; dung lượng lưu trữ ngoài và số lần I/O là các tài nguyên quan trọng.

### Bài 3: Online hay streaming?

Một chương trình đọc luồng số, duy trì tổng và số lượng, rồi in trung bình khi luồng kết thúc. Nó có cần lưu toàn bộ lịch sử không? Nó có phải bài toán online optimization không?

**Gợi ý trả lời:** không cần lưu toàn bộ lịch sử; chỉ giữ tổng và bộ đếm. Đây là thuật toán streaming một lượt. Nó cập nhật theo luồng nhưng không phải ví dụ điển hình của quyết định tối ưu không thể đảo ngược.

### Bài 4: Competitive ratio của thuê/mua

Giá mua B = 20, tiền thuê mỗi ngày bằng 1. Chiến lược thuê 19 ngày rồi mua nếu vẫn cần dùng. Nếu mùa kéo dài 25 ngày, chi phí thuật toán và OPT là bao nhiêu?

**Gợi ý trả lời:** thuật toán trả 19 tiền thuê và 20 tiền mua, tổng 39. OPT biết trước mùa dài hơn 20 ngày nên mua ngay, chi phí 20. Tỷ số 39/20 = 1,95, nhỏ hơn 2.

### Bài 5: Bộ nhớ và log

Một bộ đếm xử lý n sự kiện, mỗi sự kiện s byte. Nếu chỉ giữ count thì bộ nhớ trạng thái tăng theo gì? Nếu ghi mọi sự kiện vào log thì dung lượng lưu trữ tăng theo gì?

**Gợi ý trả lời:** count cần O(log n) bit (giả sử bộ đếm biểu diễn n); log cần O(ns) byte, chưa tính metadata và chỉ mục. Hai tài nguyên này có thể cùng tồn tại.

### Bài 6: Buffering

Một hệ thống giữ tối đa 100 yêu cầu trước khi xử lý theo batch. Nó có trở thành offline hoàn toàn không? Nêu hai chi phí của buffer.

**Gợi ý trả lời:** không; nó chỉ có lookahead hữu hạn trong batch, các yêu cầu tương lai ngoài batch vẫn chưa biết. Buffer dùng bộ nhớ và làm tăng độ trễ chờ batch.

## Kết luận

Quyết định online và khả năng lưu dữ liệu là hai đặc điểm độc lập. Online mô tả thuật toán phải hành động khi chỉ biết tiền tố nào và có phải cam kết trước khi thấy tương lai hay không. Offline mô tả quyền biết toàn bộ đầu vào để lập kế hoạch. Lưu trữ mô tả dung lượng, thời gian giữ, khả năng đọc lại và chi phí truy cập dữ liệu.

Do đó, một hệ thống online có thể ghi toàn bộ lịch sử ra log; một thuật toán offline có thể bị giới hạn RAM và dùng nhiều lượt I/O trên đĩa. Streaming thường kết hợp xử lý theo luồng với bộ nhớ nhỏ, nhưng không đồng nghĩa mọi quyết định của nó đều là quyết định online không thể đảo ngược.

Khi phân tích, hãy nêu riêng mô hình thông tin, hạn chót quyết định, quyền sửa quyết định, bộ nhớ làm việc, lưu trữ ngoài, số lượt đọc và chi phí I/O. Với bài toán tối ưu hóa online, có thể dùng competitive ratio để so sánh với OPT offline trên cùng đầu vào; đồng thời vẫn phải báo cáo thời gian, bộ nhớ, độ trễ và khả năng lưu lịch sử. Chỉ khi hai trục được mô tả riêng, kết luận về thuật toán mới chính xác và có thể áp dụng vào hệ thống thực tế.
