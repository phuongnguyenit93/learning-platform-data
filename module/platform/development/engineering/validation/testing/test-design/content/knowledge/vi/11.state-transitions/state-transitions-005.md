# Bao phủ trạng thái và bao phủ chuyển tiếp hợp lệ

Một đối tượng nghiệp vụ thường trải qua nhiều trạng thái trong vòng đời của nó. Đơn hàng có thể bắt đầu ở trạng thái chờ thanh toán, chuyển sang đã xác nhận, đang giao và hoàn tất; tài khoản có thể hoạt động, bị khóa hoặc được mở lại; yêu cầu hỗ trợ có thể được tiếp nhận, xử lý và đóng. Kiểm thử cần xác minh hệ thống nhận diện đúng từng trạng thái và chỉ cho phép những chuyển đổi phù hợp với quy tắc nghiệp vụ.

**Bao phủ trạng thái (state coverage)** và **bao phủ chuyển tiếp (transition coverage)** là hai tiêu chí khác nhau khi kiểm thử mô hình trạng thái. Bao phủ trạng thái đo xem các trạng thái trong mô hình đã được đi tới hay chưa. Bao phủ chuyển tiếp đo xem các chuyển tiếp được mô hình hóa đã được thực thi hay chưa. Một bộ test có thể đi qua tất cả trạng thái nhưng vẫn bỏ sót nhiều chuyển tiếp; vì vậy đạt bao phủ trạng thái không đồng nghĩa đã kiểm tra đầy đủ luồng nghiệp vụ.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, hai tiêu chí này giúp chuyển vòng đời đối tượng thành test case có tiền điều kiện, sự kiện kích hoạt, trạng thái trước và sau, cùng bằng chứng xác minh. Khi yêu cầu có nhiều nhánh, trạng thái kết thúc, sự kiện lặp hoặc xử lý bất đồng bộ, người kiểm thử cần xác định rõ mô hình chuyển trạng thái và tiêu chí bao phủ trước khi chọn chuỗi test.

## 1. Mô hình trạng thái và chuyển tiếp

**Trạng thái (state)** mô tả tình trạng của một đối tượng tại một thời điểm. **Chuyển tiếp (transition)** mô tả việc đối tượng chuyển từ trạng thái này sang trạng thái khác khi có sự kiện hoặc hành động đáp ứng các điều kiện nhất định.

Một chuyển tiếp thường được mô tả bằng:

- Trạng thái nguồn (source state).
- Sự kiện hoặc hành động kích hoạt (trigger).
- Điều kiện bảo vệ (guard) phải đúng để chuyển tiếp được phép.
- Hành động được thực hiện khi chuyển tiếp xảy ra.
- Trạng thái đích (target state).

Ví dụ, một đơn hàng đang chờ thanh toán có thể chuyển sang đã xác nhận khi hệ thống nhận được xác nhận thanh toán hợp lệ. Nếu đơn đã hết hạn, cùng sự kiện đó có thể bị từ chối hoặc được xử lý theo một quy tắc thanh toán đến muộn.

### 1.1. Ví dụ sơ đồ trạng thái đơn hàng

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Tạo đơn thành công
    PENDING_PAYMENT --> CONFIRMED: Thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: Khách hàng hủy hợp lệ
    PENDING_PAYMENT --> EXPIRED: Hết thời hạn thanh toán
    CONFIRMED --> PROCESSING: Bắt đầu xử lý
    PROCESSING --> SHIPPED: Bàn giao vận chuyển
    SHIPPED --> DELIVERED: Giao hàng thành công
    DELIVERED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

Sơ đồ trên là mô hình minh họa. Trong một sản phẩm thực tế, có thể có thêm trạng thái hoàn tiền, giao thất bại, chờ xác minh, tạm giữ hoặc yêu cầu hỗ trợ. Không tự thêm trạng thái vào test oracle nếu tài liệu nghiệp vụ chưa xác nhận.

### 1.2. Phân biệt trạng thái với dữ liệu thuộc tính

Một thuộc tính có thể thay đổi mà không làm đối tượng chuyển trạng thái. Ví dụ, địa chỉ giao hàng được chỉnh sửa trong khi đơn vẫn ở trạng thái **PENDING_PAYMENT**. Ngược lại, chuyển trạng thái thường kéo theo thay đổi thuộc tính hoặc tác dụng phụ như ghi thời điểm xác nhận, tạo reservation hoặc gửi sự kiện.

Cần xác định rõ đâu là trạng thái có ý nghĩa trong vòng đời và đâu là thuộc tính dữ liệu. Nếu coi mọi thay đổi trường dữ liệu là một trạng thái riêng, mô hình sẽ phình to và khó kiểm thử. Nếu bỏ qua trạng thái nghiệp vụ thật sự, nhóm có thể không kiểm tra được các thao tác bị cấm.

### 1.3. Trạng thái ban đầu, trạng thái trung gian và trạng thái kết thúc

- **Trạng thái ban đầu:** trạng thái đối tượng có khi bắt đầu kịch bản hoặc sau khi tạo mới.
- **Trạng thái trung gian:** trạng thái đối tượng đi qua trong quá trình xử lý.
- **Trạng thái kết thúc (terminal state):** trạng thái kết thúc vòng đời theo mô hình; không có chuyển tiếp nghiệp vụ thông thường đi tiếp, trừ khi yêu cầu định nghĩa luồng đặc biệt.

