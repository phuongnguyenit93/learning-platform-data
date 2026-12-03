# Khử khấu hao bằng chia nhỏ công việc giữa các thao tác

Phân tích khấu hao cho biết chi phí trung bình trên một chuỗi thao tác có thể nhỏ dù một thao tác riêng lẻ rất tốn kém. Chẳng hạn, mảng động có thể thêm phần tử với chi phí khấu hao \(O(1)\), nhưng lần thêm làm mảng đầy vẫn phải cấp phát vùng mới và sao chép \(\Theta(n)\) phần tử. Nếu hệ thống có yêu cầu giới hạn độ trễ của từng yêu cầu, chỉ biết chi phí khấu hao là chưa đủ.

**Khử khấu hao** (deamortization) biến một công việc lớn thành các phần nhỏ, thực hiện dần qua nhiều thao tác thông thường. Thay vì dồn toàn bộ việc sao chép vào một lần thêm, cấu trúc có thể sao chép một số phần tử cố định sau mỗi thao tác. Để làm được điều đó, hệ thống phải duy trì tính đúng đắn trong thời gian có cả cấu trúc cũ và cấu trúc mới.

Sau bài học, người học có thể:

- Phân biệt bảo đảm khấu hao với bảo đảm trường hợp xấu nhất cho từng thao tác.
- Xác định khối lượng công việc cần chia nhỏ, ngân sách xử lý mỗi thao tác và thời hạn hoàn tất.
- Mô tả cách duy trì cấu trúc cũ và mới trong khi chuyển dữ liệu từng phần.
- Phân tích một mảng động tăng dung lượng bằng sao chép tăng dần.
- Giải thích cách tái băm tăng dần trong bảng băm và các điều kiện để thao tác vẫn đúng.
- Đánh giá chi phí bộ nhớ bổ sung, truy vấn trong giai đoạn chuyển tiếp và giới hạn của kỹ thuật.

## 1. Vì sao chi phí khấu hao chưa kiểm soát được độ trễ?

Xét mảng động tăng dung lượng gấp đôi. Phần lớn thao tác thêm chỉ ghi một phần tử, tốn \(O(1)\). Khi mảng đầy, thao tác thêm tiếp theo cấp phát vùng nhớ mới và sao chép \(n\) phần tử, tốn \(\Theta(n)\). Trên một chuỗi \(N\) lần thêm, tổng số phần tử được sao chép là \(O(N)\), nên chi phí khấu hao của mỗi lần thêm là \(O(1)\).

Tuy nhiên, một yêu cầu cụ thể vẫn có thể phải chờ sao chép toàn bộ mảng. Nếu một dịch vụ xử lý yêu cầu tương tác, độ trễ lớn của một yêu cầu có thể quan trọng hơn thời gian trung bình của cả chuỗi. Đây là khoảng cách giữa hai loại bảo đảm:

| Loại bảo đảm | Câu hỏi được trả lời | Ví dụ với mảng động |
|---|---|---|
| Chi phí khấu hao | Tổng chi phí của \(N\) thao tác bị chặn thế nào? | \(N\) lần thêm tốn \(O(N)\) tổng cộng |
| Chi phí xấu nhất từng thao tác | Một thao tác riêng lẻ có thể tốn tối đa bao nhiêu? | Lần tăng dung lượng có thể tốn \(\Theta(n)\) |
| Chi phí sau khử khấu hao | Có thể giới hạn lượng công việc trong mỗi thao tác không? | Mỗi lần thêm sao chép một số phần tử cố định |

Khử khấu hao hướng đến việc giới hạn đỉnh chi phí của từng thao tác. Nó thường cần thêm trạng thái, bộ nhớ và logic xử lý trong giai đoạn chuyển tiếp.

## 2. Ý tưởng chia nhỏ công việc

Giả sử một thao tác lớn cần thực hiện \(W(n)\) đơn vị công việc. Nếu cấu trúc có ít nhất \(D(n)\) thao tác tiếp theo trước khi kết quả mới bắt buộc phải hoàn tất, ta có thể phân bổ:

\[
k(n)=\left\lceil\frac{W(n)}{D(n)}\right\rceil
\]

