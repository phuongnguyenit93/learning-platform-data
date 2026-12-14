# Vì sao không thể kiểm thử vét cạn mọi tổ hợp trong đa số hệ thống

> **Chương: Nguyên tắc kiểm thử** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Kiểm thử phần mềm giúp phát hiện khiếm khuyết và thu thập bằng chứng về chất lượng, nhưng phần lớn sản phẩm có quá nhiều dữ liệu, trạng thái và đường thực thi để thử hết mọi khả năng. Vì vậy, người kiểm thử cần biết **vì sao kiểm thử vét cạn thường không khả thi**, chọn trường hợp thử **theo yêu cầu và rủi ro**, thiết kế dữ liệu biên, kết hợp kiểm thử thủ công và tự động, rồi báo cáo trung thực những gì đã và chưa được kiểm chứng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **kiểm thử vét cạn (exhaustive testing)** và phân biệt nó với “chạy nhiều test”, “test toàn bộ yêu cầu” hay “đạt 100% code coverage”.
2. Tính số tổ hợp từ nhiều yếu tố đầu vào, giải thích **bùng nổ tổ hợp (combinatorial explosion)** và nhận ra sự phức tạp do trình tự, trạng thái, thời gian, tương tranh và môi trường.
3. Trình bày được vì sao một tập test có thể **pass 100%** mà vẫn bỏ sót defect, và vì sao phát hiện được lỗi không đồng nghĩa chứng minh phần mềm không còn lỗi.
4. Chọn test có căn cứ với **phân vùng tương đương, phân tích giá trị biên, bảng quyết định, bao phủ tổ hợp cặp (pairwise), kiểm thử trạng thái và kiểm thử theo rủi ro**.
5. Giải thích giới hạn của các chỉ số coverage và đưa ra báo cáo phạm vi kiểm thử, bằng chứng, rủi ro còn lại cho một bản bàn giao cụ thể.

## 2. Kiểm thử vét cạn là gì?

**Kiểm thử vét cạn** là ý tưởng thực thi và đánh giá **mọi khả năng thuộc phạm vi đã xác định**. “Mọi khả năng” phải được làm rõ: mọi giá trị đầu vào, mọi tổ hợp cấu hình, mọi chuỗi thao tác, mọi trạng thái, hay mọi thứ tự thực thi? Các phạm vi này có kích thước và khả năng kiểm chứng rất khác nhau.

Chẳng hạn, một hàm thuần túy nhận hai giá trị Boolean chỉ có `2 × 2 = 4` cặp đầu vào. Nếu điều kiện và môi trường được cố định, thử cả bốn cặp là thực tế. Nhưng một chức năng thanh toán phụ thuộc hàng hóa, giảm giá, tồn kho, tài khoản, thiết bị, mạng và nhiều dịch vụ khác có thể tạo ra hàng nghìn hoặc hàng triệu tình huống.

**Nguyên tắc quan trọng:** *Kiểm thử vét cạn là không khả thi trong đa số hệ thống thực tế, trừ một số thành phần hoặc miền đầu vào đủ nhỏ*. Do đó, cần dùng phương pháp thiết kế kiểm thử, phân tích rủi ro và ưu tiên, thay vì giả định rằng chỉ cần tiếp tục tăng số lượng test là sẽ thử được tất cả.

| Khái niệm | Thực chất | Điều không nên suy ra |
| --- | --- | --- |
| **Vét cạn một miền hữu hạn nhỏ** | Chạy mọi tổ hợp đã xác định trong miền nhỏ đó | Chứng minh mọi lớp tích hợp, cấu hình khác và môi trường sản xuất đều đúng |
| **Nhiều test case** | Có số lượng trường hợp thử lớn | Tự động có chất lượng hoặc độ bao phủ rủi ro tốt |
| **100% requirement coverage** | Các yêu cầu trong phạm vi có liên kết với test hoặc bằng chứng kiểm chứng theo quy ước đo | Mọi biến thể và tình huống ẩn trong mỗi yêu cầu đều được thử |
| **100% statement/branch coverage** | Mọi câu lệnh/nhánh theo cách đo của công cụ đã được thực thi | Mọi giá trị biên, tổ hợp dữ liệu, thứ tự thao tác và kết quả nghiệp vụ đều được kiểm tra |
| **100% test pass** | Tất cả test **đã được chạy** trong tập báo cáo đều đạt | Không có defect ở nơi chưa được thử, hoặc test oracle luôn đúng |

### 2.1. Từ “test tất cả” đến “tất cả cái gì?”

Với một API `POST /checkout`, “mọi trường hợp” có thể bao gồm:

- **Đầu vào:** số lượng hàng, tổng tiền, mã giảm giá, địa chỉ, phương thức thanh toán, dữ liệu không hợp lệ.
- **Trạng thái trước đó:** giỏ trống, phiên đăng nhập hết hạn, mã đã dùng, hàng vừa hết, thanh toán đang xử lý.
- **Thứ tự thao tác:** thêm hàng → áp mã → thanh toán; áp mã → xóa hàng → thanh toán; bấm xác nhận hai lần.
- **Tổ hợp môi trường:** trình duyệt/ứng dụng, thiết bị, cấu hình tính phí, phiên bản dịch vụ, trạng thái cache.
- **Thời gian và tương tranh:** nhiều khách đặt món hàng cuối, callback thanh toán đến trễ hoặc đến hai lần.
- **Kết quả quan sát:** giao diện, phản hồi API, đơn trong cơ sở dữ liệu, khoản tiền được ghi nhận, thông báo gửi đi.

Khi phạm vi “mọi” được mở rộng, số tình huống tăng rất nhanh; nhiều trường hợp còn phụ thuộc vào dữ liệu chưa biết trước hoặc một lịch thực thi khó tái tạo.

## 3. Bùng nổ tổ hợp: chỉ vài chiều đã tạo ra hàng nghìn trường hợp

Giả sử nhóm phát triển một ứng dụng mua hàng và liệt kê tám yếu tố kiểm thử:

| Yếu tố | Các mức giá trị được chọn để mô hình hóa | Số mức |
| --- | --- | ---: |
| Trạng thái khách hàng | Khách vãng lai, đã đăng nhập, phiên hết hạn | 3 |
| Giỏ hàng trước giảm giá | Trống, dưới ngưỡng miễn phí vận chuyển, bằng ngưỡng, trên ngưỡng | 4 |
| Mã giảm giá | Không dùng, hợp lệ, hết hạn, không hợp lệ | 4 |
| Tồn kho | Đủ, không đủ, thay đổi trong lúc đặt | 3 |
| Thanh toán | Thẻ, chuyển khoản, thanh toán khi nhận hàng | 3 |
| Cách nhận hàng | Giao tiêu chuẩn, giao nhanh, nhận tại điểm lấy hàng | 3 |
| Mạng | Ổn định, chậm, gián đoạn | 3 |
| Nền tảng | Trình duyệt desktop, trình duyệt mobile, ứng dụng di động | 3 |

Nếu giả sử **mỗi mức của một yếu tố có thể kết hợp với mọi mức của yếu tố khác**, số cấu hình lý thuyết là:

\[
N = \prod_{i=1}^{8} n_i = 3\times4\times4\times3\times3\times3\times3\times3 = 11\,664.
\]

Chỉ riêng mô hình **tám yếu tố** đã có **11.664 tổ hợp**. Nếu mỗi tổ hợp mất trung bình 5 phút để chuẩn bị, thực hiện, xác minh và ghi bằng chứng, tổng thời gian tuần tự giả định:

\[
11\,664\times5 = 58\,320\ \text{phút} = 972\ \text{giờ}
\]

Tương đương khoảng **121,5 ngày làm việc 8 giờ**, trong giả định mọi phép thử đều có cùng chi phí, không phải sửa test, điều tra lỗi hay bảo trì môi trường. Đây là một **ví dụ tính toán để thấy quy mô**, không phải dự báo thời gian của dự án thật.