Ví dụ, **PENDING_PAYMENT** là trạng thái ban đầu sau khi tạo đơn. **CONFIRMED**, **PROCESSING** và **SHIPPED** là các trạng thái trung gian. **DELIVERED**, **CANCELLED** và **EXPIRED** có thể là trạng thái kết thúc của một số luồng. Trạng thái kết thúc cần được xác định theo từng mô hình; không phải tên trạng thái nào nghe có vẻ cuối cùng cũng thực sự là terminal.

## 2. Bao phủ trạng thái (state coverage)

Bao phủ trạng thái đo tỷ lệ các trạng thái trong mô hình đã được một hoặc nhiều test case đi tới. Mục tiêu là bảo đảm mỗi trạng thái thuộc phạm vi kiểm thử đều được quan sát ít nhất một lần.

Công thức cơ bản:

\[
\text{State coverage} =
\frac{\text{Số trạng thái đã được thăm}}
{\text{Tổng số trạng thái trong phạm vi}}
\times 100\%
\]

Ví dụ, mô hình đơn hàng có 7 trạng thái được đưa vào phạm vi: **PENDING_PAYMENT**, **CONFIRMED**, **PROCESSING**, **SHIPPED**, **DELIVERED**, **CANCELLED** và **EXPIRED**. Nếu các test đã đi tới 6 trạng thái, bao phủ trạng thái là:

\[
\frac{6}{7}\times 100\% \approx 85{,}7\%
\]

Con số này chỉ có ý nghĩa khi tập trạng thái trong mẫu số được xác định rõ. Nếu một trạng thái bị loại khỏi phạm vi, phải ghi lý do và tiêu chí phạm vi.

### 2.1. State coverage cho biết điều gì?

Tiêu chí này giúp trả lời:

- Mỗi trạng thái quan trọng có thể được tạo ra và quan sát không?
- Có trạng thái nào chưa có test case đi tới không?
- Setup test có thể tạo được trạng thái cần kiểm tra không?
- Các trạng thái kết thúc hoặc ít gặp có được bao phủ không?

Bao phủ trạng thái đặc biệt hữu ích khi một trạng thái có cách hiển thị, quyền thao tác hoặc dữ liệu riêng. Ví dụ, cần kiểm tra màn hình và dữ liệu của đơn **EXPIRED**, ngay cả khi đường đi đến trạng thái đó đã được kiểm tra ở một test khác.

### 2.2. State coverage không chứng minh chuyển tiếp đúng

Giả sử có hai đường đi:

- Test A: **PENDING_PAYMENT → CONFIRMED → PROCESSING → SHIPPED → DELIVERED**.
- Test B: **PENDING_PAYMENT → CANCELLED**.

Hai test này đi tới tất cả trạng thái trong mô hình. Bao phủ trạng thái có thể đạt 100%. Tuy nhiên, chúng chưa kiểm tra chuyển tiếp **PENDING_PAYMENT → EXPIRED**, hoặc các chuyển tiếp giữa các trạng thái trung gian nếu đường đi thực tế không đi qua chúng. Chúng cũng chưa xác minh các sự kiện cụ thể có kích hoạt đúng chuyển tiếp hay không.

Một hệ thống có thể cho phép người dùng hủy đơn ở trạng thái không được phép nhưng vẫn đạt state coverage nếu test chỉ đi qua các trạng thái cần thiết bằng một đường khác. Vì vậy, cần theo dõi riêng bao phủ chuyển tiếp.

## 3. Bao phủ chuyển tiếp (transition coverage)

Bao phủ chuyển tiếp đo tỷ lệ các chuyển tiếp hợp lệ trong mô hình đã được thực thi ít nhất một lần. Mỗi chuyển tiếp đại diện cho một quan hệ giữa trạng thái nguồn, sự kiện, điều kiện và trạng thái đích.

Công thức cơ bản:

\[
\text{Transition coverage} =
\frac{\text{Số chuyển tiếp hợp lệ đã thực thi}}
{\text{Tổng số chuyển tiếp hợp lệ trong phạm vi}}
\times 100\%
\]

Giả sử mô hình có 8 chuyển tiếp hợp lệ. Nếu test suite thực thi được 6 chuyển tiếp, bao phủ chuyển tiếp là 75%.

### 3.1. Chuyển tiếp cần được xác minh bằng đủ điều kiện

Không nên đánh dấu một chuyển tiếp đã bao phủ chỉ vì test quan sát thấy trạng thái đích. Cần chứng minh:

- Đối tượng thực sự ở trạng thái nguồn trước hành động.
- Sự kiện hoặc hành động đúng đã được gửi.
- Guard hoặc tiền điều kiện của chuyển tiếp được thỏa mãn.
- Trạng thái đích đúng xuất hiện sau xử lý.
- Hành động và tác dụng phụ gắn với chuyển tiếp được thực hiện đúng.