đơn vị công việc cho mỗi thao tác. Sau tối đa \(D(n)\) thao tác, tổng ngân sách đã thực hiện đủ công việc:

\[
k(n)D(n)\ge W(n).
\]

Nếu \(W(n)=\Theta(n)\) và \(D(n)=\Theta(n)\), ngân sách mỗi thao tác là \(O(1)\). Đây là tình huống thường gặp khi một lần tăng dung lượng tạo ra một lượng chỗ trống tỷ lệ với kích thước dữ liệu cũ.

Một kế hoạch khử khấu hao cần xác định rõ:

1. Công việc nào có thể tạm dừng và tiếp tục sau?
2. Mỗi phần công việc nhỏ có giới hạn chi phí bao nhiêu?
3. Có bao nhiêu thao tác để hoàn tất trước thời điểm bắt buộc?
4. Trong lúc chuyển tiếp, truy vấn và cập nhật được xử lý ở cấu trúc nào?
5. Điều gì xảy ra nếu dữ liệu thay đổi trong khi công việc nền chưa hoàn tất?

Chỉ chia vòng lặp sao chép thành nhiều đoạn là chưa đủ. Cấu trúc phải trả lời đúng truy vấn ở mọi thời điểm, kể cả khi một phần dữ liệu còn ở nơi cũ và phần khác đã được chuyển sang nơi mới.

## 3. Các điều kiện để khử khấu hao thành công

Không phải mọi thao tác khấu hao đều có thể được chuyển trực tiếp thành bảo đảm xấu nhất nhỏ. Một thiết kế thường cần các điều kiện sau:

- **Công việc có thể chia nhỏ:** có thể tạm dừng sau một số bước và tiếp tục mà không phải làm lại từ đầu.
- **Có đủ thời gian:** số thao tác thông thường trước lần xây dựng tiếp theo đủ để hoàn thành phần việc còn lại.
- **Có trạng thái tiến độ:** cấu trúc biết chính xác phần nào đã xử lý và phần nào chưa xử lý.
- **Có cách truy cập dữ liệu trong lúc chuyển:** truy vấn phải tìm được giá trị đúng dù nó đang ở cấu trúc cũ hay mới.
- **Cập nhật được phối hợp:** thay đổi phát sinh trong thời gian chuyển tiếp không bị mất hoặc áp dụng hai lần.
- **Mỗi phần việc có chi phí bị chặn:** một bước được gọi là hằng số chỉ khi dữ liệu mà bước đó xử lý cũng có kích thước bị chặn.

Nếu công việc không thể chia nhỏ, thời gian hoàn tất không có đủ khoảng trống, hoặc cấu trúc không thể trả lời truy vấn khi chỉ mới chuyển một phần, cần một thiết kế khác. Khi đó, bảo đảm khấu hao có thể vẫn là kết quả phù hợp nhất.

## 4. Mẫu thiết kế: duy trì cấu trúc cũ và cấu trúc mới

Một mẫu phổ biến là **xây dựng tăng dần** (incremental rebuilding):

1. Khi phát hiện cần xây dựng lại, tạo cấu trúc mới và giữ cấu trúc cũ.
2. Ghi nhận vị trí hoặc đơn vị công việc tiếp theo cần chuyển.
3. Trong mỗi thao tác của người dùng, thực hiện một lượng chuyển đổi có giới hạn.
4. Truy vấn kiểm tra cấu trúc mới và phần còn hiệu lực của cấu trúc cũ.
5. Cập nhật mới được đưa vào đúng nơi để không bị ghi đè khi chuyển dữ liệu.
6. Khi toàn bộ dữ liệu đã chuyển, bỏ cấu trúc cũ và kết thúc giai đoạn chuyển tiếp.

Có thể hình dung trạng thái chuyển tiếp như sau:

    Trước khi xây dựng lại:
        [Cấu trúc cũ: toàn bộ dữ liệu]

    Trong khi chuyển:
        [Cấu trúc cũ: phần chưa chuyển]
        [Cấu trúc mới: phần đã chuyển + dữ liệu mới]
        [con trỏ tiến độ: vị trí tiếp theo]

    Sau khi hoàn tất:
        [Cấu trúc mới: toàn bộ dữ liệu]