Một số tổ hợp trong bảng có thể không phù hợp nghiệp vụ, ví dụ nhận tại điểm lấy hàng nhưng lại kiểm tra phí giao hàng tận nhà. Cần nêu **ràng buộc hợp lệ** để không tạo test vô nghĩa. Tuy nhiên, các trường hợp bị từ chối vì đầu vào hoặc trạng thái không hợp lệ vẫn có thể cần test riêng, với kết quả kỳ vọng là **từ chối đúng và an toàn**, không nên tự động xóa hết chúng.

### 3.1. Tăng thêm một yếu tố làm số lượng nhân lên

Nếu giữ nguyên 11.664 tổ hợp và thêm một yếu tố có hai mức, số tổ hợp trở thành `23.328`. Thêm một yếu tố năm mức thì `58.320`. Mỗi yếu tố mới nhân quy mô bởi số mức của nó.

Ví dụ đối với các yếu tố nhị phân:

| Số yếu tố, mỗi yếu tố có 2 mức | Số tổ hợp `2^n` |
| ---: | ---: |
| 5 | 32 |
| 10 | 1.024 |
| 15 | 32.768 |
| 20 | 1.048.576 |
| 30 | 1.073.741.824 |

Mô hình này mới nói đến **tổ hợp của một lần thử**; nó chưa tính chuỗi thao tác, dữ liệu chi tiết bên trong mỗi mức hay biến động của môi trường. Chọn “giỏ hàng trên ngưỡng” làm một mức không có nghĩa tất cả giỏ trên ngưỡng đều tương đương: số mặt hàng, tiền sau giảm giá, làm tròn, thuế và điều kiện áp mã còn có thể thay đổi kết quả.

### 3.2. Tính số tổ hợp với một đoạn mã nhỏ

Python có thể giúp đếm một mô hình hữu hạn mà không cần tạo từng test case:

```python
from math import prod

dimensions = {
    "customer": 3,
    "cart": 4,
    "voucher": 4,
    "inventory": 3,
    "payment": 3,
    "fulfillment": 3,
    "network": 3,
    "platform": 3,
}

total_combinations = prod(dimensions.values())
print(total_combinations)  # 11664
```

Đây là **phép đếm trên mô hình giá trị đã chọn**, không phải toàn bộ đầu vào có thể có của hệ thống. Nếu mỗi khách có thể nhập một chuỗi tên hay địa chỉ dài tùy ý, không thể thay một tập giá trị rộng như vậy bằng vài con số rồi gọi kết quả là “tất cả khả năng thực tế”.

## 4. Những dạng phức tạp mà phép nhân đơn giản chưa tính tới

Bùng nổ tổ hợp chỉ là một phần của vấn đề. Trong hệ thống thực, kiểm thử đầy đủ còn phải đối diện với **thứ tự, trạng thái, dữ liệu lớn và hành vi không xác định hoàn toàn**.

### 4.1. Trình tự thao tác làm xuất hiện đường đi mới

Giả sử người dùng có bốn hành động khác nhau: thêm sản phẩm, áp mã giảm giá, thay đổi địa chỉ, xác nhận đơn. Nếu giả định cả bốn đều được thực hiện **mỗi hành động đúng một lần và mọi thứ tự đều hợp lệ**, có `4! = 24` hoán vị. Với bảy hành động sẽ là `7! = 5.040` hoán vị.

Trong sản phẩm thật, một hành động có thể được thực hiện **nhiều lần**, bị bỏ qua hoặc bị ngắt giữa chừng. Ví dụ:

1. Thêm hàng → áp mã giảm giá → xóa một mặt hàng → xác nhận.
2. Áp mã giảm giá → đăng xuất → đăng nhập lại → xác nhận.
3. Nhấn “Thanh toán” hai lần sau khi mạng mất kết nối.
4. Mở hai tab, thay đổi giỏ ở tab A rồi xác nhận ở tab B.

Mỗi trình tự có thể đưa hệ thống đến trạng thái khác nhau. Con số giai thừa chỉ là minh họa cho một phạm vi rất hẹp; số chuỗi khi cho phép lặp có thể tiếp tục tăng theo độ dài, không thể được đại diện bằng một danh sách ngắn.

### 4.2. Trạng thái ẩn và lịch sử thao tác

Hai request API có **cùng nội dung** chưa chắc có kết quả giống nhau nếu trạng thái máy chủ khác:

- Mã giảm giá đã được dùng một lần.
- Giá sản phẩm hoặc tồn kho thay đổi sau khi người dùng mở trang.
- Đơn cũ đang ở trạng thái chờ thanh toán.
- Phiên truy cập đã hết hạn.
- Cache chưa đồng bộ với cơ sở dữ liệu.
- Một giao dịch trước đó đã gửi thông báo nhưng chưa đánh dấu hoàn tất.

Do đó, test cần nêu **tiền điều kiện**, cách thiết lập trạng thái, đầu vào, bước thực hiện và **hậu điều kiện**. Chỉ lặp lại JSON của request không bảo đảm đang lặp đúng cùng một test.

### 4.3. Thời gian, tương tranh và phụ thuộc bên ngoài

Một defect về cập nhật tồn kho chỉ có thể xuất hiện nếu hai yêu cầu cùng đọc “còn 1 sản phẩm” trước khi cả hai ghi đơn. Thứ tự luồng xử lý, khóa cơ sở dữ liệu, mạng và thời gian phản hồi quyết định failure có xuất hiện trong lần chạy cụ thể hay không.

Tương tự, callback của cổng thanh toán có thể đến sau thông báo timeout, đến trùng hoặc đảo thứ tự. Tình huống đó khác hẳn “thanh toán thành công một lần trong điều kiện mạng tốt”.

**Kết luận thực hành:** không thể chỉ đếm số trường nhập trên màn hình. Cần mô hình hóa **trạng thái, sự kiện, lịch chạy và hậu điều kiện** của các phần quan trọng.

### 4.4. Thậm chí test rất nhiều vẫn cần một oracle đáng tin cậy

**Test oracle** là tiêu chuẩn/cơ chế cho biết kết quả mong đợi để so sánh với kết quả thực tế. Khi số test tăng, vấn đề không chỉ là thực thi mà còn là **biết câu trả lời nào đúng**.

Ví dụ, API thanh toán trả HTTP 200. Test chỉ kiểm tra mã trạng thái thì có thể pass, trong khi tiền bị trừ hai lần hoặc tạo hai đơn. Một oracle đúng cần xác minh số giao dịch được ghi nhận, tính duy nhất của đơn, phản hồi cho người dùng và các tác động phụ liên quan.

Đối với hệ thống gợi ý, nội dung tạo sinh hoặc tính toán phức tạp, có những kết quả không có một đáp án tuyệt đối duy nhất. Khi đó có thể kiểm tra **bất biến, quan hệ biến hình, chuẩn chất lượng, thuộc tính thống kê hoặc đánh giá của người có chuyên môn**, nhưng vẫn phải nói rõ phạm vi kết luận.

## 5. Tại sao không thể suy ra “không còn lỗi” từ một tập test xanh?

Một tập kiểm thử hữu hạn chỉ cung cấp bằng chứng về **các trường hợp, điều kiện và kết quả đã được quan sát**.

```mermaid
flowchart TD
    A["Không gian tình huống có thể xảy ra"] --> B["Chọn tập test hữu hạn"]
    B --> C["Thiết lập dữ liệu, môi trường, phiên bản"]
    C --> D["Thực thi & đối chiếu oracle"]
    D --> E{"Kết quả?"}
    E -->|"Fail"| F["Điều tra failure/defect và phạm vi ảnh hưởng"]
    E -->|"Pass"| G["Có bằng chứng cho những tình huống đã thử"]
    G --> H["Rủi ro ở tổ hợp, trạng thái hoặc môi trường chưa thử vẫn tồn tại"]
    F --> I["Sửa, cập nhật test và chạy hồi quy"]
    I --> C
```