Ví dụ, để kiểm tra **PENDING_PAYMENT → CONFIRMED**, cần xác nhận đơn ở trạng thái **PENDING_PAYMENT**, gửi xác nhận thanh toán hợp lệ, rồi đọc lại trạng thái **CONFIRMED**. Nếu luồng còn yêu cầu ghi mã giao dịch hoặc phát sự kiện **OrderConfirmed**, cần xác minh những hành động đó theo hợp đồng.

### 3.2. Chuyển tiếp hợp lệ và chuyển tiếp bị cấm

Mô hình thường xác định các chuyển tiếp được phép. Những thao tác không được phép ở một trạng thái cũng cần được kiểm tra, đặc biệt khi chúng có rủi ro cao.

Ví dụ:

| Trạng thái hiện tại | Hành động | Kết quả theo mô hình minh họa |
|---|---|---|
| PENDING_PAYMENT | Thanh toán thành công hợp lệ | Chuyển sang CONFIRMED |
| PENDING_PAYMENT | Hủy đơn hợp lệ | Chuyển sang CANCELLED |
| PENDING_PAYMENT | Hết hạn thanh toán | Chuyển sang EXPIRED |
| CONFIRMED | Thanh toán thành công lần nữa | Không tạo thêm hiệu ứng xác nhận |
| CANCELLED | Bắt đầu giao hàng | Từ chối vì chuyển tiếp không hợp lệ |
| DELIVERED | Hủy đơn | Từ chối hoặc xử lý theo chính sách hậu giao hàng đã xác nhận |

Bao phủ chuyển tiếp cơ bản thường tính các chuyển tiếp hợp lệ trong mô hình. Những chuyển tiếp bị cấm nên được theo dõi như **negative transition coverage** hoặc tập test riêng, để không làm lẫn mẫu số của tiêu chí chuyển tiếp hợp lệ. Nếu nhóm chọn một cách tính khác, cần định nghĩa rõ trong kế hoạch kiểm thử.

### 3.3. Transition coverage không đồng nghĩa với transition-pair coverage

Bao phủ chuyển tiếp kiểm tra từng cạnh riêng lẻ trong đồ thị trạng thái. Nó không nhất thiết kiểm tra các cặp chuyển tiếp liên tiếp.

Ví dụ, các chuyển tiếp sau đều được chạy ở những test riêng:

- **PENDING_PAYMENT → CONFIRMED**
- **CONFIRMED → PROCESSING**
- **PROCESSING → SHIPPED**

Nhưng nếu không có test chạy liên tiếp cả ba, nhóm chưa xác minh được chuỗi chuyển tiếp đó hoạt động đúng khi kết hợp. **Bao phủ cặp chuyển tiếp (transition-pair coverage)** yêu cầu kiểm tra các cặp chuyển tiếp liên tiếp có thể xảy ra. Với quy trình nhiều bước hoặc có phụ thuộc theo thứ tự, tiêu chí này có thể phát hiện lỗi mà transition coverage không thấy.

## 4. So sánh state coverage và transition coverage

| Tiêu chí | State coverage | Transition coverage |
|---|---|---|
| Đối tượng đo | Trạng thái | Chuyển tiếp giữa các trạng thái |
| Câu hỏi | Đã đi tới từng trạng thái chưa? | Đã thực thi từng chuyển tiếp hợp lệ chưa? |
| Công thức | Trạng thái đã thăm / tổng trạng thái | Chuyển tiếp đã thực thi / tổng chuyển tiếp |
| Có thể đạt 100% khi tiêu chí kia chưa đạt? | Có | Có |
| Phát hiện tốt | Trạng thái không thể tạo hoặc chưa được quan sát | Nhánh chuyển trạng thái bị thiếu hoặc sai |
| Giới hạn | Không chứng minh mọi đường đi vào/ra trạng thái đúng | Không chứng minh mọi chuỗi chuyển tiếp hoặc tổ hợp sự kiện đúng |

<box border radius="lg" padding={3} gap={3}>
  **Ví dụ hai tiêu chí trên cùng một mô hình**
  <text color="secondary" size="sm">Mô hình có 5 trạng thái và 6 chuyển tiếp hợp lệ. Một test suite có thể thăm đủ trạng thái nhưng chỉ thực thi một phần cạnh.</text>
  <grid columns={2} gap={2}>
    <grid-item>
      <title size="2xl" color="success" tabularNums>5/5</title>
      **State coverage**
      <caption>100% trạng thái đã thăm</caption>
    </grid-item>
    <grid-item>
      <title size="2xl" color="warning" tabularNums>4/6</title>
      **Transition coverage**
      <caption>66,7% chuyển tiếp đã chạy</caption>
    </grid-item>
  </grid>
  <text color="secondary" size="xs">Các con số chỉ minh họa cách tính; cần lấy số trạng thái và chuyển tiếp từ mô hình thực tế.</text>
</box>

Hai chỉ số bổ sung cho nhau. Nếu mục tiêu là kiểm tra một đối tượng có thể xuất hiện ở mọi trạng thái, state coverage là cần thiết. Nếu mục tiêu là xác minh các sự kiện và hành động đưa đối tượng từ trạng thái này sang trạng thái khác, transition coverage quan trọng hơn. Với quy trình có rủi ro cao, thường cần cả hai và có thể cần thêm tiêu chí chuỗi chuyển tiếp.