Trong giai đoạn giữa, hai cấu trúc cùng tồn tại. Vì vậy, bộ nhớ đỉnh thường lớn hơn bộ nhớ sau khi hoàn tất. Đổi lại, mỗi thao tác chỉ phải xử lý một phần nhỏ của công việc xây dựng lại.

## 5. Ví dụ: tăng dung lượng mảng bằng sao chép tăng dần

Xét mảng động chỉ hỗ trợ thêm ở cuối và đọc hoặc ghi theo chỉ số. Mảng có dung lượng \(m\) và đang đầy, tức có \(m\) phần tử. Cách thông thường cấp phát mảng \(2m\) ô rồi sao chép toàn bộ \(m\) phần tử trong một thao tác.

Ta thay đổi cách làm:

- Giữ mảng cũ có \(m\) ô.
- Tạo mảng mới có \(2m\) ô.
- Dùng biến copied cho biết đã chuyển bao nhiêu phần tử đầu tiên.
- Mỗi thao tác công khai chuyển thêm một phần tử từ mảng cũ sang mảng mới.
- Phần tử mới được thêm trực tiếp vào mảng mới ở vị trí size.

Vì mảng cũ đầy khi bắt đầu chuyển, có đúng \(m\) phần tử cần sao chép. Mảng mới có thêm \(m\) ô trống. Mỗi lần thêm vừa chuyển một phần tử cũ, vừa ghi một phần tử mới. Sau \(m\) lần thêm, việc sao chép hoàn tất đúng lúc mảng mới đầy.

### Giả mã

    append(x):
        if not migrating and size == capacity:
            oldArray = array
            oldCapacity = capacity
            array = allocate(2 * capacity)
            capacity = 2 * capacity
            copied = 0
            migrating = true

        if migrating and copied < oldCapacity:
            array[copied] = oldArray[copied]
            copied += 1

        array[size] = x
        size += 1

        if migrating and copied == oldCapacity:
            release(oldArray)
            migrating = false

Giả mã trên tập trung vào việc thêm phần tử. Nó giả định thao tác cấp phát vùng mới có chi phí bị chặn hoặc có thể được thực hiện theo trang/khối; giả định này sẽ được xem xét riêng ở phần giới hạn.

### Vì sao không ghi đè dữ liệu chưa chuyển?

Khi bắt đầu chuyển, các phần tử cũ nằm ở chỉ số từ 0 đến \(m-1\). Phần tử mới được thêm bắt đầu ở chỉ số \(m\), rồi tăng dần. Vì vậy, vùng chỉ số mới được ghi bởi append không trùng với vùng chỉ số cũ đang được sao chép.

Biến copied tạo ra một ranh giới:

- Chỉ số nhỏ hơn copied: phần tử đã được chuyển sang mảng mới.
- Chỉ số từ copied đến oldCapacity - 1: phần tử vẫn còn ở mảng cũ.
- Chỉ số từ oldCapacity trở lên: có thể chứa các phần tử mới được thêm trong giai đoạn chuyển.

Ranh giới này cũng được dùng để xử lý thao tác đọc và ghi theo chỉ số.

## 6. Đọc và cập nhật khi mảng đang chuyển

Nếu chỉ hỗ trợ append, phần tử cũ được sao chép tuần tự và phần tử mới luôn nằm ở vùng cuối mảng mới. Với giao diện có thêm get và set, cần định tuyến truy cập theo tiến độ:

    get(i):
        if migrating and i < oldCapacity and i >= copied:
            return oldArray[i]
        return array[i]

    set(i, value):
        if migrating and i < oldCapacity and i >= copied:
            oldArray[i] = value
        else:
            array[i] = value

Nếu một vị trí chưa được chuyển, thao tác set ghi vào mảng cũ. Khi tiến độ chuyển đến vị trí đó, giá trị mới nhất được sao chép sang mảng mới. Nếu vị trí đã chuyển, thao tác set ghi vào mảng mới. Nhờ vậy, dữ liệu không bị mất hoặc bị ghi đè bởi bản cũ.

Có thể thực hiện một bước chuyển trước hoặc sau thao tác công khai, miễn là thứ tự định tuyến được xác định nhất quán. Ví dụ, nếu chuyển trước rồi mới thực hiện set, vị trí vừa chuyển phải được xem là thuộc mảng mới.