Điều này liên hệ với một nguyên tắc kiểm thử nền tảng khác: **testing có thể cho thấy sự hiện diện của defect, nhưng không chứng minh tuyệt đối sự vắng mặt của tất cả defect**. Khi phát hiện một failure, ta có chứng cứ hữu ích rằng có vấn đề cần điều tra. Khi không phát hiện failure, kết luận hợp lý hơn là “**chưa quan sát thấy vấn đề trong phạm vi và điều kiện đã thử**”.

Phải phân biệt các nguồn chưa chắc chắn:

| Hiện tượng | Vì sao kết quả test có thể đánh lạc hướng? |
| --- | --- |
| Không kiểm tra đúng điều kiện kích hoạt | Defect ở ngưỡng chính xác hoặc tổ hợp hiếm không bộc lộ |
| Đã đi qua mã lỗi nhưng dữ liệu không gây sai khác | Coverage tăng nhưng hành vi lỗi chưa xuất hiện |
| Failure xảy ra nhưng assertion quá yếu | Test pass dù dữ liệu lưu hoặc tác động phụ sai |
| Test chạy ở cấu hình khác bản bàn giao | Bằng chứng không phản ánh artifact sẽ phát hành |
| Đặc tả chưa mô tả đúng nhu cầu người dùng | Hệ thống có thể đáp ứng mọi test theo đặc tả nhưng vẫn không hữu ích |
| Lỗi chỉ phát sinh sau thời gian dài | Một test ngắn không đại diện cho hết hạn, rò rỉ tài nguyên hoặc tích lũy trạng thái |

**Không thể vét cạn** không đồng nghĩa kiểm thử là vô ích. Ngược lại, giới hạn này khiến việc **chọn đúng trường hợp** quan trọng hơn việc đếm số lượng test.

## 6. Ví dụ xuyên suốt: đặt hàng và phí giao hàng

Xét một hệ thống thương mại điện tử giả định. Các quy tắc được đặt ra chỉ để minh họa kỹ thuật chọn test:

> **REQ-CHECKOUT-01:** Với đơn đủ điều kiện giao tiêu chuẩn nội địa, phí giao hàng bằng 0 VND nếu tổng tiền hàng **sau giảm giá hợp lệ** từ **500.000 VND trở lên**; nếu thấp hơn là 30.000 VND.
>
> **REQ-CHECKOUT-02:** Không được xác nhận đơn nếu giỏ trống hoặc tồn kho không đủ tại thời điểm xác nhận.
>
> **REQ-CHECKOUT-03:** Khi người mua gửi lại cùng một yêu cầu đặt hàng do timeout với **cùng khóa idempotency hợp lệ**, hệ thống không được tạo thêm đơn trùng hoặc yêu cầu thanh toán trùng cho cùng giao dịch logic.
>
> **REQ-CHECKOUT-04:** Khi phiên đăng nhập bắt buộc đã hết hạn, hệ thống không được hoàn tất đặt hàng trái phép hoặc tạo tác động thanh toán ngoài ý muốn; cần hướng dẫn tái xác thực.

Các yêu cầu trên là **giả định của bài tập**, không mặc định đúng với chính sách của một cửa hàng cụ thể. Các hình thức giao hàng khác và chính sách dành cho khách vãng lai cần có đặc tả riêng.

### 6.1. Nếu chỉ chạy đường đi thuận lợi, điều gì bị bỏ sót?

Một kịch bản thuận lợi là: khách đã đăng nhập, giỏ 700.000 VND, không có giảm giá, hàng còn đủ, giao tiêu chuẩn, thanh toán một lần, mạng ổn định. Test này có thể pass dù tồn tại tất cả các defect sau:

- Điều kiện miễn phí giao hàng dùng `> 500_000` thay vì `>= 500_000`.
- Hệ thống tính phí theo tổng **trước giảm giá**, sai khi mã giảm giá kéo tổng xuống dưới ngưỡng.
- Trường hợp giỏ trống vẫn tạo đơn tổng tiền 0 VND.
- Một callback thanh toán đến hai lần tạo hai đơn.
- Khi hết hàng đúng lúc xác nhận, hệ thống vẫn giữ đơn ở trạng thái xác nhận.
- Phiên đăng nhập hết hạn vẫn tiếp tục xử lý thao tác không được phép.

Chạy lại kịch bản thuận lợi thêm 100 lần chưa chắc làm lộ các lỗi này, vì nó vẫn chỉ đi qua một phần hẹp của không gian tình huống.

### 6.2. Phân vùng tương đương: chọn đại diện có lý do

**Phân vùng tương đương (equivalence partitioning)** nhóm các giá trị mà, theo hiểu biết về yêu cầu và xử lý hệ thống, ta **kỳ vọng** chúng dẫn tới cùng loại hành vi. Thay vì thử mọi số nguyên VND, với REQ-CHECKOUT-01 có thể phân các giá trị **sau giảm giá** thành:

1. Nhỏ hơn 0: **không hợp lệ** nếu chính sách không cho tổng âm.
2. Từ 0 đến 499.999 VND: phí 30.000 VND, với điều kiện giỏ có sản phẩm và đơn được phép đặt.
3. Từ 500.000 VND trở lên: phí 0 VND, trong phạm vi đơn đủ điều kiện.

Các phân vùng là **giả thuyết để chọn test**, không phải bằng chứng rằng mọi giá trị trong cùng phân vùng luôn xử lý giống hệt. Chẳng hạn, trong nhóm từ 500.000 VND trở lên vẫn có thể phát sinh lỗi tràn số ở giá trị rất lớn hoặc lỗi do loại giảm giá.

### 6.3. Phân tích giá trị biên: kiểm tra nơi điều kiện đổi kết quả

Với ngưỡng 500.000 VND, nên ưu tiên các giá trị **499.999**, **500.000** và **500.001**. Thêm trường hợp tiền trước giảm giá khác tiền sau giảm giá để phát hiện sai công thức.

| Test ID | Tổng trước giảm (VND) | Giảm giá hợp lệ (VND) | Tổng sau giảm (VND) | Phí mong đợi | Rủi ro nhắm tới |
| --- | ---: | ---: | ---: | ---: | --- |
| TC-FEE-01 | 499.999 | 0 | 499.999 | 30.000 | Ngay dưới ngưỡng |
| TC-FEE-02 | 500.000 | 0 | 500.000 | 0 | Chính xác tại ngưỡng |
| TC-FEE-03 | 500.001 | 0 | 500.001 | 0 | Ngay trên ngưỡng |
| TC-FEE-04 | 520.000 | 20.000 | 500.000 | 0 | Sau giảm bằng ngưỡng |
| TC-FEE-05 | 520.000 | 20.001 | 499.999 | 30.000 | Giảm giá làm tụt xuống dưới |
| TC-FEE-06 | 100.000 | 100.001 | Không hợp lệ | Từ chối dữ liệu | Giảm giá lớn hơn giá hàng |

**TC-FEE-05** có thể phát hiện lỗi dùng tổng trước giảm giá thay vì tổng sau giảm, còn **TC-FEE-02** có thể phát hiện lỗi dùng toán tử `>` thay cho `>=`. Hai test có mục tiêu cụ thể hơn nhiều so với việc chọn ngẫu nhiên thêm hàng chục tổng tiền lớn.

Đối với các giá trị âm hoặc kiểu dữ liệu sai, cách từ chối và mã lỗi phải được quy định trong hợp đồng API. Không nên tùy tiện tự coi một exception nào đó là hành vi đúng nếu yêu cầu chưa nêu rõ.

### 6.4. Một ví dụ test tự động theo bảng dữ liệu