## 5. Lập mô hình để tính độ bao phủ

Trước khi tính coverage, cần có danh sách trạng thái và chuyển tiếp được thống nhất. Mô hình có thể được trình bày bằng state diagram, bảng chuyển tiếp hoặc cả hai.

### 5.1. Bảng chuyển tiếp

Một bảng chuyển tiếp đơn hàng minh họa:

| ID | Trạng thái nguồn | Sự kiện / hành động | Guard / điều kiện | Trạng thái đích |
|---|---|---|---|---|
| T1 | Chưa có đơn | Tạo đơn | Dữ liệu hợp lệ, giữ được hàng | PENDING_PAYMENT |
| T2 | PENDING_PAYMENT | Thanh toán thành công | Giao dịch được xác nhận | CONFIRMED |
| T3 | PENDING_PAYMENT | Khách hàng hủy | Đơn còn trong thời hạn được hủy | CANCELLED |
| T4 | PENDING_PAYMENT | Hết hạn | Đã quá thời hạn thanh toán | EXPIRED |
| T5 | CONFIRMED | Bắt đầu xử lý | Đơn được chấp nhận xử lý | PROCESSING |
| T6 | PROCESSING | Bàn giao vận chuyển | Đơn đã được đóng gói và bàn giao | SHIPPED |
| T7 | SHIPPED | Giao thành công | Có xác nhận giao hàng hợp lệ | DELIVERED |

Bảng này tạo danh sách cạnh để tính transition coverage. Mỗi ID chuyển tiếp cần duy nhất và ổn định để kết quả thực thi có thể truy vết.

### 5.2. Xác định phạm vi trạng thái và chuyển tiếp

Không phải mọi trạng thái hoặc chuyển tiếp trong toàn bộ sản phẩm đều thuộc một vòng kiểm thử. Cần xác định:

- Đối tượng và vòng đời nào đang được kiểm tra.
- Trạng thái nào thuộc phạm vi.
- Chuyển tiếp nào hợp lệ theo yêu cầu.
- Chuyển tiếp nào bị cấm và cần kiểm tra âm tính.
- Chuyển tiếp nào không thể xảy ra trong cấu hình hiện tại.
- Trạng thái hoặc chuyển tiếp nào được loại khỏi phạm vi và lý do.

Mẫu số phải lấy từ mô hình trong phạm vi đã thống nhất. Không thay đổi mẫu số sau khi thấy kết quả chạy chỉ để làm tỷ lệ coverage cao hơn.

### 5.3. Guard và điều kiện phụ thuộc

Một chuyển tiếp có thể chỉ hợp lệ khi guard đúng. Ví dụ, khách hàng chỉ được hủy đơn khi đơn đang **PENDING_PAYMENT** và chưa quá thời hạn hủy. Nếu guard sai, hệ thống phải giữ nguyên trạng thái hoặc trả kết quả theo quy tắc đã định.

Khi một chuyển tiếp có nhiều điều kiện, có thể kết hợp bảng quyết định để kiểm tra các tổ hợp guard. Ví dụ:

- Đơn đang chờ thanh toán?
- Thời hạn hủy còn hiệu lực?
- Người yêu cầu có phải chủ đơn hoặc người có quyền?
- Đơn đã được xác nhận thanh toán chưa?

Chuyển tiếp chỉ xảy ra khi tổ hợp điều kiện phù hợp. Vì vậy, một test chạy qua cạnh có thể cần nhiều test data để xác minh các guard quan trọng, không chỉ một trường hợp thành công.

## 6. Thiết kế test đạt bao phủ trạng thái

Để đạt state coverage, cần tạo ít nhất một đường đi đưa đối tượng đến từng trạng thái trong phạm vi. Có thể tạo nhiều test case hoặc một số chuỗi test dài, tùy khả năng reset và mức độc lập của trạng thái.

### 6.1. Liệt kê trạng thái chưa được thăm

Từ mô hình, tạo danh sách trạng thái và ghi nhận trạng thái nào đã có test. Ví dụ:

| Trạng thái | Đã có test đi tới? | Test case |
|---|---|---|
| PENDING_PAYMENT | Có | TC-ORD-01 |
| CONFIRMED | Có | TC-ORD-02 |
| PROCESSING | Có | TC-ORD-03 |
| SHIPPED | Có | TC-ORD-04 |
| DELIVERED | Có | TC-ORD-05 |
| CANCELLED | Có | TC-ORD-06 |
| EXPIRED | Chưa | Chưa có |

Trong bảng này, **EXPIRED** là khoảng trống state coverage. Cần tạo tiền điều kiện và kích hoạt timeout hoặc sự kiện hết hạn để đi tới trạng thái đó. Nếu không thể chờ thời gian thật, có thể dùng clock điều khiển hoặc cơ chế scheduler test được phê duyệt.

### 6.2. Chọn đường đi ngắn và khả thi

Một trạng thái có thể được đi tới bằng nhiều đường. Chọn đường đi sao cho:

- Tiền điều kiện có thể chuẩn bị ổn định.
- Các chuyển tiếp trung gian không tạo tác dụng phụ ngoài phạm vi.
- Có thể quan sát trạng thái đích.
- Có thể reset dữ liệu sau test.
- Không phụ thuộc vào thời gian chờ không kiểm soát.