Các điều kiện cần giữ:

- Mỗi chỉ số hợp lệ luôn có một bản chính được dùng để trả lời get.
- Mỗi set cập nhật đúng bản chính theo ranh giới chuyển.
- Mỗi phần tử cũ được sao chép đúng một lần.
- Phần tử mới được ghi trực tiếp vào mảng mới.
- Chỉ giải phóng mảng cũ sau khi không còn vị trí nào cần đọc từ nó.

Đối với thao tác xóa hoặc chèn ở giữa, các chỉ số có thể dịch chuyển và ranh giới đơn giản trên không còn đủ. Cần thêm ánh xạ chỉ số, đánh dấu xóa hoặc một cách biểu diễn khác. Không nên áp dụng giả mã append/get/set cho mọi loại thao tác mảng mà chưa chứng minh tính đúng đắn.

## 7. Phân tích chi phí xấu nhất của mảng tăng dần

Giả sử mỗi lần append thực hiện:

- Một bước sao chép, chi phí \(O(1)\).
- Một lần ghi phần tử mới, chi phí \(O(1)\).
- Một số phép kiểm tra và cập nhật trạng thái, chi phí \(O(1)\).

Khi đó chi phí của mỗi append trong giai đoạn chuyển bị chặn bởi hằng số:

\[
T_{\mathrm{append,worst}}(n)=O(1).
\]

Trước đây, một lần append có thể sao chép \(m\) phần tử và tốn \(\Theta(m)\). Sau khử khấu hao, \(m\) phần tử được sao chép qua \(m\) lần append, mỗi lần một phần tử. Tổng công việc sao chép vẫn là \(\Theta(m)\), nhưng phần việc lớn không còn dồn vào một thao tác.

Mảng mới có dung lượng \(2m\), còn mảng cũ có dung lượng \(m\). Trong thời gian chuyển, bộ nhớ lưu trữ là:

\[
S_{\mathrm{peak}}=m+2m=3m=O(m).
\]

Sau khi chuyển xong, mảng cũ được giải phóng và chỉ còn \(2m\) ô. Khử khấu hao giảm độ trễ của thao tác đổi kích thước bằng cách chấp nhận đỉnh bộ nhớ tạm thời cao hơn.

Nếu mỗi phần tử có kích thước biến đổi hoặc thao tác sao chép một phần tử không có chi phí hằng số, cần chia nhỏ theo byte hoặc theo đơn vị công việc thực tế thay vì chỉ đếm số phần tử.

## 8. Điều kiện đủ thời gian trước lần tăng tiếp theo

Khi mảng đầy ở dung lượng \(m\), mảng mới có dung lượng \(2m\). Sau khi bắt đầu chuyển, nó còn \(m\) vị trí để nhận phần tử mới. Nếu mỗi lần append chuyển một phần tử cũ, cần đúng \(m\) lần append để chuyển xong \(m\) phần tử cũ.

Trong cùng khoảng đó, số phần tử mới tăng từ \(m\) lên \(2m\). Do vậy, trước khi mảng mới đầy và cần một lần tăng tiếp theo, lần chuyển hiện tại đã hoàn tất.

Điều kiện này là phần quan trọng của chứng minh. Nếu tốc độ thêm dữ liệu cao hơn tốc độ chuyển, cấu trúc mới có thể đầy trong khi cấu trúc cũ chưa được chuyển xong. Khi đó phải:

- Tăng số phần tử chuyển mỗi thao tác.
- Dự trữ thêm dung lượng để kéo dài thời hạn.
- Cho phép nhiều giai đoạn chuyển tiếp cùng tồn tại với quy tắc định tuyến phức tạp hơn.
- Hoặc chọn một cấu trúc khác có lịch xây dựng phù hợp.

Không thể khẳng định một ngân sách sao chép cố định là đủ nếu chưa chứng minh có đủ số thao tác trước deadline.

## 9. Ví dụ khác: tái băm tăng dần trong bảng băm

Bảng băm thường phải tăng kích thước khi hệ số tải vượt ngưỡng. Cách tái băm thông thường tạo bảng mới rồi chuyển mọi khóa từ bảng cũ sang bảng mới. Nếu có \(n\) khóa, một lần tái băm có thể tốn \(\Theta(n)\).