Giả sử mã lõi tính phí nhận hai số nguyên VND đã được xác thực:

```python
# shipping.py
def shipping_fee(subtotal_vnd: int, discount_vnd: int) -> int:
    if type(subtotal_vnd) is not int or type(discount_vnd) is not int:
        raise TypeError("Số tiền phải là số nguyên VND")
    if subtotal_vnd < 0 or not (0 <= discount_vnd <= subtotal_vnd):
        raise ValueError("Giá trị tiền không hợp lệ")

    amount_after_discount = subtotal_vnd - discount_vnd
    return 0 if amount_after_discount >= 500_000 else 30_000
```

Một bộ unit test gọn, lặp lại được:

```python
# test_shipping.py
import pytest
from shipping import shipping_fee


@pytest.mark.parametrize(
    ("subtotal", "discount", "expected"),
    [
        (499_999, 0, 30_000),     # TC-FEE-01
        (500_000, 0, 0),          # TC-FEE-02
        (500_001, 0, 0),          # TC-FEE-03
        (520_000, 20_000, 0),     # TC-FEE-04
        (520_000, 20_001, 30_000),# TC-FEE-05
    ],
)
def test_shipping_fee_boundaries(subtotal, discount, expected):
    assert shipping_fee(subtotal, discount) == expected


def test_discount_cannot_exceed_subtotal():
    with pytest.raises(ValueError):
        shipping_fee(100_000, 100_001)
```

Ví dụ code thể hiện cách thiết kế test, **không phải một biên bản đã chạy test trên hệ thống thật**. Ở cấp tích hợp còn phải kiểm tra phí trên API, giao diện và đơn đã lưu đều sử dụng cùng dữ liệu/chính sách; unit test của phép tính chưa xác minh được sự phối hợp ấy.

## 7. Bảng quyết định: kiểm thử tổ hợp có ảnh hưởng tới quy tắc

Các điều kiện nghiệp vụ thường không độc lập. Để tránh quên một tương tác quan trọng, có thể dùng **bảng quyết định (decision table)**: xác định điều kiện, kết hợp có ý nghĩa, và hành động mong đợi. Chẳng hạn, trong một luồng xác nhận đơn đã được xác thực:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 | R5 |
| --- | :---: | :---: | :---: | :---: | :---: |
| Giỏ có ít nhất một mặt hàng? | Không | Có | Có | Có | Có |
| Tồn kho đủ tại lúc xác nhận? | — | Không | Có | Có | Có |
| Mã giảm giá hợp lệ và được áp dụng? | — | — | Không | Có | Có |
| Tổng **sau giảm hợp lệ** đạt 500.000 VND? | — | — | Không | Không | Có |
| **Hành vi chính** | Từ chối giỏ trống | Từ chối hết hàng | Phí 30.000 VND | Phí 30.000 VND | Phí 0 VND |

Dấu “—” nghĩa là điều kiện ấy **không cần xét để quyết định hành vi đang mô tả** theo quy tắc ưu tiên đã giả định, không phải giá trị dữ liệu thực tế bị bỏ trống. R3 minh họa khi không áp dụng mã giảm giá thì vẫn cần tính tổng sau giảm theo quy định. Bảng này **chưa liệt kê mọi cách lỗi mã giảm giá được thông báo**, và không thay thế test cho thanh toán, phân quyền hay dữ liệu không hợp lệ.

Hai câu hỏi quan trọng khi thiết kế bảng:

1. **Mọi tổ hợp trong bảng có thể xảy ra không?** Ví dụ, nếu giỏ trống thì “hàng còn đủ” có thể không mang ý nghĩa vận hành. Cần đặt ràng buộc và kết quả từ chối rõ ràng.
2. **Có thiếu một quy tắc tác động lớn không?** Ví dụ mã hợp lệ ban đầu nhưng **hết hạn ngay trước khi xác nhận**, hoặc tồn kho đủ khi mở giỏ nhưng hết khi ghi đơn. Các sự kiện này cần test riêng theo trạng thái/thời gian.

Đây là cách giảm số test bằng cách chọn **tổ hợp nghiệp vụ có ý nghĩa**, đồng thời vẫn giữ kiểm thử ngoại lệ.

## 8. Kiểm thử tổ hợp cặp (pairwise): giảm số test nhưng có giới hạn

Một cách chọn dữ liệu khác là **pairwise testing**. Mục tiêu của một bộ test pairwise là: với **mỗi cặp yếu tố**, mỗi cặp giá trị **hợp lệ và nằm trong phạm vi xét** của hai yếu tố đó xuất hiện cùng nhau trong **ít nhất một** test.

Pairwise không đòi thử mọi tổ hợp của **ba, bốn hoặc nhiều hơn** yếu tố. Giả thuyết thực dụng là nhiều lỗi tương tác có thể bị kích hoạt bởi một hoặc hai yếu tố; nhưng **không có bảo đảm** mọi defect chỉ phụ thuộc tối đa hai yếu tố.

### 8.1. Ví dụ nhỏ: 27 tổ hợp rút xuống 9 test

Giả sử ta kiểm tra ba yếu tố độc lập, mỗi yếu tố có ba mức:

- **Trình duyệt:** Chrome, Firefox, Edge.
- **Vai trò:** khách, thành viên, quản trị viên.
- **Mạng:** ổn định, chậm, ngoại tuyến.

Kiểm thử mọi tổ hợp: `3 × 3 × 3 = 27` trường hợp. Một bộ chín trường hợp sau có thể bao phủ **tất cả cặp mức** giữa từng hai yếu tố:

| Test | Trình duyệt | Vai trò | Mạng |
| --- | --- | --- | --- |
| P-01 | Chrome | Khách | Ổn định |
| P-02 | Chrome | Thành viên | Chậm |
| P-03 | Chrome | Quản trị viên | Ngoại tuyến |
| P-04 | Firefox | Khách | Chậm |
| P-05 | Firefox | Thành viên | Ngoại tuyến |
| P-06 | Firefox | Quản trị viên | Ổn định |
| P-07 | Edge | Khách | Ngoại tuyến |
| P-08 | Edge | Thành viên | Ổn định |
| P-09 | Edge | Quản trị viên | Chậm |

Kiểm tra bằng mắt:

- Mọi cặp **trình duyệt–vai trò** xuất hiện đúng một lần.
- Mọi cặp **trình duyệt–mạng** xuất hiện đúng một lần.
- Mọi cặp **vai trò–mạng** cũng xuất hiện đúng một lần.

Ta đã đi từ **27 xuống 9** test trong mô hình giả định này, giảm hai phần ba số test mà vẫn giữ bao phủ cặp. Tuy nhiên, tổ hợp **Chrome + Thành viên + Ngoại tuyến** **không có** trong bảng. Nếu defect chỉ xuất hiện khi **cả ba** điều kiện đồng thời đúng, bộ pairwise trên có thể bỏ sót.

**Chú ý:** Một số tổ hợp thực tế có thể bị cấm hoặc không có ý nghĩa. Ví dụ ứng dụng dành riêng cho quản trị viên không thể “ngoại tuyến nhưng vẫn đồng bộ đơn mới”. Bộ sinh pairwise phải được cung cấp ràng buộc; giá trị bị cấm có thể cần test với kỳ vọng từ chối, tùy yêu cầu.

### 8.2. Pairwise không tương đương bảo đảm chất lượng

Không nên hiểu “đã có pairwise” là:

- Mọi **tổ hợp ba chiều** đều đã được kiểm tra.
- Mọi **đường đi** của chương trình đã chạy.
- Các **giá trị biên** của một yếu tố đã được chọn đúng.
- Mọi **trạng thái lịch sử** và lỗi đồng thời đã được tái hiện.
- Test đã có **oracle** phát hiện dữ liệu sai.
- Số test ít đồng nghĩa có thể bỏ các test rủi ro cao.