Không phải đường ngắn nhất luôn là tốt nhất. Nếu muốn xác minh trạng thái **DELIVERED** trong luồng thật, cần đi qua các bước xác nhận và bàn giao liên quan; dùng script cập nhật thẳng database có thể chỉ kiểm tra màn hình trạng thái, không chứng minh chuyển tiếp thực tế.

### 6.3. Trạng thái kết thúc cần có setup phù hợp

Các trạng thái như **CANCELLED**, **EXPIRED** hoặc **DELIVERED** có thể không thể quay lại trạng thái ban đầu. Vì vậy, thường cần tạo đối tượng mới cho từng test hoặc có cơ chế reset an toàn. Không nên tái sử dụng một đơn đã kết thúc cho test cần trạng thái **PENDING_PAYMENT** nếu không có thao tác khôi phục được quy định.

## 7. Thiết kế test đạt bao phủ chuyển tiếp hợp lệ

Để đạt transition coverage, mỗi chuyển tiếp hợp lệ trong phạm vi phải được thực thi ít nhất một lần. Một test case có thể thực thi nhiều chuyển tiếp liên tiếp; một chuyển tiếp có thể cần nhiều test case nếu có các guard hoặc dữ liệu quan trọng khác nhau.

### 7.1. Lập ma trận chuyển tiếp và test case

| Transition ID | Chuyển tiếp | Test case | Bằng chứng |
|---|---|---|---|
| T1 | Chưa có đơn → PENDING_PAYMENT | TC-ORD-01 | Đơn được tạo và có trạng thái ban đầu |
| T2 | PENDING_PAYMENT → CONFIRMED | TC-ORD-02 | Thanh toán được xác nhận và trạng thái đổi |
| T3 | PENDING_PAYMENT → CANCELLED | TC-ORD-03 | Hủy thành công và reservation được giải phóng |
| T4 | PENDING_PAYMENT → EXPIRED | TC-ORD-04 | Hết hạn và reservation được giải phóng |
| T5 | CONFIRMED → PROCESSING | TC-ORD-05 | Bắt đầu xử lý và ghi nhận thời điểm |
| T6 | PROCESSING → SHIPPED | TC-ORD-06 | Có thông tin bàn giao vận chuyển |
| T7 | SHIPPED → DELIVERED | TC-ORD-07 | Có xác nhận giao thành công |

Ma trận giúp thấy chuyển tiếp nào chưa có test. Khi một test case bị blocked do dependency, không nên tính chuyển tiếp đó là đã bao phủ vì hành vi mục tiêu chưa được thực thi.

### 7.2. Xác minh guard cho cùng một chuyển tiếp

Nếu một chuyển tiếp có nhiều điều kiện, cần kiểm tra cả trường hợp guard đạt và guard không đạt. Ví dụ, chuyển tiếp **PENDING_PAYMENT → CANCELLED** có thể yêu cầu:

- Đơn thuộc người dùng đang yêu cầu.
- Đơn chưa được xác nhận thanh toán.
- Thời hạn hủy chưa kết thúc.
- Người dùng có quyền hủy.

Trường hợp tất cả guard đúng xác minh chuyển tiếp hợp lệ. Các trường hợp một guard sai xác minh hành động bị từ chối và trạng thái không bị thay đổi. Những test âm tính này không làm tăng số chuyển tiếp hợp lệ đã thực thi, nhưng bổ sung bằng chứng về bảo vệ mô hình.

### 7.3. Đếm chuyển tiếp theo ID, không chỉ theo trạng thái đích

Nếu hai chuyển tiếp khác nhau cùng dẫn đến một trạng thái đích, chỉ kiểm tra trạng thái đích không đủ để kết luận cả hai đã được bao phủ.

Ví dụ, một tài khoản có thể chuyển sang **LOCKED** do quản trị viên khóa hoặc do vượt số lần đăng nhập sai. Cả hai đường đều kết thúc ở **LOCKED**, nhưng có trigger, quyền, audit log và thông báo khác nhau. Cần theo dõi từng Transition ID và xác minh đúng trigger cùng hành động đi kèm.

## 8. Ví dụ tính coverage trên mô hình đơn hàng

Giả sử mô hình trong phạm vi có 7 trạng thái và 7 chuyển tiếp như các bảng ở trên.

### 8.1. Bộ test ban đầu

| Test | Chuỗi trạng thái đã đi qua |
|---|---|
| TC-01 | PENDING_PAYMENT → CONFIRMED → PROCESSING → SHIPPED → DELIVERED |
| TC-02 | PENDING_PAYMENT → CANCELLED |
| TC-03 | PENDING_PAYMENT → EXPIRED |

Các trạng thái được thăm gồm: **PENDING_PAYMENT**, **CONFIRMED**, **PROCESSING**, **SHIPPED**, **DELIVERED**, **CANCELLED**, **EXPIRED**.

State coverage:

\[
\frac{7}{7}\times 100\% = 100\%
\]

Các chuyển tiếp được thực thi gồm T2, T3, T4, T5, T6 và T7. Nếu T1 (tạo đơn) không được tính vì test setup đã tạo sẵn đơn ở **PENDING_PAYMENT**, transition coverage là:

\[
\frac{6}{7}\times 100\% \approx 85{,}7\%
\]

Ví dụ này cho thấy test suite có thể đạt 100% state coverage nhưng chưa đạt 100% transition coverage. Cần bổ sung test thực hiện T1 bằng hành động tạo đơn thực tế thay vì dựng thẳng trạng thái ban đầu.

### 8.2. Cập nhật bộ test để bao phủ chuyển tiếp còn thiếu

Bổ sung TC-00:

- Chuẩn bị khách hàng, giỏ hàng và tồn kho hợp lệ.
- Gửi yêu cầu tạo đơn.
- Xác minh đơn mới được tạo ở trạng thái **PENDING_PAYMENT**.
- Xác minh reservation và sự kiện tạo đơn theo hợp đồng.

Sau khi TC-00 thực thi T1, transition coverage đạt:

\[
\frac{7}{7}\times 100\% = 100\%
\]

Kết quả 100% chỉ phản ánh bảy chuyển tiếp được mô hình hóa trong phạm vi. Nó chưa chứng minh mọi cặp chuyển tiếp, mọi tổ hợp guard, sự kiện lặp, cạnh tranh hoặc lỗi phụ thuộc đều đã được kiểm tra.

## 9. Bao phủ chuỗi chuyển tiếp và các tiêu chí sâu hơn

Khi một hệ thống có nhiều bước liên tiếp, transition coverage có thể chưa đủ. Một số lỗi chỉ xuất hiện do thứ tự hoặc kết hợp của nhiều chuyển tiếp.

### 9.1. Bao phủ cặp chuyển tiếp

Bao phủ cặp chuyển tiếp yêu cầu mỗi cặp hai chuyển tiếp liên tiếp có thể xảy ra đều được thực thi. Ví dụ:

- T1 rồi T2: tạo đơn rồi thanh toán.
- T1 rồi T3: tạo đơn rồi hủy.
- T1 rồi T4: tạo đơn rồi hết hạn.
- T2 rồi T5: thanh toán xong rồi bắt đầu xử lý.

Không phải mọi cặp cạnh trong đồ thị đều hợp lệ. Chỉ tính các cặp có trạng thái đích của chuyển tiếp trước trùng trạng thái nguồn của chuyển tiếp sau và thỏa điều kiện nghiệp vụ.

### 9.2. Bao phủ đường đi

Bao phủ đường đi (path coverage) kiểm tra các chuỗi chuyển tiếp. Nếu mô hình có vòng lặp, số đường đi có thể vô hạn; vì vậy cần giới hạn độ dài hoặc xác định tập đường đi quan trọng.

Ví dụ, một đơn có thể được đưa trở lại bước xử lý sau khi giao hàng thất bại. Nếu mô hình cho phép lặp lại chuyển tiếp, cần xác định số lần lặp tối đa hoặc các đường đi đại diện theo rủi ro.

### 9.3. Bao phủ chuyển tiếp âm tính

Có thể lập một tập test riêng cho hành động không hợp lệ:

- Hủy đơn đã giao.
- Thanh toán đơn đã hủy.
- Bàn giao vận chuyển khi đơn chưa được xác nhận.
- Gửi cùng callback thanh toán nhiều lần.
- Thực hiện hành động bởi người không có quyền.

Với mỗi trường hợp, expected result cần chỉ rõ hệ thống từ chối hay xử lý idempotent, trạng thái có giữ nguyên không và tác dụng phụ nào không được xảy ra. Tập test âm tính bổ sung cho bao phủ chuyển tiếp hợp lệ, không nên trộn hai tập mà không nêu cách tính.

## 10. Trạng thái và chuyển tiếp trong xử lý bất đồng bộ

Trong hệ thống bất đồng bộ, sự kiện có thể đến muộn, lặp lại hoặc sai thứ tự. Trạng thái quan sát được có thể thay đổi sau một khoảng thời gian, nên test cần xác định rõ thời điểm và cách chờ.

### 10.1. Sự kiện đến muộn hoặc lặp lại

Ví dụ, callback thanh toán thành công đến sau khi đơn đã chuyển sang **EXPIRED**. Yêu cầu có thể quy định hoàn tiền, đưa đơn vào trạng thái chờ xử lý hoặc từ chối cập nhật. Không tự giả định hành vi; cần có quy tắc được xác nhận.

Test case cần kiểm tra:

- Trạng thái trước khi nhận sự kiện.
- Nội dung và định danh sự kiện.
- Trạng thái cuối trong thời hạn quy định.
- Số lần ghi nhận giao dịch.
- Số lần phát sự kiện tiếp theo.
- Tác dụng phụ như giải phóng hoặc khôi phục tồn kho.

Nếu callback được gửi lại, hệ thống cần xử lý theo chính sách idempotency để không xác nhận thanh toán hoặc phát thông báo nhiều lần.

### 10.2. Đồng thời và tranh chấp trạng thái

Hai hành động có thể xảy ra gần như cùng lúc, chẳng hạn người dùng hủy đơn trong khi callback thanh toán đến. Test cần xác định:

- Thứ tự xử lý được hệ thống bảo đảm hay không.
- Cơ chế khóa hoặc kiểm soát phiên bản.
- Chuyển tiếp nào thắng theo quy tắc nghiệp vụ.
- Trạng thái cuối có nhất quán không.
- Có hoàn tác hoặc bù trừ tác dụng phụ không.

Không nên chỉ kiểm tra từng chuyển tiếp riêng lẻ rồi kết luận xử lý đồng thời đúng. Đây là một nhóm rủi ro riêng cần test tích hợp hoặc kiểm thử cạnh tranh.

### 10.3. Cách chờ trạng thái đích

Không nên dùng một khoảng sleep cố định nếu hệ thống có thể cung cấp điều kiện quan sát. Ưu tiên cơ chế polling có timeout, event probe hoặc API truy vấn trạng thái. Expected result nên quy định thời hạn hoàn tất và trạng thái cuối cần đạt.

Nếu hết thời gian mà trạng thái chưa chuyển, ghi rõ đây là timeout của hành vi bất đồng bộ hay dependency không sẵn sàng. Thu thập correlation ID và log để phân biệt nguyên nhân.

## 11. Xây dựng test sequence và quản lý dữ liệu trạng thái

Một test sequence là chuỗi thao tác được thiết kế để đi qua một hoặc nhiều trạng thái và chuyển tiếp. Trình tự cần khả thi, có thể tái tạo và có cách khôi phục dữ liệu.

### 11.1. Tạo test độc lập khi trạng thái không thể quay lại

Với các trạng thái kết thúc như **CANCELLED** hoặc **DELIVERED**, thường nên tạo đối tượng mới cho mỗi test sequence. Điều này tránh phụ thuộc thứ tự chạy và giúp test có thể chạy song song.

Nếu nhiều test dùng cùng một đơn, test đầu có thể chuyển trạng thái khiến test sau không còn tiền điều kiện. Cần dùng fixture riêng, dữ liệu được seed theo run ID hoặc cơ chế reset được kiểm soát.

### 11.2. Tái sử dụng chuỗi khi có lợi

Một chuỗi dài có thể bao phủ nhiều chuyển tiếp:

~~~text
Create order
  -> PENDING_PAYMENT
Pay successfully
  -> CONFIRMED
Start fulfillment
  -> PROCESSING
Hand over to carrier
  -> SHIPPED
Confirm delivery
  -> DELIVERED
~~~

Chuỗi này tiết kiệm setup nhưng nếu thất bại ở bước thanh toán, các bước sau không được thực hiện. Khi cần chẩn đoán độc lập từng chuyển tiếp, có thể chia thành test riêng với fixture ở trạng thái nguồn được chuẩn bị qua API hoặc test helper đã tin cậy.

Nếu dùng helper để dựng trạng thái, ghi rõ helper có thực thi chuyển tiếp thật hay cập nhật dữ liệu trực tiếp. Không tính một chuyển tiếp là đã được bao phủ nếu trạng thái được tạo bằng cách sửa trực tiếp database mà không chạy trigger nghiệp vụ.

### 11.3. Ghi nhận kết quả từng bước

Mỗi bước trong chuỗi nên ghi:

- Transition ID.
- Trạng thái nguồn trước hành động.
- Trigger và dữ liệu gửi.
- Kết quả phản hồi.
- Trạng thái đích sau xử lý.
- Hành động hoặc tác dụng phụ liên quan.
- Thời gian hoàn tất và bằng chứng.

Nếu chuỗi thất bại giữa chừng, báo cáo phải chỉ ra chuyển tiếp nào đã thực thi thành công và chuyển tiếp nào chưa chạy. Không tính các bước sau là covered chỉ vì chúng nằm trong kế hoạch test.

## 12. Mẫu ma trận bao phủ trạng thái và chuyển tiếp

Có thể dùng hai bảng riêng để theo dõi hai tiêu chí.

### 12.1. Ma trận bao phủ trạng thái

| State ID | Tên trạng thái | Thuộc phạm vi? | Test case đi tới | Kết quả |
|---|---|---|---|---|
| S1 | PENDING_PAYMENT | Có | TC-ORD-00 | Covered |
| S2 | CONFIRMED | Có | TC-ORD-02 | Covered |
| S3 | PROCESSING | Có | TC-ORD-05 | Covered |
| S4 | SHIPPED | Có | TC-ORD-06 | Covered |
| S5 | DELIVERED | Có | TC-ORD-07 | Covered |
| S6 | CANCELLED | Có | TC-ORD-03 | Covered |
| S7 | EXPIRED | Có | TC-ORD-04 | Covered |

### 12.2. Ma trận bao phủ chuyển tiếp

| Transition ID | Nguồn | Trigger | Đích | Test case | Kết quả |
|---|---|---|---|---|---|
| T1 | Chưa có đơn | Tạo đơn hợp lệ | PENDING_PAYMENT | TC-ORD-00 | Covered |
| T2 | PENDING_PAYMENT | Thanh toán thành công | CONFIRMED | TC-ORD-02 | Covered |
| T3 | PENDING_PAYMENT | Hủy hợp lệ | CANCELLED | TC-ORD-03 | Covered |
| T4 | PENDING_PAYMENT | Hết hạn | EXPIRED | TC-ORD-04 | Covered |
| T5 | CONFIRMED | Bắt đầu xử lý | PROCESSING | TC-ORD-05 | Covered |
| T6 | PROCESSING | Bàn giao vận chuyển | SHIPPED | TC-ORD-06 | Covered |
| T7 | SHIPPED | Giao thành công | DELIVERED | TC-ORD-07 | Covered |