Tái băm tăng dần giữ hai bảng trong giai đoạn chuyển:

- Bảng cũ vẫn chứa những khóa chưa chuyển.
- Bảng mới nhận các khóa mới và những khóa đã được chuyển.
- Một con trỏ hoặc trạng thái theo dõi vị trí chuyển tiếp.
- Mỗi thao tác công khai chuyển một số lượng ô hoặc mục có giới hạn.

Định tuyến thao tác có thể như sau:

**Tra cứu:** kiểm tra bảng mới trước. Nếu chưa tìm thấy, xác định phần tương ứng trong bảng cũ còn chưa chuyển hay không; nếu còn, tra cứu ở đó. Khi phần cũ đã chuyển hoàn toàn, không cần kiểm tra nó nữa.

**Chèn:** chèn khóa mới vào bảng mới. Không đưa khóa mới vào bảng cũ, vì như vậy sẽ tạo thêm dữ liệu cần chuyển và có thể làm rối tiến độ.

**Xóa:** tìm khóa ở bảng mới và phần chưa chuyển của bảng cũ. Nếu khóa còn ở bảng cũ, xóa hoặc đánh dấu xóa tại đó để bước chuyển sau không đưa khóa đã xóa trở lại bảng mới.

**Chuyển mục:** mỗi thao tác chuyển một số lượng mục giới hạn từ bảng cũ sang bảng mới, cập nhật trạng thái để tra cứu biết nơi nào còn có thể chứa khóa.

Với bảng băm dùng chaining, chuyển nguyên một bucket có thể không có chi phí hằng số vì một bucket có thể chứa nhiều khóa. Muốn giới hạn công việc xấu nhất, cần theo dõi cả vị trí trong bucket và chỉ chuyển tối đa một số nút cố định mỗi thao tác. Với bảng băm địa chỉ mở, cũng cần giới hạn số ô được quét, kể cả ô trống.

Tái băm tăng dần giảm đỉnh chi phí do chuyển toàn bộ bảng. Nó không tự biến mọi thao tác bảng băm thành \(O(1)\) xấu nhất: tra cứu vẫn có thể tốn tuyến tính khi nhiều khóa va chạm. Bảo đảm kỳ vọng của bảng băm vẫn cần giả định về hàm băm và phân phối khóa.

## 10. Chi phí tra cứu trong giai đoạn chuyển tiếp

Giữ hai cấu trúc đồng thời có nghĩa truy vấn có thể phải kiểm tra nhiều nơi. Nếu số cấu trúc luôn bị chặn bởi một hằng số, chi phí tra cứu có thể chỉ tăng một hệ số hằng số. Nếu một truy vấn phải kiểm tra nhiều vùng hoặc nhiều phiên bản không bị chặn, khử khấu hao phần xây dựng có thể làm chi phí truy vấn tăng theo.

Một thiết kế đúng cần nêu:

- Quy tắc xác định dữ liệu nằm ở bản cũ hay bản mới.
- Thứ tự tìm kiếm giữa các bản.
- Cách xử lý cập nhật và xóa trong lúc chuyển.
- Cách ngăn dữ liệu bị trả về hai lần hoặc bị mất.
- Thời điểm có thể giải phóng bản cũ.

Nếu cấu trúc mới chưa sẵn sàng để trả lời một loại truy vấn, có thể cần kết hợp kết quả từ phần đã chuyển và phần chưa chuyển. Chi phí kết hợp đó phải được tính vào cận từng thao tác.

## 11. Phân biệt khử khấu hao với xử lý nền thông thường

Một tác vụ chạy nền không tự động tạo ra bảo đảm xấu nhất cho thao tác công khai. Để gọi là khử khấu hao, cần chứng minh công việc nền tiến triển đủ nhanh và thao tác công khai vẫn có câu trả lời đúng trong suốt quá trình.