Khi có tương tác đặc biệt quan trọng, hãy **bổ sung trực tiếp** kịch bản đó hoặc nâng độ mạnh tổ hợp (*t-wise coverage* cho ba yếu tố trở lên), nhưng chi phí cũng tăng. Ví dụ với thanh toán, tổ hợp **mạng gián đoạn + callback lặp + cùng idempotency key** cần được kiểm chứng riêng ngay cả khi đã có một bộ pairwise khác.

## 9. Kiểm thử trạng thái và chuỗi thao tác

Phân vùng, giá trị biên và pairwise thường tập trung vào **đầu vào/tổ hợp tại một thời điểm**. Với các nghiệp vụ có trạng thái, cần kiểm thử **chuyển trạng thái (state transition testing)**.

Ví dụ vòng đời thanh toán giả định:

```mermaid
stateDiagram-v2
    [*] --> Draft: Tạo yêu cầu
    Draft --> Pending: Gửi yêu cầu thanh toán
    Pending --> Paid: Xác nhận thành công
    Pending --> Failed: Bị từ chối
    Pending --> Pending: Nhận lại callback / retry hợp lệ
    Failed --> Pending: Thử lại theo chính sách
    Paid --> Paid: Callback trùng, không ghi thêm giao dịch
```

Mô hình trên chỉ minh họa một số trạng thái; một sản phẩm thật có thể còn hủy, hoàn tiền, chờ đối soát và trạng thái trung gian khác.

Thiết kế test không chỉ dựa vào “đầu vào là gì?” mà còn hỏi:

- **Trạng thái xuất phát là gì?** Draft, Pending, Paid hay Failed?
- **Sự kiện nào xảy ra?** Yêu cầu lần đầu, callback, retry, timeout, hủy?
- **Chuyển trạng thái nào được cho phép hoặc bị cấm?**
- **Hậu điều kiện nào bất biến?** Ví dụ cùng một yêu cầu thanh toán logic không tạo khoản thu trùng.

| Test ID | Trạng thái trước | Sự kiện | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| TC-STATE-01 | Draft | Gửi thanh toán hợp lệ | Chuyển sang Pending và ghi nhận yêu cầu thích hợp |
| TC-STATE-02 | Pending | Callback thành công | Chuyển sang Paid, chỉ ghi một lần theo chính sách |
| TC-STATE-03 | Paid | Callback thành công trùng | Không tạo đơn hoặc khoản thanh toán trùng |
| TC-STATE-04 | Pending | Timeout ở phía người dùng rồi retry cùng khóa hợp lệ | Giữ tính idempotent, có cách tra cứu trạng thái cuối |
| TC-STATE-05 | Paid | Yêu cầu “thanh toán lại” cùng giao dịch logic | Không thu thêm tiền; phản hồi theo hợp đồng API |

Các test trên bổ sung những đường đi mà bộ test tổ hợp tĩnh khó mô tả. Khi thực thi, cần kiểm soát hoặc giả lập thứ tự callback, đồng thời đối chiếu dữ liệu ở nơi lưu giao dịch và bản ghi đơn.

## 10. Dùng rủi ro để quyết định trường hợp nào đáng thử trước

Vì tài nguyên hữu hạn, lựa chọn test nên gắn với **rủi ro chất lượng**: tác động nếu lỗi xảy ra, khả năng gặp tình huống đó và mức chưa chắc chắn về giải pháp. Đây là trọng tâm của **risk-based testing**.

Một cách minh họa đơn giản là cho điểm **tác động** và **khả năng xảy ra** trên thang 1–5, tính `điểm = tác động × khả năng`. Điểm số chỉ giúp **thảo luận và xếp thứ tự sơ bộ**, không phải xác suất thống kê hay phép đo khách quan. Các nhóm phải thống nhất tiêu chí chấm, cân nhắc phát hiện và khả năng khôi phục.

| Rủi ro giả định | Tác động (1–5) | Khả năng (1–5) | Điểm minh họa | Hoạt động kiểm thử ưu tiên |
| --- | :---: | :---: | :---: | --- |
| Xác nhận nhiều đơn hơn số lượng tồn kho khi có cạnh tranh | 5 | 4 | **20** | Integration/concurrency test, xác minh hậu điều kiện kho |
| Thanh toán hoặc tạo đơn trùng sau timeout/retry | 5 | 3 | **15** | Idempotency test, callback trùng, giả lập lỗi mạng |
| Tính sai phí tại ngưỡng sau giảm giá | 3 | 4 | **12** | Unit test biên, API test, đối chiếu đơn đã lưu |
| Mã hết hạn vẫn được áp dụng | 3 | 3 | **9** | Bảng quyết định, kiểm thử thời gian và quy tắc voucher |
| Sai khoảng cách giữa hai nút ở thiết bị ít dùng | 1 | 3 | **3** | Kiểm tra hiển thị theo mức ảnh hưởng và nhóm người dùng |

Không được coi điểm “3” là cho phép bỏ qua rủi ro tiếp cận nếu màn hình đó là lối vào duy nhất của người dùng có nhu cầu hỗ trợ. Các ràng buộc pháp lý, bảo mật, an toàn và cam kết khách hàng có thể buộc một số test là **bắt buộc**, bất kể điểm số mô hình.

### 10.1. Chọn kỹ thuật theo kiểu lỗi muốn phát hiện

| Loại rủi ro | Kỹ thuật phù hợp | Ví dụ |
| --- | --- | --- |
| Sai toán tử so sánh hoặc ngưỡng | Phân tích giá trị biên | 499.999 / 500.000 / 500.001 VND |
| Thiếu trường hợp nghiệp vụ | Bảng quyết định | Mã hợp lệ nhưng hết hàng, phiên hết hạn |
| Lỗi do tương tác giữa nhiều cấu hình | Pairwise hoặc t-wise có ràng buộc | Trình duyệt × vai trò × mạng |
| Lỗi theo thứ tự và trạng thái | Kiểm thử chuyển trạng thái | Callback trùng sau khi Paid |
| Lỗi đồng thời | Concurrency/integration test | Hai đơn cùng đặt món hàng cuối |
| Dữ liệu rộng/khó dự đoán | Property-based test, fuzzing có kiểm soát | Giá trị tiền, chuỗi đầu vào, bất biến dữ liệu |
| Rủi ro khả dụng, trải nghiệm | Thử tác vụ với người dùng đại diện | Người mua khôi phục thanh toán sau mất mạng |
| Sửa lỗi làm hỏng hành vi cũ | Regression test | Phí giao hàng vẫn đúng sau khi đổi cách áp voucher |

**Ngữ cảnh quyết định kỹ thuật:** một bài toán tính toán tài chính có thể ưu tiên chính xác số học, tính nhất quán và hồi quy; một tính năng giải trí có thể ưu tiên tương thích thiết bị và luồng sử dụng. Không có một bộ kỹ thuật duy nhất phù hợp mọi sản phẩm.

### 10.2. Phân bổ ở các cấp độ kiểm thử

- **Review / static testing:** phát hiện đặc tả mơ hồ, điều kiện thiếu, công thức sai trước khi chạy code. Đây là cách giảm số tình huống phải điều tra sau này.
- **Unit testing:** kiểm tra nhanh những công thức, ranh giới và nhánh nghiệp vụ cô lập; phù hợp tự động hóa.
- **Integration testing:** kiểm tra API, kho dữ liệu, cổng thanh toán, cache và giao dịch với phụ thuộc đại diện.
- **System / end-to-end testing:** kiểm tra luồng người dùng, cả trạng thái và hậu điều kiện xuyên nhiều thành phần.
- **Acceptance / validation:** xác nhận hệ thống giải quyết đúng nhiệm vụ và chính sách sử dụng thực tế của người dùng.