Các trạng thái và chuyển tiếp ở đây chỉ là ví dụ. Trong dự án, cần dùng ID và tên đúng với mô hình đã được chủ sở hữu nghiệp vụ xác nhận. Trạng thái hoặc chuyển tiếp ngoài phạm vi phải được ghi riêng kèm lý do.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng state coverage 100% nghĩa là transition coverage 100% | Bỏ sót nhiều đường chuyển giữa các trạng thái | Theo dõi hai tiêu chí riêng |
| Chỉ kiểm tra trạng thái đích | Không chứng minh đúng trigger hoặc trạng thái nguồn | Xác minh source, trigger, guard và target |
| Gộp các chuyển tiếp cùng đích | Bỏ sót hành động khác nhau theo từng trigger | Gán Transition ID riêng cho mỗi chuyển tiếp |
| Tạo trạng thái bằng cách sửa trực tiếp database | Không kiểm tra được luồng chuyển tiếp thật | Thực thi qua API hoặc cơ chế nghiệp vụ phù hợp |
| Không kiểm tra chuyển tiếp bị cấm | Hệ thống có thể cho phép thao tác sai trạng thái | Tạo negative transition tests |
| Không kiểm tra sự kiện lặp hoặc đến muộn | Có thể phát sinh thay đổi trùng hoặc sai thứ tự | Kiểm thử idempotency và xử lý sự kiện |
| Dùng chung đối tượng giữa các test | Kết quả phụ thuộc thứ tự chạy | Cô lập fixture hoặc reset trạng thái |
| Tính coverage trên phạm vi thay đổi tùy tiện | Tỷ lệ không phản ánh độ bao phủ thật | Chốt mô hình và mẫu số trước khi chạy |
| Chỉ dùng một chuỗi dài | Một lỗi sớm chặn mọi bước sau, khó chẩn đoán | Kết hợp sequence test và test độc lập |
| Không lưu bằng chứng từng chuyển tiếp | Không thể xác minh coverage hoặc truy vết lỗi | Ghi Transition ID, trạng thái trước/sau và correlation ID |

## 14. Checklist rà soát trước khi báo cáo coverage

**Mô hình**
- Danh sách trạng thái và chuyển tiếp đã được xác nhận chưa?
- Trạng thái nguồn, trigger, guard, hành động và trạng thái đích có rõ không?
- Trạng thái kết thúc và các luồng đặc biệt đã được mô tả chưa?
- Chuyển tiếp hợp lệ và bị cấm có được phân biệt không?

**State coverage**
- Mọi trạng thái trong phạm vi đã được đi tới chưa?
- Trạng thái hiếm gặp hoặc kết thúc có test setup phù hợp không?
- Trạng thái đích được tạo qua luồng nghiệp vụ có ý nghĩa không?
- Mẫu số có phản ánh đúng phạm vi đã thống nhất không?

**Transition coverage**
- Mỗi chuyển tiếp hợp lệ có test thực thi chưa?
- Test có xác minh trạng thái nguồn và trigger đúng không?
- Guard và tác dụng phụ quan trọng có được kiểm tra không?
- Chuyển tiếp cùng đích nhưng khác trigger có được theo dõi riêng không?
- Các chuyển tiếp bị cấm và sự kiện lặp có test âm tính phù hợp không?

**Chuỗi và bằng chứng**
- Các cặp chuyển tiếp hoặc đường đi rủi ro cao đã được cân nhắc chưa?
- Dữ liệu trạng thái có được cô lập và khôi phục không?
- Test bất đồng bộ có timeout và cơ chế chờ trạng thái rõ ràng không?
- Mỗi kết quả có bằng chứng, Transition ID và liên kết yêu cầu không?
- Báo cáo có tách state coverage, transition coverage và negative coverage không?

## 15. Kết luận

Bao phủ trạng thái xác minh rằng các trạng thái trong mô hình đã được đi tới. Bao phủ chuyển tiếp xác minh rằng từng chuyển tiếp hợp lệ đã được thực thi. Hai tiêu chí đo hai khía cạnh khác nhau của cùng một mô hình: trạng thái mô tả tình trạng của đối tượng, còn chuyển tiếp mô tả cách đối tượng thay đổi khi có sự kiện và điều kiện phù hợp.

Để thiết kế test có ý nghĩa, cần lập danh sách trạng thái và chuyển tiếp đã được xác nhận, gán ID ổn định, xác định guard và hành động, rồi theo dõi hai ma trận coverage riêng. Với quy trình phức tạp, cần bổ sung kiểm tra cặp chuyển tiếp, chuỗi dài, chuyển tiếp bị cấm, sự kiện lặp, sự kiện đến muộn và tranh chấp đồng thời. Mỗi kết luận coverage phải dựa trên chuyển tiếp thực sự được thực thi và bằng chứng về trạng thái trước, trạng thái sau cùng các tác dụng phụ liên quan.