| Cách làm | Đặc điểm | Có bảo đảm xấu nhất cho thao tác không? |
|---|---|---|
| Chờ xây dựng lại toàn bộ | Một thao tác thực hiện hết công việc lớn | Không, thao tác đó có thể tốn \(\Theta(n)\) |
| Chạy nền không có ngân sách | Công việc được thực hiện khi hệ thống rảnh | Chưa chắc; có thể không hoàn tất trước deadline |
| Chia nhỏ theo ngân sách cố định | Mỗi thao tác thực hiện tối đa \(k\) đơn vị | Có, nếu đơn vị việc bị chặn và lịch hoàn tất được chứng minh |
| Xây dựng tăng dần có truy cập kép | Duy trì tính đúng đắn trong khi hai cấu trúc cùng tồn tại | Có thể, nếu chi phí truy cập kép và cập nhật đều bị chặn |

Nếu hệ thống có nhiều luồng hoặc tác vụ nền bất đồng bộ, còn phải xử lý đồng bộ và nhất quán. Một phần tử không được đồng thời chuyển và cập nhật theo cách khiến một bản cũ ghi đè bản mới.

## 12. Lập ngân sách và deadline cho công việc nền

Một phương pháp thiết kế thực tế là chia công việc lớn thành các đơn vị có chi phí tối đa \(c\). Gọi:

- \(W(n)\): tổng số đơn vị cần hoàn thành.
- \(D(n)\): số thao tác công khai có thể diễn ra trước deadline.
- \(k\): số đơn vị tối đa xử lý sau mỗi thao tác.

Chọn:

\[
k\ge \left\lceil\frac{W(n)}{D(n)}\right\rceil.
\]

Nếu mỗi đơn vị có chi phí tối đa \(c\), phần công việc nền thêm vào mỗi thao tác bị chặn bởi:

\[
T_{\mathrm{background}}\le kc.
\]

Tổng chi phí thao tác công khai là:

\[
T_{\mathrm{operation}}
=T_{\mathrm{normal}}+T_{\mathrm{background}}+T_{\mathrm{routing}}.
\]

Để có cận xấu nhất, cả ba thành phần phải được chặn. Không đủ nếu chỉ chứng minh phần sao chép là hằng số nhưng thao tác tra cứu trong hai cấu trúc có thể quét một lượng dữ liệu không giới hạn.

Nếu \(D(n)\) quá nhỏ so với \(W(n)\), ngân sách mỗi thao tác phải tăng. Nếu không thể tăng ngân sách mà vẫn đáp ứng yêu cầu độ trễ, cần thay đổi biểu diễn hoặc chấp nhận bảo đảm khấu hao thay vì bảo đảm từng thao tác.

## 13. Ảnh hưởng đến bộ nhớ và tính nhất quán

Trong giai đoạn chuyển tiếp, cấu trúc cũ chưa thể giải phóng vì một phần dữ liệu vẫn nằm trong đó. Cấu trúc mới đã được cấp phát nhưng chưa chứa đầy đủ dữ liệu. Do đó:

- Bộ nhớ đỉnh thường là tổng bộ nhớ của bản cũ, bản mới và trạng thái tiến độ.
- Các truy vấn có thể phải đọc hai bản.
- Cập nhật có thể phải ghi một trong hai bản hoặc cả hai, tùy tiến độ.
- Việc giải phóng bản cũ chỉ an toàn sau khi mọi dữ liệu cần thiết đã chuyển và không còn truy cập đang diễn ra.

Với ứng dụng đơn luồng, có thể quản lý tiến độ bằng một con trỏ. Với ứng dụng đồng thời, cần khóa, phiên bản, giao thức chuyển quyền sở hữu hoặc cơ chế nhất quán thích hợp. Nếu một luồng đọc bản cũ trong khi luồng khác giải phóng nó, có thể xảy ra lỗi truy cập bộ nhớ.

Khử khấu hao thường đánh đổi bộ nhớ tạm thời và độ phức tạp cài đặt để đổi lấy giới hạn độ trễ. Đây là một đánh đổi thuật toán, không chỉ là tối ưu hóa vòng lặp.

## 14. Khi nào chia nhỏ công việc không hiệu quả?

Khử khấu hao có thể không phù hợp trong một số tình huống:

- Công việc cần hoàn thành trước khi bất kỳ truy vấn nào có thể trả lời, và không có cách kết hợp bản cũ với bản mới.
- Không có đủ thao tác công khai để hoàn tất công việc trước deadline.
- Một đơn vị công việc không thể giới hạn chi phí, chẳng hạn xử lý một bucket có số phần tử không bị chặn.
- Dữ liệu thay đổi liên tục khiến phần đã chuyển phải xây lại hoặc cập nhật lặp lại.
- Bộ nhớ không đủ để giữ hai cấu trúc cùng lúc.
- Chi phí điều phối, định tuyến và đồng bộ lớn hơn lợi ích giảm độ trễ.

Một cách khử khấu hao tốt phải có tiến độ đơn điệu hoặc một bất biến tương đương: mỗi thao tác làm giảm phần công việc còn lại, không khiến nó tăng nhanh hơn ngân sách đã cấp. Nếu dữ liệu mới liên tục tạo thêm việc, cần tính cả công việc phát sinh đó vào phương trình ngân sách.

## 15. Các bước thiết kế và chứng minh

Khi muốn chuyển một cấu trúc có thao tác đắt tiền sang bảo đảm xấu nhất nhỏ, hãy làm theo quy trình:

1. **Xác định thao tác gây đỉnh chi phí.** Đó là sao chép, tái băm, xây chỉ mục, dọn rác hay một phép biến đổi khác?
2. **Đếm công việc thực tế.** Biểu diễn công việc thành số phần tử, số bucket, số byte hoặc số bước cần xử lý.
3. **Tìm deadline tự nhiên.** Xác định khi nào cấu trúc mới bắt buộc phải sẵn sàng, chẳng hạn trước khi vùng dự trữ đầy.
4. **Tính ngân sách mỗi thao tác.** Chọn số đơn vị công việc đủ để hoàn tất trước deadline.
5. **Xây dựng trạng thái tiến độ.** Dùng con trỏ, chỉ số, hàng đợi công việc hoặc bitmap để biết phần nào đã hoàn thành.
6. **Định nghĩa truy cập trong giai đoạn chuyển.** Chứng minh get, search, update và delete luôn đọc hoặc ghi đúng bản.
7. **Chứng minh không bỏ sót cập nhật.** Xét cập nhật xảy ra trước và sau khi một phần tử được chuyển.
8. **Chứng minh deadline.** Tổng ngân sách trước deadline phải ít nhất bằng tổng công việc cần làm.
9. **Tính bộ nhớ đỉnh.** Cộng bản cũ, bản mới và metadata tiến độ.
10. **Tính cận xấu nhất từng thao tác.** Cộng công việc nền với chi phí truy vấn, định tuyến, cấp phát và đồng bộ.
11. **Kiểm tra chuỗi bất lợi.** Xét tốc độ cập nhật cao nhất và những thao tác có thể làm thay đổi dữ liệu chưa chuyển.

## 16. Những lỗi thường gặp

**Đồng nhất chi phí khấu hao với chi phí xấu nhất.** Một chuỗi có trung bình \(O(1)\) vẫn có thể chứa thao tác \(\Theta(n)\). Muốn giới hạn từng thao tác phải chia nhỏ công việc hoặc đổi thiết kế.

**Chỉ chia vòng lặp sao chép mà không giữ cấu trúc đúng.** Trong lúc chuyển, truy vấn vẫn phải tìm được mọi phần tử. Cần quy tắc định tuyến giữa bản cũ và bản mới.

**Không tính cập nhật xảy ra trong lúc chuyển.** Nếu phần tử đã chuyển rồi nhưng thao tác set vẫn ghi vào bản cũ, bản mới sẽ giữ dữ liệu lỗi thời. Ngược lại, nếu phần tử chưa chuyển mà chỉ ghi bản mới, lần sao chép sau có thể ghi đè thay đổi.

**Chọn ngân sách mà không chứng minh deadline.** Nếu chỉ chuyển một phần tử mỗi thao tác nhưng chỉ còn ít thao tác trước khi cấu trúc mới đầy, công việc có thể chưa hoàn tất đúng hạn.

**Đếm bucket thay vì đếm mục có giới hạn.** Một bucket của bảng băm có thể chứa nhiều khóa. Chuyển cả bucket không nhất thiết là công việc \(O(1)\).

**Bỏ qua chi phí cấp phát.** Sao chép tăng dần không tự loại bỏ chi phí nếu thao tác allocate phải khởi tạo toàn bộ vùng nhớ mới trong một lần.