Chọn nhiều cấp độ có mục đích thường hiệu quả hơn việc chỉ nhân số lượng test ở một cấp độ. Chẳng hạn, 200 unit test tính phí không kiểm chứng được khả năng **không trừ tiền hai lần** ở cổng thanh toán.

## 11. Những kỹ thuật bổ sung để tăng sức phát hiện

Không thể vét cạn nên mỗi phép thử cần mang thêm thông tin. Các cách sau thường hỗ trợ tốt, nhưng cũng có giới hạn riêng.

### 11.1. Property-based testing: kiểm tra tính chất trên nhiều dữ liệu

Thay vì viết một kỳ vọng riêng cho mọi con số, có thể định nghĩa **bất biến**. Với chính sách phí giao tiêu chuẩn nội địa giả định:

- Với `0 <= discount <= subtotal`, phí phải thuộc tập `{0, 30000}`.
- Nếu **tổng sau giảm giá** không thay đổi, phí không được thay đổi.
- Với cùng điều kiện giao hàng, nếu tổng sau giảm tăng từ dưới ngưỡng lên bằng hoặc trên ngưỡng thì phí không được **tăng**.
- Bản ghi đơn và kết quả hiển thị phải dùng cùng mức phí khi dữ liệu đầu vào không thay đổi.

Một công cụ property-based có thể sinh nhiều dữ liệu hợp lệ để kiểm tra tính chất và rút gọn dữ liệu gây lỗi. **Tuy nhiên:** sinh nhiều mẫu không mặc nhiên bao phủ hết miền số nguyên hoặc tất cả trạng thái hệ thống. Một thuộc tính sai hoặc quá yếu vẫn có thể để lọt defect.

### 11.2. Metamorphic testing: so sánh kết quả khi biến đổi đầu vào

Khi không có oracle dễ viết cho từng trường hợp, có thể kiểm tra quan hệ giữa nhiều lần chạy. Ví dụ, nếu chính sách phí chỉ phụ thuộc tổng **sau giảm giá** và loại giao hàng, thì:

> Đơn A có tổng trước giảm 520.000 VND và giảm 20.000 VND; đơn B có tổng trước giảm 500.000 VND và không giảm. Nếu các điều kiện giao hàng khác giống nhau và cả hai hợp lệ, **phí giao hàng phải như nhau**.

Quan hệ này giúp phát hiện tính toán theo trường sai. Nhưng một hiện thực luôn trả 0 VND cũng thỏa điều kiện “hai phí bằng nhau”, nên cần **kết hợp** với các test có giá trị mong đợi cụ thể.

### 11.3. Fuzzing, mutation testing và review

- **Fuzzing:** đưa vào nhiều dữ liệu biến thể, bất thường hoặc được sinh tự động để tìm crash, parser bug, lỗi bảo mật và những hành vi không lường trước. Cần giới hạn đầu vào, quan sát hậu điều kiện và quản lý dữ liệu lỗi.
- **Mutation testing:** cố ý tạo thay đổi nhỏ trong mã (ví dụ `>=` thành `>`) để xem test có phát hiện sự thay đổi hay không. Nếu test không “giết” được biến thể có ý nghĩa, bộ assertion có thể còn yếu. Mutant không bị phát hiện không luôn đồng nghĩa có defect thực tế; một số biến thể là tương đương hoặc ngoài phạm vi.
- **Review yêu cầu, thiết kế và code:** có thể phát hiện lỗ hổng hoặc mâu thuẫn trước khi thực thi. Đọc và xem xét có mục tiêu giúp giảm số test không cần thiết, nhưng không thay thế phép chạy hệ thống.

Không có kỹ thuật nào trong số này tự chứng minh hệ thống **không có lỗi**. Giá trị đến từ việc phối hợp theo kiểu rủi ro và các nguồn bằng chứng độc lập.

## 12. Lập kế hoạch kiểm thử hữu hạn nhưng có giải thích

Một quy trình chọn test có thể áp dụng cho tính năng mới:

```mermaid
flowchart TD
    A["Hiểu yêu cầu, mục tiêu và rủi ro"] --> B["Liệt kê biến đầu vào, trạng thái, môi trường"]
    B --> C["Xác định ràng buộc hợp lệ, hậu điều kiện, oracle"]
    C --> D["Chọn phân vùng, giá trị biên và bảng quyết định"]
    D --> E["Bổ sung pairwise/t-wise, trạng thái, đồng thời khi phù hợp"]
    E --> F["Ưu tiên theo tác động, khả năng, chi phí"]
    F --> G["Thực thi trên phiên bản & môi trường đã định"]
    G --> H["Ghi kết quả, defect, coverage, giới hạn"]
    H --> I{"Rủi ro còn lại chấp nhận được?"}
    I -->|"Chưa"| J["Bổ sung test / sửa lỗi / làm rõ yêu cầu"]
    J --> C
    I -->|"Được phê duyệt"| K["Bàn giao có bằng chứng và tiếp tục theo dõi"]
```

### Bước 1 — Xác định phạm vi và yêu cầu có thể kiểm chứng

Ví dụ, thay yêu cầu mơ hồ “Hệ thống xử lý thanh toán đúng” bằng những tiêu chí như:

- Khi giao dịch đã được xác nhận và ghi nhận thành công, trạng thái đơn thể hiện đúng theo quy tắc đã thống nhất.
- Khi callback trùng cho cùng giao dịch logic, không tạo đơn hoặc tác động thu tiền trùng.
- Khi hết hàng tại thời điểm xác nhận, không hoàn tất một đơn vi phạm giới hạn tồn kho.
- Khi giao hàng tiêu chuẩn nội địa đủ điều kiện, phí được tính theo tổng sau giảm.

Các điều kiện cần được chủ sản phẩm, kỹ thuật và bộ phận liên quan làm rõ. Có yêu cầu rõ mới thiết kế được **oracle** và phân loại đúng failure.

### Bước 2 — Lập bản đồ các chiều và các ràng buộc

Nhận diện yếu tố và mức thử đại diện; đánh dấu tổ hợp:

1. **Hợp lệ và có giá trị:** ví dụ giao tiêu chuẩn nội địa + mã giảm giá hợp lệ.
2. **Không hợp lệ nhưng cần từ chối an toàn:** ví dụ giỏ trống hoặc giảm giá vượt tổng tiền.
3. **Không thể xảy ra theo thiết kế:** ví dụ hai trạng thái loại trừ nhau trong cùng một trường dữ liệu; nêu lý do thay vì đếm nhầm.
4. **Chưa được định nghĩa:** ví dụ quy tắc phí cho hình thức nhận tại điểm lấy hàng; làm rõ yêu cầu trước khi tạo oracle.

### Bước 3 — Bảo đảm các trường hợp bắt buộc

Tạo danh sách tối thiểu dựa trên nguy cơ:

- Giá trị biên và dữ liệu không hợp lệ.
- Tổ hợp nhiều điều kiện dẫn đến hành động khác nhau.
- Thay đổi trạng thái sau khi mở trang nhưng trước khi xác nhận.
- Retry/callback trùng và tính nhất quán sau lỗi mạng.
- Phân quyền, bảo vệ dữ liệu và các yêu cầu tuân thủ.
- Các hành vi đã từng phát sinh defect: **regression tests**.

Sau đó mới dùng pairwise/t-wise để bổ sung **độ rộng** của cấu hình mà vẫn kiểm soát chi phí.

### Bước 4 — Chọn mức tự động hóa và môi trường

Ưu tiên **tự động** với test ổn định, lặp lại thường xuyên, có oracle rõ (unit, API, regression). **Kiểm thử thủ công hoặc khám phá** phù hợp với các luồng mới, yêu cầu khó mô tả, tính dễ dùng và quan sát hành vi bất ngờ. Khi có nhiều phụ thuộc, dùng **integration/system tests** đúng trọng tâm để quan sát hậu điều kiện thực tế.