**Bỏ qua bộ nhớ đỉnh.** Trong thời gian chuyển, cả cấu trúc cũ và mới cùng tồn tại. Giới hạn độ trễ có thể phải trả bằng bộ nhớ tạm thời cao hơn.

**Cho rằng khử khấu hao làm mọi thao tác bảng băm có worst-case \(O(1)\).** Tái băm tăng dần chỉ chia nhỏ công việc chuyển bảng; va chạm khóa vẫn có thể làm tra cứu tốn kém.

## 17. Bài tập tự kiểm tra

### Bài 1. Tính ngân sách chuyển

Một cấu trúc cần sao chép \(12.000\) phần tử và có ít nhất \(6.000\) thao tác tiếp theo trước khi vùng mới đầy. Cần chuyển tối thiểu bao nhiêu phần tử sau mỗi thao tác để chắc chắn hoàn tất đúng hạn?

**Gợi ý:** Chia tổng số phần tử cần chuyển cho số thao tác khả dụng và làm tròn lên.

### Bài 2. Mảng tăng dần

Mảng động có dung lượng \(m=64\), đang đầy. Cấu trúc tạo mảng mới có dung lượng 128 và sao chép một phần tử sau mỗi lần append. Sau bao nhiêu lần append thì chuyển xong? Khi đó mảng mới có bao nhiêu phần tử?

**Gợi ý:** Mỗi lần append vừa chuyển một phần tử cũ, vừa thêm một phần tử mới.

### Bài 3. Cập nhật trong khi chuyển

Trong mảng đang chuyển, phần tử ở chỉ số 20 chưa được sao chép, còn phần tử ở chỉ số 5 đã được sao chép. Nếu ứng dụng cập nhật cả hai vị trí, cần ghi vào mảng nào để lần đọc sau luôn trả về giá trị mới nhất?

**Gợi ý:** Dùng con trỏ tiến độ để phân biệt vùng đã chuyển và chưa chuyển.

### Bài 4. Tái băm bảng băm

Một bucket có 500 khóa do va chạm. Nếu mỗi thao tác chỉ chuyển một bucket hoàn chỉnh, cận xấu nhất của bước chuyển có thể là bao nhiêu? Hãy đề xuất cách chia nhỏ hơn.

**Gợi ý:** Theo dõi vị trí trong bucket và chuyển tối đa một số nút hoặc ô cố định sau mỗi thao tác.

### Bài 5. Giới hạn của khử khấu hao

Một lần xây dựng lại cần \(W(n)=\Theta(n)\) công việc, nhưng hệ thống chỉ có \(D(n)=\Theta(\log n)\) thao tác trước deadline. Ngân sách công việc mỗi thao tác phải có bậc bao nhiêu? Nếu yêu cầu mỗi thao tác chỉ làm \(O(1)\) việc, cần thay đổi giả định hoặc thiết kế nào?

**Gợi ý:** Xét tỷ số \(W(n)/D(n)\), rồi xem có thể kéo dài deadline, giảm công việc hoặc thay đổi cấu trúc truy cập trong giai đoạn chuyển hay không.

## 18. Kết luận

Khử khấu hao chia một công việc lớn thành các phần có giới hạn, thực hiện dần qua những thao tác thông thường. Để có bảo đảm xấu nhất cho từng thao tác, thiết kế phải xác định ngân sách công việc, deadline hoàn tất, trạng thái tiến độ và cách truy vấn/cập nhật đúng trong suốt giai đoạn chuyển tiếp.

Mảng động có thể sao chép một phần tử cũ sau mỗi lần thêm, hoàn tất việc chuyển trước khi mảng mới đầy. Bảng băm có thể tái băm tăng dần bằng cách chuyển số lượng mục bị chặn và tra cứu ở cả hai bảng trong thời gian chuyển. Các kỹ thuật này giảm đỉnh độ trễ nhưng cần thêm bộ nhớ, logic định tuyến và chứng minh tính nhất quán. Khi đánh giá, hãy tách chi phí công việc nền, thao tác chính, truy cập kép, cấp phát và bộ nhớ tạm thời để xác định bảo đảm thực sự của hệ thống.