Dữ liệu và môi trường cần ghi:

| Thuộc tính | Ví dụ phải biết |
| --- | --- |
| Phiên bản | Commit, build, container/artifact, phiên bản API |
| Cấu hình | Ngưỡng phí, feature flag, phiên bản chính sách khuyến mãi |
| Dữ liệu trước thử | Sản phẩm, tồn kho, giỏ, mã giảm giá và lịch sử đặt hàng |
| Phụ thuộc | Cổng thanh toán test, DB, queue, cache, mô phỏng timeout |
| Thiết bị/mạng | Nền tảng, trình duyệt, độ trễ và tình trạng kết nối |
| Hậu điều kiện | Số đơn, trạng thái thanh toán, thay đổi kho, thông báo và log |

Nếu test chỉ chạy với mock cổng thanh toán, cần ghi **rủi ro chưa kiểm chứng với tích hợp thật hoặc môi trường đại diện**. Cũng không nên dùng dữ liệu thanh toán/khách hàng nhạy cảm thật tùy tiện trong test.

### Bước 5 — Theo dõi thay đổi và rủi ro chưa giải quyết

Mỗi yêu cầu quan trọng nên liên kết với:

**Requirement ID → Test ID → Môi trường/build → Kết quả → Defect liên quan → Quyết định bàn giao.**

Khi thay đổi mức phí, thêm phương thức thanh toán hoặc sửa lỗi retry, hãy đánh giá các test bị ảnh hưởng và chạy **hồi quy theo rủi ro**. Bộ test cũ có thể không còn đủ nếu mô hình trạng thái và giả định người dùng đã đổi.

## 13. Đo độ bao phủ thế nào khi không vét cạn?

Không nên gộp mọi loại coverage vào một con số. Mỗi số đo trả lời một câu hỏi khác nhau:

| Chỉ số | Cách hiểu | Giới hạn cần nói rõ |
| --- | --- | --- |
| **Requirement coverage** | Yêu cầu trong phạm vi có test/hoạt động xác minh liên kết, theo định nghĩa đo | Liên kết test không chứng minh tất cả tình huống bên trong yêu cầu đều được thử |
| **Statement coverage** | Tỷ lệ câu lệnh được thực thi theo công cụ đo | Không chứng minh điều kiện đúng ở mọi giá trị |
| **Branch coverage** | Các nhánh của quyết định được thực thi | Có thể bỏ qua giá trị biên và tương tác nhiều điều kiện |
| **Pairwise coverage** | Tỷ lệ các cặp mức hợp lệ của hai yếu tố đã xuất hiện trong bộ test | Không chứng minh tổ hợp ba yếu tố hoặc chuỗi trạng thái |
| **State/transition coverage** | Những trạng thái/chuyển trạng thái trong mô hình đã được thử | Mô hình có thể thiếu trạng thái thực tế hoặc thứ tự dài |
| **Risk coverage** | Những rủi ro trọng yếu đã có test và bằng chứng phù hợp ở mức nào | Phụ thuộc chất lượng nhận diện, đánh giá và cập nhật rủi ro |
| **Pass rate** | Tỷ lệ test đạt trong **tập đã thực thi** trên phiên bản cụ thể | Không thể hiện test chưa viết, test bị bỏ qua hoặc oracle yếu nếu không báo riêng |

**Ví dụ:** chạy 9 test theo bảng pairwise ở mục 8 và tất cả pass. Nếu các cặp cần kiểm tra đều hợp lệ và bảng đầy đủ, có thể báo **100% pairwise coverage trong mô hình 3 yếu tố đã chọn**. Không được báo “100% mọi tổ hợp trình duyệt–vai trò–mạng” vì vẫn còn 18 tổ hợp ba yếu tố chưa chạy.

Với một báo cáo **60 test pass / 65 test đã chạy**, tỷ lệ pass trong tập đã chạy là `60/65 ≈ 92,3%`. Nhưng cần nêu thêm **bao nhiêu test chưa chạy/bị bỏ qua**, những failure nằm ở rủi ro nào và test có được chạy trên đúng artifact hay không.

### 13.1. Ví dụ báo cáo kiểm thử trung thực

> **Bản build giả định:** `checkout-2026.12.14-rc1`  
> **Đã kiểm tra:** phí giao hàng ở các biên chính, mã giảm hợp lệ/không hợp lệ, giỏ trống, hết hàng, các trạng thái thanh toán cơ bản, callback lặp trong môi trường test.  
> **Kết quả giả định:** 42/44 test đạt; hai failure ở luồng retry sau timeout đang được điều tra.  
> **Phạm vi chưa kiểm chứng đầy đủ:** tính nhất quán dưới tải nhiều instance và tương tác với cổng thanh toán thật trong điều kiện mạng gián đoạn.  
> **Đánh giá rủi ro:** không thể suy ra từ số 42/44 rằng an toàn để phát hành; cần xem mức tác động của hai failure và điều kiện chấp nhận phát hành.

Các giá trị trên là **minh họa cách báo cáo**, không phải kết quả đã thực thi. Cách trình bày này cho người ra quyết định biết **bằng chứng có giá trị đến đâu** và **còn thiếu gì**.

### 13.2. Điều kiện dừng kiểm thử không phải “đã thử hết”

Trong phần lớn dự án, điều kiện dừng hợp lý được thống nhất **trước và trong quá trình kiểm thử**, dựa trên:

- Các yêu cầu và kịch bản **rủi ro cao** có đủ bằng chứng trên đúng build.
- Defect nghiêm trọng đã được sửa hoặc rủi ro còn lại được người có thẩm quyền chấp nhận.
- Tỷ lệ đạt, coverage và kiểm tra hồi quy đạt các ngưỡng được định nghĩa có căn cứ.
- Không còn thay đổi chưa kiểm chứng ở phần quan trọng của bản phát hành.
- Có tài liệu giới hạn, hướng dẫn triển khai/khôi phục và cách giám sát sau bàn giao.

**Không có một con số coverage hoặc số test “chuẩn chung” đủ để đảm bảo chất lượng mọi sản phẩm.** Một ngân hàng, thiết bị y tế, game hoặc công cụ nội bộ có điều kiện chấp nhận rủi ro khác nhau; kiểm thử theo ngữ cảnh giúp tối ưu nguồn lực mà vẫn giữ trách nhiệm chất lượng.

## 14. Khi nào việc vét cạn hoặc chứng minh hình thức là khả thi?

Nguyên tắc “không thể vét cạn” **không phải mệnh đề tuyệt đối với mọi chương trình**:

- **Miền hữu hạn rất nhỏ:** hàm nhận hai Boolean có bốn tổ hợp; nếu hành vi thuần túy và các giả định được kiểm soát, có thể thử cả bốn.
- **Bảng quy tắc nhỏ:** một bảng quyết định với số điều kiện hữu hạn, ít trạng thái, có thể thực thi hết các tổ hợp hợp lệ.
- **Mô hình trạng thái bị chặn:** có thể dùng kỹ thuật phân tích hoặc **model checking** để kiểm tra tất cả trạng thái trong **mô hình hữu hạn và giả định đã khai báo**.
- **Chứng minh hình thức / kiểm tra bất biến:** trong một số hệ thống, chứng minh được thuộc tính với giả định và mô hình toán học rõ, thay vì phải chạy mọi test cụ thể.

Nhưng ngay cả khi đã vét cạn hoặc chứng minh được **một mô hình**, vẫn cần hỏi: mô hình có phản ánh đúng yêu cầu không? Cấu hình thực tế có tuân thủ giả định không? Có lỗi tích hợp, môi trường hoặc nhu cầu người dùng nằm ngoài phạm vi không?

Điều này giải thích vì sao thuật ngữ **“không khả thi trong đa số hệ thống”** chính xác hơn cách nói “kiểm thử vét cạn luôn luôn bất khả thi”.

## 15. Bài tập vận dụng

### Bài tập 1 — Tính quy mô tổ hợp

Một màn hình đăng nhập có bốn yếu tố:

- Vai trò: 3 mức.
- Thiết bị: 4 mức.
- Tình trạng kết nối: 3 mức.
- Trạng thái tài khoản: 5 mức.

**Câu hỏi:** Có bao nhiêu tổ hợp lý thuyết nếu coi các yếu tố độc lập? Nếu thêm một yếu tố OTP có 3 trạng thái, số tổ hợp mới là bao nhiêu? Vì sao các con số đó chưa phản ánh mọi tình huống?

**Đáp án tham khảo:** `3 × 4 × 3 × 5 = 180`. Có thêm OTP ba mức: `180 × 3 = 540`. Đây mới là tập hợp giá trị tại một thời điểm, chưa tính trình tự đăng nhập, retry, thời gian hết hạn, cấu hình và các tổ hợp không hợp lệ.

### Bài tập 2 — Test nào phát hiện lỗi điều kiện ngưỡng?

Một lập trình viên nhầm toán tử `>= 500_000` thành `> 500_000` khi tính miễn phí vận chuyển. Tester chỉ chạy đơn sau giảm giá là 200.000, 400.000 và 900.000 VND.

**Câu hỏi:** Tại sao cả ba test đều có thể pass? Nên thêm test nào trước tiên?

**Đáp án tham khảo:** Các giá trị đã chọn không phân biệt được hai toán tử: dưới 500.000 đều trả tính phí, trên 500.000 đều trả miễn phí. Thêm **500.000 VND chính xác** là trường hợp ưu tiên để làm lộ sai khác; thêm 499.999 và 500.001 để kiểm tra biên xung quanh.

### Bài tập 3 — Pairwise có đủ chưa?

Bộ pairwise ở mục 8 có 9 test đều pass, nhưng một defect chỉ xuất hiện khi **Chrome + thành viên + ngoại tuyến**.

**Câu hỏi:** Tại sao pairwise bỏ sót? Phải làm gì nếu tổ hợp đó có rủi ro cao?

**Đáp án tham khảo:** Bảng pairwise bao phủ các **cặp**, không đảm bảo mọi **bộ ba**. Chỉ cần thêm một test cụ thể cho Chrome + thành viên + ngoại tuyến (nếu tổ hợp hợp lệ và có ý nghĩa), hoặc dùng chiến lược 3-wise có ràng buộc khi có nhiều rủi ro tương tác ba chiều. Test phải có oracle phù hợp, ví dụ kết quả offline không làm rò rỉ dữ liệu hoặc ghi trạng thái sai.

### Bài tập 4 — Chọn test khi chỉ đủ thời gian chạy năm trường hợp

Giả sử cần chọn **năm test đầu tiên** cho chính sách phí giao tiêu chuẩn nội địa. Các rủi ro đã biết gồm nhầm ngưỡng, tính tổng trước giảm, chấp nhận giỏ trống và lỗi hoàn tất đơn khi tồn kho hết.

**Đề xuất một tập test có giải thích:** 

1. Tổng sau giảm **499.999** → phí 30.000 VND.
2. Tổng sau giảm **500.000** → phí 0 VND.
3. Tổng trước giảm 520.000, giảm 20.001 → tổng sau giảm 499.999, phí 30.000 VND.
4. Giỏ trống → từ chối tạo đơn.
5. Giỏ có hàng nhưng tồn kho không đủ **tại thời điểm xác nhận** → từ chối và không tạo tác động thanh toán không hợp lệ.

Không nên gọi đây là “bộ test đầy đủ”. Sau khi có thời gian, thêm 500.001, các trường hợp mã hết hạn, đồng thời, retry và môi trường tích hợp theo rủi ro.

### Bài tập 5 — Diễn giải báo cáo chất lượng

Một nhóm cho biết “1.500 test tự động đạt 100%, branch coverage 95%” nhưng chưa thử callback thanh toán lặp sau timeout.

**Câu hỏi:** Có thể kết luận điều gì và chưa thể kết luận điều gì? Viết hai câu báo cáo trung thực.

**Đáp án tham khảo:** “Trong phiên bản và môi trường đã ghi nhận, 1.500 test thuộc tập kiểm thử hiện tại đều đạt, với branch coverage đo được là 95%.” “Chưa có bằng chứng đủ về tính idempotent khi callback thanh toán đến lặp sau timeout; cần kiểm thử riêng và đánh giá rủi ro thu tiền hoặc tạo đơn trùng trước khi quyết định bàn giao.”

### Bài tập 6 — Phân biệt giới hạn mô hình với lỗi thực thi

Một hệ thống chỉ có bốn cấu hình hợp lệ theo đặc tả và đội kiểm thử đã chạy hết bốn trường hợp. Trong sử dụng thật, hệ thống xảy ra lỗi khi nhiều người cập nhật cùng lúc.

**Câu hỏi:** Câu “đã kiểm thử vét cạn” đúng hay sai?

**Đáp án tham khảo:** Có thể **đúng trong phạm vi bốn cấu hình đã mô hình hóa**, nhưng **không đúng đối với toàn bộ hành vi hệ thống** nếu mô hình không tính thứ tự thao tác và tương tranh. Cần mở rộng phạm vi rủi ro, bổ sung mô hình chuyển trạng thái và hậu điều kiện đồng thời.

## 16. Checklist trước khi nói “đã kiểm thử đủ”

- [ ] Đã xác định rõ **yêu cầu, người dùng, mục tiêu và ngữ cảnh** cần kiểm chứng.
- [ ] Đã liệt kê các chiều đầu vào, dữ liệu, trạng thái, cấu hình và môi trường quan trọng.
- [ ] Đã nhận diện tổ hợp **hợp lệ, không hợp lệ cần từ chối và không thể xảy ra**.
- [ ] Đã kiểm tra các giá trị **biên**, điều kiện nghiệp vụ và tương tác có tác động lớn.
- [ ] Đã cân nhắc **pairwise/t-wise** nhưng không dựa vào nó để thay thế các tình huống rủi ro cao.
- [ ] Đã xem xét **thứ tự thao tác, callback/retry, thời gian và đồng thời** nếu tính năng liên quan.
- [ ] Mỗi test có **kết quả kỳ vọng, hậu điều kiện và oracle** phù hợp.
- [ ] Đã phối hợp **unit, integration, system, acceptance** hoặc hoạt động kiểm thử khác theo vị trí rủi ro.
- [ ] Đã ghi **phiên bản, dữ liệu, môi trường, kết quả và defect** có thể tra cứu.
- [ ] Báo cáo coverage nêu đúng **mẫu số và phạm vi đo**, không dùng một tỷ lệ để ngụ ý đã thử tất cả.
- [ ] Có danh sách **rủi ro chưa kiểm chứng** và quyết định chấp nhận/giảm thiểu của người có thẩm quyền.

---

## Ghi nhớ

**Không thể kiểm thử vét cạn mọi tổ hợp trong đa số hệ thống** vì số khả năng tăng theo tích các yếu tố, trong khi trạng thái, trình tự, thời gian, tương tranh và phụ thuộc môi trường còn mở rộng không gian đó. **Kiểm thử nhiều hoặc đạt coverage cao không đồng nghĩa không còn defect.** Cách làm hiệu quả là chọn một tập test hữu hạn **có lý do**: ưu tiên yêu cầu và rủi ro, dùng phân vùng tương đương và giá trị biên cho dữ liệu, bảng quyết định và pairwise cho tương tác, kiểm thử trạng thái cho luồng có lịch sử, bổ sung bất biến và kiểm thử tích hợp khi cần. Cuối cùng, hãy nêu chính xác **đã kiểm chứng điều gì, trên bản nào, bằng bằng chứng nào và rủi ro nào còn lại**.
