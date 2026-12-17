# Theo dõi hàng theo lô khi chia lô giao cho nhiều điểm nhận

> **Trọng tâm bài học:** Truy vết từng kiện từ lô nguồn đến phần giao cho mỗi điểm nhận, đồng thời đối chiếu hàng thực nhận và COD qua từng lần bàn giao. **Nguyên tắc cốt lõi:** Chia lô chỉ thay đổi phân bổ; chỉ chứng cứ hợp lệ mới xác nhận việc chuyển người giữ, giao hàng và thu tiền, không để trạng thái tổng che khuất kiện chưa giao.

## Mục tiêu học tập

- Phân biệt đơn hàng, lô vận chuyển, phần lô, kiện, vận đơn và lần giao bằng quan hệ truy vết cụ thể.
- Kiểm chứng phương án chia lô không trùng kiện, không tăng số lượng và không tự thay đổi bên giữ hàng.
- Thiết kế quy tắc chuyển trạng thái từ bảng kê thực nhận, nhật ký quét và bằng chứng giao theo từng kiện.
- Tính riêng COD kế hoạch, phải thu theo hàng thực nhận, thực thu và chênh lệch nộp tiền khi giao một phần.
- Viết tiêu chí nghiệm thu cho quét trùng, bản tin đến muộn, mất kết nối và điều chỉnh phân bổ có lưu lịch sử.

Một lô rời kho với 12 kiện không có nghĩa cả 12 kiện sẽ có cùng điểm đến, cùng thời điểm giao hoặc cùng kết quả giao. Khi lô được chia cho nhiều điểm nhận, câu hỏi vận hành cần trả lời là: **kiện nào thuộc phần giao nào, đang ở đâu, do ai giữ và đã được bên nào xác nhận nhận hàng?**

Bài học này tập trung vào cách phân tích nghiệp vụ theo dõi lô trong mạng lưới kho, trung chuyển và đối tác giao nhận. Phạm vi là hàng hóa thông thường, không nguy hiểm; việc theo dõi phục vụ bàn giao đã được cho phép, có thông báo phù hợp. Các mã, số liệu và quy tắc trong ví dụ là giả định học tập, không phải quy định chung của mọi doanh nghiệp.

## 1. Nhìn đúng đối tượng trước khi thiết kế trạng thái

Trong giao hàng nhiều điểm, một mã duy nhất không đủ thể hiện toàn bộ nghiệp vụ. Cần tách các đối tượng có thể thay đổi độc lập.

| Đối tượng | Đại diện cho điều gì? | Cần giữ quan hệ nào? |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại: mặt hàng, số lượng, người mua, các điều kiện giao và thanh toán | Một đơn có thể có nhiều yêu cầu giao, nhiều kiện và nhiều vận đơn |
| Lô vận chuyển | Nhóm hàng được tập hợp để xử lý hoặc điều phối trong một phạm vi vận hành | Có thành phần tại từng thời điểm; có thể được chia thành các phần lô |
| Phần lô giao | Phần được phân bổ cho một điểm nhận hoặc một chặng xử lý cụ thể | Trỏ về lô gốc và tập kiện hoặc đơn vị hàng được phân bổ |
| Kiện hàng | Đơn vị đóng gói vật lý có mã nhận diện để quét và bàn giao | Gắn với thành phần hàng, số lượng, tình trạng niêm phong và nơi giữ hiện tại |
| Vận đơn | Hồ sơ vận chuyển được quản lý theo mô hình của doanh nghiệp và đối tác | Liên kết với yêu cầu giao, điểm nhận và tập kiện chịu phạm vi vận chuyển đó |
| Lần giao | Một lần thực hiện giao tại điểm nhận | Gắn với vận đơn, các kiện thực sự đưa ra giao, kết quả từng kiện và bằng chứng |
| Bảng kê bàn giao | Danh sách hàng mà một bên giao và bên khác xác nhận tiếp nhận tại một mốc | Lưu bên giao, bên nhận, danh sách dự kiến, danh sách thực nhận và chênh lệch |
| Bảng kê COD | Căn cứ đối chiếu tiền phải thu, đã thu và đã nộp theo phạm vi được quy định | Liên kết tới lần giao, số tiền, người thu, đợt nộp và điều chỉnh được duyệt |

“Lô” trong bài là **lô vận chuyển**, không mặc nhiên là lô sản xuất, hạn dùng hoặc một loại hàng đồng nhất. Nếu hàng có mã lô sản xuất, thuộc tính đó vẫn phải đi theo từng dòng hàng khi chia vận chuyển.

Không dùng “đã giao đơn” để thay cho “đã giao một kiện”. Một lần giao có thể thành công với ba kiện và chưa thành công với kiện còn lại. Ngược lại, quét cùng một kiện ba lần không tạo thành ba lần giao.

### Hai nhóm thông tin không được trộn

- **Kế hoạch:** phần lô được phân cho điểm nào, đơn vị nào dự kiến giao, ca hoặc tuyến nào dự kiến thực hiện.
- **Thực tế:** kiện đã được quét tại đâu, ai xác nhận giữ, đã giao bao nhiêu, người nhận xác nhận gì, đã thu bao nhiêu tiền.

Phân công đối tác không chứng minh đối tác đã nhận hàng. Tạo vận đơn không chứng minh hàng đã rời kho. Ghi “đến điểm giao” cũng chưa chứng minh người nhận đã nhận kiện.

## 2. Tình huống xuyên suốt: chia 12 kiện cho ba điểm nhận

Một khách hàng tổ chức đặt **120 bộ văn phòng phẩm**, đóng thành **12 kiện niêm phong**, mỗi kiện 10 bộ. Đơn hàng `DH-120` được tập hợp thành lô vận chuyển `LO-120` tại kho xuất.

Các giả định nghiệp vụ đã thống nhất cho tình huống:

- Chia lô theo ranh giới kiện, không mở kiện trên tuyến.
- Mỗi điểm nhận có một phần lô và một vận đơn riêng trong ví dụ này. Hệ thống thực tế phải xác nhận mô hình vận đơn của từng đối tác, không áp đặt quan hệ này cho mọi trường hợp.
- Cho phép nhận một phần theo **nguyên kiện** khi người nhận xác nhận rõ số kiện thực nhận.
- Thu COD 30.000 đồng cho mỗi bộ thực nhận. Không có phí bổ sung, giảm giá hoặc khoản đã trả trước.
- Kiện chưa giao vẫn thuộc phạm vi theo dõi của vận đơn ban đầu, trừ khi có nghiệp vụ điều chuyển được phê duyệt.
- Một đối tác nhận cả 12 kiện tại kho và thực hiện tuyến nhiều điểm. Đối tác giữ trách nhiệm vận hành đối với hàng đã xác nhận nhận, cho đến lần bàn giao tiếp theo có bằng chứng phù hợp. Đây là quy ước của tình huống, không thay cho điều khoản hợp đồng thực tế.

| Phần lô | Điểm nhận | Kiện được phân bổ | Số kiện | Số bộ | Vận đơn | COD nếu nhận đủ |
|---|---|---|---:|---:|---|---:|
| `LO-120-A` | Điểm A | `K01` đến `K05` | 5 | 50 | `VD-A` | 1.500.000 đ |
| `LO-120-B` | Điểm B | `K06` đến `K09` | 4 | 40 | `VD-B` | 1.200.000 đ |
| `LO-120-C` | Điểm C | `K10` đến `K12` | 3 | 30 | `VD-C` | 900.000 đ |
| Tổng | 3 điểm | 12 mã kiện khác nhau | 12 | 120 | 3 vận đơn | 3.600.000 đ |

Lô gốc vẫn là đầu mối tra cứu. Sau phân bổ, nó **không phải một bản sao tồn kho** nằm song song với ba phần lô. Nếu báo cáo cộng 120 bộ của lô gốc với 120 bộ ở các phần lô, số lượng sẽ bị nhân đôi.

```mermaid
flowchart TD
    O[Đơn DH-120: 120 bộ] --> L[Lô LO-120: 12 kiện]
    L --> A[Phần A: K01-K05]
    L --> B[Phần B: K06-K09]
    L --> C[Phần C: K10-K12]
    A --> WA[VD-A và các lần giao tại A]
    B --> WB[VD-B và các lần giao tại B]
    C --> WC[VD-C và các lần giao tại C]
```

## 3. Phân tích thời điểm chia lô và quyền được chia

Chia lô không chỉ là bấm “tách”. Nó làm thay đổi cách phân bổ hàng, giấy tờ cần in, tuyến vận chuyển, phạm vi bàn giao và có thể cả nghĩa vụ thu tiền.

Một quy trình có thể chia khi lập kế hoạch tại kho, khi phân loại tại trung tâm hoặc sau một lần giao không hoàn tất. Với mỗi thời điểm, cần xác định:

1. Ai được đề nghị chia và ai được xác nhận?
2. Hàng đã được đối tác nhận hay còn trong kho?
3. Kiện có được đổi điểm nhận, đổi tuyến hoặc mở để chia nhỏ không?
4. Vận đơn cũ còn hiệu lực với những kiện nào?
5. Bảng kê đã phát hành có cần hủy và phát hành lại hay tạo bản điều chỉnh?
6. Nếu hàng đã ra tuyến mà yêu cầu chia bị hủy, ai phải nhận được thông tin mới?

### Một lần chia hợp lệ cần để lại gì?

- Mã nghiệp vụ chia, thời điểm có hiệu lực và người xác nhận.
- Lô nguồn, các phần lô đích, lý do chia và phiên bản kế hoạch.
- Danh sách kiện hoặc dòng hàng cụ thể đi vào từng phần.
- Điểm nhận, đơn vị dự kiến thực hiện và quy tắc COD tương ứng.
- Phần hàng còn chưa phân bổ, nếu có.
- Kết quả kiểm tra không trùng kiện, không vượt số lượng và không vi phạm trạng thái hiện tại.

Trong ví dụ, xác nhận chia chỉ được thành công nếu `K01` đến `K12` đều đang đủ điều kiện phân bổ. Nếu người dùng chọn `K09` cho cả B và C, hệ thống phải từ chối xác nhận toàn bộ phương án hoặc yêu cầu sửa phương án trước khi phát hành. Không nên âm thầm lấy điểm được chọn sau cùng.

Nếu cho phép lưu nháp thiếu kiện, cần thể hiện rõ “nháp, chưa đủ phân bổ”. Nháp không được dùng làm bằng chứng để xuất hàng hoặc xác nhận hoàn tất lô.

## 4. Giữ được dòng dõi hàng sau chia, gom và đổi bao bì

Theo dõi tốt phải truy ngược được từ kiện ở điểm nhận về phần lô, lô nguồn và đơn hàng. Đồng thời, từ lô nguồn phải tìm được toàn bộ hàng còn lại sau các lần chia.

### 4.1. Tách phân bổ khỏi di chuyển vật lý

Sau khi chia `LO-120` thành ba phần, cả 12 kiện vẫn có thể nằm cùng một khu chờ xuất. Thay đổi phân bổ không tự tạo ra sự kiện chuyển vị trí hay chuyển người giữ.

Nên thể hiện song song:

- Phần lô dự kiến của `K09`: `LO-120-B`.
- Điểm nhận dự kiến của `K09`: điểm B.
- Nơi giữ đã xác nhận của `K09`: kho xuất hoặc đối tác, tùy sự kiện bàn giao gần nhất.
- Trạng thái giao của `K09`: chưa giao, đang giao, đã giao hoặc ngoại lệ theo quy tắc.

### 4.2. Gom trên xe không làm mất đích đến riêng

Các phần lô A, B và C có thể cùng lên một xe, cùng chuyến hoặc cùng bao gom. Đó là quan hệ phục vụ vận hành chuyến, không có nghĩa ba phần lô trở thành một điểm giao duy nhất.

Khi quét mã bao hoặc pallet để nhận cả nhóm, phải biết **danh sách thành phần có hiệu lực tại lần bàn giao đó**. Nếu kiện được rút khỏi bao sau lần quét, lịch sử bàn giao trước đó không được thay đổi theo danh sách mới. Việc rút hoặc bổ sung cần một sự kiện có đối chiếu riêng.

### 4.3. Nếu phải mở kiện để chia nhỏ

Đây là nhánh nghiệp vụ ngoài giả định nguyên kiện của tình huống, nhưng cần được hỏi rõ khi khảo sát:

- Quyền mở kiện và yêu cầu chứng kiến, kiểm đếm là gì?
- Mã kiện nguồn được kết thúc hiệu lực vận hành ra sao?
- Các kiện mới chứa những mặt hàng, đơn vị tính và số lượng nào?
- Phần thiếu, hỏng hoặc chưa đóng lại đang do ai giữ?
- Nhãn cũ, nhãn mới và bằng chứng đóng gói được liên kết thế nào?

Không tái sử dụng mã kiện nguồn cho hai kiện con. Quan hệ nguồn và đích cần được giữ để không biến việc đóng gói lại thành “mất kiện cũ, xuất hiện hàng mới không rõ nguồn”.

### Các phép kiểm tra bảo toàn

Tại thời điểm xác nhận chia ban đầu:

```text
Tập kiện của A, B, C không giao nhau.
Hợp của ba tập kiện = tập kiện LO-120 được phép phân bổ.
50 + 40 + 30 = 120 bộ.
5 + 4 + 3 = 12 kiện.
```

Khi đối chiếu hàng tại một thời điểm, phải chọn các nhóm loại trừ nhau, ví dụ:

```text
120 bộ = đã giao nhận hợp lệ
        + chưa giao và còn do đơn vị vận hành giữ
        + đã hoàn nhận tại nơi hoàn
        + đã xác nhận mất hoặc xử lý ra khỏi luồng theo quyết định riêng.
```

Hàng hỏng vẫn đang do đối tác giữ phải nằm trong nhóm chưa giao, kèm cờ hỏng; không cộng thêm lần nữa vào một nhóm “hỏng” độc lập. Hàng chỉ đang nghi thất lạc chưa được ghi nhận như một lần xuất mất đã chốt. Sổ bàn giao vẫn cần chỉ ra bên giữ theo bằng chứng gần nhất và trạng thái đang xác minh.

## 5. Dữ liệu tối thiểu cho một chuỗi theo dõi có thể đối chiếu

Mục tiêu thu thập dữ liệu là giải quyết được tranh chấp vận hành, không phải tích lũy càng nhiều dữ liệu càng tốt.

| Nhóm dữ liệu | Nội dung cần xác định | Câu hỏi vận hành được trả lời |
|---|---|---|
| Nhận diện | Đơn, lô nguồn, phần lô, kiện, vận đơn, lần giao | Đang nói về đúng đối tượng nào? |
| Thành phần | Mặt hàng, số lượng, đơn vị tính và phiên bản thành phần kiện | Một kiện đại diện cho bao nhiêu hàng? |
| Phân bổ | Điểm nhận, tuyến, chuyến, đối tác; lịch sử hiệu lực | Kiện được giao cho điểm nào tại thời điểm đó? |
| Sự kiện | Mã sự kiện, loại, đối tượng, thời điểm phát sinh và thời điểm tiếp nhận | Điều gì đã xảy ra, khi nào hệ thống biết? |
| Bàn giao | Bên giao, bên nhận, dự kiến, thực nhận, thiếu/thừa/hỏng | Ai đã xác nhận giữ những kiện nào? |
| Bằng chứng giao | Lần giao, tập kiện thực nhận, số lượng, người xác nhận theo quyền, tham chiếu chứng từ | Giao một phần hay giao đủ, dựa vào đâu? |
| COD | Phải thu theo hàng được nhận, thực thu, khoản đã nộp, chênh lệch và lý do | Hàng đã giao có khớp tiền cần thu và tiền nộp không? |
| Điều chỉnh | Sự kiện bị điều chỉnh, lý do, người duyệt và thời điểm hiệu lực | Vì sao báo cáo thay đổi? |

Tên trạng thái đối tác có thể khác tên nội bộ. Cần bảng ánh xạ theo **ý nghĩa nghiệp vụ và đối tượng**, không chỉ dịch chuỗi chữ. Ví dụ, “delivered” của đối tác phải được làm rõ là một kiện, toàn bộ vận đơn hay cả điểm dừng; có cho phép giao một phần hay không; có gửi tập mã kiện không.

Mã lô dùng cho báo cáo không đủ để xác nhận nhận từng kiện nếu thành phần lô có thể thay đổi. Bên nhận cần xác nhận tập thành phần tại thời điểm bàn giao hoặc xác nhận rõ ngoại lệ của tập đó.

### Theo dõi minh bạch, đúng phạm vi

- Chỉ chia sẻ với điểm B hàng và chứng từ thuộc quyền xem của điểm B; không lộ người nhận hoặc tiền COD của A và C.
- Đối tác chỉ xem phần công việc được giao và dữ liệu cần thiết để thực hiện.
- Liên kết bằng chứng giao cần kiểm soát quyền truy cập. Mã kiện có thể bị nhìn thấy trên nhãn nên không nên tự nó mở toàn bộ dữ liệu người nhận.
- Vị trí hoặc ảnh chỉ được thu thập trong phạm vi được cho phép, có mục đích bàn giao rõ ràng. Không biến nhu cầu theo dõi kiện thành theo dõi bí mật con người.
- Thời hạn lưu và quyền xem lại được xác định theo nhu cầu nghiệp vụ cùng chính sách áp dụng của doanh nghiệp; không tự đặt thời hạn pháp lý từ bài học này.

## 6. Xây trạng thái từ chứng cứ, không sao chép trạng thái cha xuống con

Một mô hình tham khảo cho **từng kiện**:

```text
Đã phân bổ
  → Đã xác nhận bàn giao cho đơn vị vận chuyển
  → Đang vận chuyển / Đang giao
  → Đã giao có bằng chứng

Từ nhánh đang giao có thể phát sinh:
  Chưa giao được → Chờ giao lại → Lần giao mới
  Chờ hoàn → Đang hoàn → Đã nhận hoàn
```

Đây là mô hình minh họa. Không bắt buộc mọi đối tác đều phát sinh đủ các mốc giống nhau. Khi thiếu mốc, cần phân biệt “chưa nhận dữ liệu” với “nghiệp vụ chưa xảy ra”.

### 6.1. Điều kiện chuyển trạng thái đáng chú ý

| Chuyển hoặc kết luận | Điều kiện trong tình huống | Không được dùng thay thế |
|---|---|---|
| Đối tác đã nhận kiện | Có xác nhận thực nhận theo bảng kê, đúng mã kiện hoặc thành phần được chấp thuận | Chỉ đã phân tuyến hoặc in bảng kê |
| Kiện đã giao | Bằng chứng giao liên kết đúng kiện, lần giao và người xác nhận; đáp ứng điều kiện giao đã thống nhất | Chỉ quét đến địa chỉ |
| Phần lô giao một phần | Có ít nhất một kiện đã giao và còn ít nhất một kiện chưa giao trong phạm vi phần lô hiện hành | Một trạng thái “thành công” chung không nêu số kiện |
| Phần lô giao đủ | Tất cả kiện phải giao của phần lô đã được nhận hợp lệ | COD đã nộp đủ nhưng thiếu bằng chứng nhận hàng |
| Lô giao đủ | Các phần lô còn hiệu lực đều giao đủ theo phạm vi đã duyệt | Một điểm nhận đầu tiên đã nhận đủ |
| Đối soát tiền xong | Phải thu, thực thu, đã nộp và các điều chỉnh hợp lệ không còn chênh lệch chưa xử lý | Tất cả kiện đã giao |

Trong tình huống này, “lô giao đủ” chỉ dùng cho kết quả giao đủ. Nếu có một phần được hoàn theo quyết định đã duyệt, lô có thể được **đóng xử lý với kết quả hỗn hợp**, nhưng không đổi tên thành giao đủ.

### 6.2. Tổng hợp theo nhiều chiều

Nên tách ít nhất ba chiều trên màn hình điều hành:

1. **Hàng hóa:** số bộ đã nhận, chưa nhận, hoàn, hỏng hoặc đang xác minh.
2. **Bàn giao và vị trí:** bên giữ đã được xác nhận, điểm quét gần nhất, độ mới dữ liệu.
3. **Tiền:** phải thu, thực thu, đã nộp và chênh lệch.

Nếu `VD-B` đã giao ba kiện, trạng thái tổng hợp có thể là “giao một phần, còn 1 kiện”. Nếu tiền thu của ba kiện đó đã đủ nhưng chưa nộp, vẫn không được hiện “hoàn tất toàn bộ”. Mỗi nhãn trạng thái tổng hợp cần cho phép mở xuống các kiện và chứng cứ tạo ra nó.

Không suy ra mất hàng chỉ vì hết thời gian dự kiến mà chưa có quét mới. Cần gắn cảnh báo quá hạn dữ liệu hoặc quá hạn chặng, rồi xác minh với bên đang giữ theo quy trình đã thỏa thuận.

## 7. Bàn giao qua đối tác: dự kiến phải tách khỏi thực nhận

Một bảng kê xuất kho gồm 12 kiện phải hỗ trợ xác nhận từng kiện hoặc xác nhận cả nhóm kèm danh sách thành phần bất biến tại mốc đó.

Nếu đối tác chỉ nhận 11 kiện và thiếu `K09`:

- Bảng kê lưu 12 kiện dự kiến, 11 kiện thực nhận và `K09` chưa được nhận.
- Chưa ghi đối tác đã giữ `K09` chỉ vì kiện này có trong bảng kê.
- `K09` cần được tìm tại kho, vùng chờ hoặc điểm bàn giao dựa trên bằng chứng gần nhất.
- Không xóa `K09` khỏi lô để làm cho bảng kê trông khớp.
- Khi tìm thấy và bàn giao bổ sung, ghi sự kiện cùng chứng từ bổ sung, không sửa ngược lần bàn giao đầu thành nhận đủ.

Nhánh thiếu kiện trên là một ví dụ độc lập. Trong tình huống xuyên suốt, đối tác **đã xác nhận nhận đủ cả 12 kiện** trước khi đi giao.

Khi một đối tác thuê hoặc chuyển tiếp cho đơn vị khác, cần xác nhận quyền chuyển tiếp và dữ liệu bàn giao theo thỏa thuận. Việc đổi tên đơn vị trên kế hoạch không chứng minh bên mới đã nhận hàng, cũng không tự giải quyết trách nhiệm của bên cũ. BA cần mô tả mốc xác nhận, người xử lý ngoại lệ và bộ chứng cứ để bộ phận có thẩm quyền xác định trách nhiệm theo hợp đồng.

## 8. Nhật ký quét, bằng chứng giao và bảng kê COD trong cùng một ca

Diễn biến dưới đây thuộc tình huống `LO-120`. “Phát sinh” là lúc thao tác hoặc nghiệp vụ được ghi tại nguồn. “Tiếp nhận” là lúc hệ thống trung tâm nhận dữ liệu.

| Mốc | Phát sinh | Tiếp nhận | Đối tượng và nội dung | Kết quả nghiệp vụ |
|---|---|---|---|---|
| E01 | 08:00 | 08:00 | Xác nhận chia `LO-120` thành A, B, C theo bảng phân bổ | 12 kiện được phân bổ, chưa phải đã xuất |
| E02 | 08:30 | 08:31 | Đối tác xác nhận nhận đủ `K01` đến `K12`, có bảng kê | Bên giữ đã xác nhận chuyển sang đối tác |
| E03 | 09:00 | 09:01 | Các kiện ra tuyến giao | Chưa có kiện nào được kết luận đã giao |
| E04 | 10:00 | 10:01 | Lần giao `LG-A-1`: A nhận `K01` đến `K05`, xác nhận 50 bộ; thu 1.500.000 đ | A giao đủ |
| E05 | 11:00 | 11:02 | `LG-B-1`: B nhận `K06` đến `K08`, xác nhận 30 bộ; thu 900.000 đ; `K09` chưa được tiếp nhận vì điểm B chưa bố trí nhận kiện này | B giao một phần; `K09` vẫn do đối tác giữ, chờ hẹn lại |
| E05 gửi lại | 11:00 | 11:05 | Cùng mã sự kiện và cùng nội dung E05 | Chỉ ghi nhận việc gửi lại, không cộng hàng hoặc tiền lần hai |
| E06 | 12:00 | 14:00 | `LG-C-1`: C nhận `K10` đến `K12`, xác nhận 30 bộ; thu 900.000 đ. Thiết bị mất kết nối khi giao | C được ghi nhận giao đủ khi dữ liệu và chứng cứ được tiếp nhận, kiểm tra hợp lệ |
| E07 | 09:00 | 14:10 | Một bản tin ra tuyến của C đến muộn, tương thích với sự kiện ra tuyến đã biết | Bổ sung hoặc khử trùng nhật ký theo định danh; không lùi C về đang giao |
| E08 | 16:00 | 16:05 | Đối tác kê thực thu 3.300.000 đ nhưng nộp 3.250.000 đ cho đợt này | Phát sinh chênh lệch nộp tiền 50.000 đ cần xử lý |

Bằng chứng `LG-B-1` phải chỉ rõ ba kiện đã nhận và `K09` chưa nhận. Một chữ ký cho “đã nhận hàng” mà không rõ phạm vi không đủ để tự kết luận B nhận cả bốn kiện.

### Sổ đối chiếu sau khi nhận đủ các bản tin trên

| Phạm vi | Đã giao | Chưa giao, còn do đối tác giữ | COD phải thu theo hàng đã nhận | Thực thu được kê |
|---|---:|---:|---:|---:|
| A | 50 bộ / 5 kiện | 0 | 1.500.000 đ | 1.500.000 đ |
| B | 30 bộ / 3 kiện | 10 bộ / 1 kiện | 900.000 đ | 900.000 đ |
| C | 30 bộ / 3 kiện | 0 | 900.000 đ | 900.000 đ |
| Tổng | 110 bộ / 11 kiện | 10 bộ / 1 kiện | 3.300.000 đ | 3.300.000 đ |

Hai phép đối chiếu độc lập:

```text
Hàng: 120 bộ = 110 bộ đã giao + 10 bộ chưa giao.
Tiền đã thu và tiền nộp: 3.300.000 - 3.250.000 = 50.000 đồng còn chênh lệch.
```

300.000 đồng gắn với `K09` chưa giao **chưa phải khoản phải thu theo hàng đã nhận** trong quy tắc của ví dụ. Không cộng khoản này vào thiếu nộp 50.000 đồng. Nếu hợp đồng thu tiền theo toàn đơn, theo chứng từ hoặc không cho giao một phần, phải thiết kế lại điều kiện giao và tính tiền tương ứng; không giữ nguyên công thức theo số bộ đã nhận.

## 9. Xử lý dữ liệu khó mà không phá lịch sử

### 9.1. Quét trùng và gửi lại khi không rõ kết quả

Mất kết nối thường khiến thiết bị gửi lại thao tác. Phân tích cần tách:

- **Gửi lại cùng một sự kiện:** mã và nội dung giống nhau; không tạo tác động nghiệp vụ mới.
- **Hai thao tác quét khác nhau:** mã sự kiện khác nhau; có thể là quét kiểm tra hợp lệ hoặc thao tác thừa. Cần so ngữ cảnh và điều kiện trạng thái, không tự cộng số lượng chỉ vì có thêm bản ghi.
- **Cùng mã sự kiện nhưng nội dung khác nhau:** dữ liệu xung đột; giữ bằng chứng nhận được, chặn tác động tự động không rõ nghĩa và chuyển xử lý theo quyền.

Không khử trùng mọi sự kiện chỉ theo mã kiện. `K09` có thể ra tuyến, giao không thành công và được đưa ra giao lại vào ngày khác. Những sự kiện khác lần giao không được xóa như bản trùng.

Trong ví dụ, bản E05 gửi lại không làm số bộ đã giao tăng từ 30 lên 60, không tạo COD 1.800.000 đồng cho B và không mở thêm lần giao `LG-B-2`.

### 9.2. Cập nhật sai thứ tự

Thời điểm tiếp nhận chỉ cho biết lúc hệ thống nhận bản tin, không mặc nhiên là thứ tự nghiệp vụ thực tế. Cũng không nên tin tuyệt đối vào đồng hồ thiết bị vì đồng hồ có thể lệch.

Quy tắc phân tích cần kết hợp định danh lần giao, trình tự nguồn nếu có, thời điểm phát sinh, loại chứng cứ và các mốc đã được xác nhận. Ví dụ E07 đến sau E06 nhưng mang thông tin ra tuyến cũ, nên không làm C mất trạng thái đã giao.

Nếu một sự kiện mới thực sự mâu thuẫn, chẳng hạn cùng một kiện được hai điểm nhận khác nhau xác nhận, không giải quyết bằng “bản tin đến sau thắng”. Cần giữ trạng thái đã xác nhận cùng cờ xung đột, chặn đóng hồ sơ nếu cần và giao người có quyền đối chiếu chứng cứ.

### 9.3. Mất kết nối khi giao

Cần phân biệt hai góc nhìn:

- Trên thiết bị: đã lưu thao tác và bằng chứng cục bộ, đang chờ đồng bộ.
- Tại trung tâm: chưa có đủ dữ liệu để xác nhận kết quả giao.

Ở thời điểm 13:00 trong ví dụ, điều hành không nên được hiển thị rằng trung tâm đã xác nhận C giao đủ lúc 12:00, vì E06 chưa tới. Có thể hiển thị “chưa có cập nhật mới” cùng thời điểm liên lạc cuối. Khi dữ liệu đến lúc 14:00, hệ thống lưu cả thời điểm giao và thời điểm biết kết quả để báo cáo có thể giải thích thay đổi.

Nếu bản tin kết quả đến trước tệp bằng chứng bắt buộc, có thể dùng trạng thái “báo đã giao, chờ bằng chứng” và xử lý bổ sung. Không đổi thành đã giao xác nhận nếu quy tắc yêu cầu bằng chứng vẫn chưa đạt. Thời hạn bổ sung và người xử lý là quyết định nghiệp vụ cần thống nhất, không phải một con số kỹ thuật mặc định.

### 9.4. Sửa nhầm kiện hoặc kết quả giao

Giả sử người giao chọn nhầm `K09` thay cho `K08`. Cách sửa phải có dấu vết: tham chiếu E05, lý do, bằng chứng, người được phép duyệt và tác động lên kiện, phần lô, tồn giữ cùng COD.

Không xóa lịch sử để thay `K09` bằng `K08` mà không để lại dấu vết. Nếu hồ sơ đã được dùng để đối soát tiền, việc sửa kết quả cần tạo điều chỉnh đối soát tương ứng và thông báo cho bộ phận liên quan. Không mặc nhiên sửa cả chứng từ đã chốt mà không qua quy trình.

### 9.5. Lệch tiền không tự thay đổi kết quả giao

Với E08, 11 kiện đã giao vẫn là 11 kiện đã giao nếu bằng chứng hợp lệ. Chênh lệch 50.000 đồng mở một việc đối soát tiền, không tạo một “kiện chưa giao” giả để cân số.

Nếu thực thu của B chỉ là 850.000 đồng trong khi bằng chứng xác nhận 30 bộ và mức thu là 900.000 đồng, đó là chênh lệch giữa phải thu và thực thu 50.000 đồng. Nó khác với nhánh xuyên suốt, nơi thực thu đủ nhưng nộp thiếu. Hệ thống cần chỉ ra chênh lệch thuộc khâu nào trước khi giao người xử lý.

## 10. Sản phẩm mẫu: bộ quy tắc và hồ sơ nghiệm thu LO-120

Các tiêu chí dưới đây áp dụng cho tình huống đã nêu. Khi đưa vào yêu cầu thực tế, cần xác nhận người có quyền duyệt, chứng từ bắt buộc và cách ánh xạ trạng thái đối tác.

**Đầu vào đầu-cuối:** Đơn `DH-120`, 120 bộ trong 12 kiện, phương án chia 5/4/3 kiện cho A/B/C ở mục 2 và chuỗi E01–E08 ở mục 8. Đối tác đã nhận đủ hàng; B nhận một phần, C gửi kết quả muộn do mất kết nối, E05 được gửi lại và đợt nộp tiền thiếu 50.000 đồng. Các nhánh thiếu kiện lúc bàn giao hoặc thu thiếu ở mục khác không được cộng vào ca này.

**Đầu ra hoàn chỉnh của ca:** Một bộ quy tắc R01–R12, kịch bản nghiệm thu và phiếu kết quả dưới đây. Phiếu là ảnh chụp dữ liệu sau E08 và sau khi đã tiếp nhận E07; không mặc định ca giao vận đã hoàn tất chỉ vì đã hết ca làm việc.

| Trường trên phiếu kết quả | Giá trị và chứng cứ phải truy xuất được |
|---|---|
| Quan hệ nguồn–đích | `DH-120` → `LO-120` → A/B/C → `VD-A`/`VD-B`/`VD-C`; tập kiện giữ đúng phân bổ E01 |
| Kết quả nhận hàng | A: 5/5 kiện, B: 3/4 kiện, C: 3/3 kiện; mở được `LG-A-1`, `LG-B-1`, `LG-C-1` và phạm vi bằng chứng |
| Hàng còn phải xử lý | `K09`, 10 bộ, thuộc B, đối tác đang giữ theo E02, chờ hẹn giao lại; chưa phát sinh lần giao mới |
| Kết quả tổng lô | 11/12 kiện, 110/120 bộ đã giao; giao một phần, chưa đủ điều kiện đóng giao đủ |
| Đối soát COD | Kế hoạch 3.600.000 đ; phải thu theo hàng nhận 3.300.000 đ; thực thu kê 3.300.000 đ; đã nộp 3.250.000 đ; lệch nộp 50.000 đ |
| Việc cần tiếp tục | Điều hành hẹn lại `K09`; bộ phận đối soát xử lý thiếu nộp. Chỉ đóng từng việc khi có chứng cứ hoàn thành riêng, không tự bù tiền bằng hàng |
| Dấu vết dữ liệu | E05 gửi lại không tăng hàng/tiền; E06 giữ mốc phát sinh 12:00 và tiếp nhận 14:00; E07 không làm lùi trạng thái C |

| Mã | Quy tắc | Tiêu chí nghiệm thu quan sát được |
|---|---|---|
| R01 | Một kiện không đồng thời thuộc hai phần lô giao đang có hiệu lực trong cùng phạm vi phân bổ | Khi chọn `K09` cho cả B và C, việc xác nhận chia bị từ chối, chỉ rõ kiện trùng; không phát hành bảng kê hợp lệ từ phương án đó |
| R02 | Chia lô không tăng hàng và không tự chuyển người giữ | Sau E01 có 12 kiện, 120 bộ; bên giữ vẫn là kho cho đến xác nhận bàn giao E02 |
| R03 | Bàn giao dựa trên thực nhận | Với nhánh chỉ nhận 11 kiện, hệ thống chỉ chuyển người giữ cho 11 kiện đó và lưu riêng `K09` chưa nhận |
| R04 | Nhận một phần phải xác định phạm vi | Sau E05, B có 3 kiện đã giao, 1 kiện chờ giao lại; bằng chứng mở được đúng ba kiện nhận và lý do chưa nhận `K09` |
| R05 | Cùng sự kiện gửi lại không tạo kết quả mới | Nhận E05 lần hai không đổi tổng 30 bộ đã giao và 900.000 đồng thực thu của B; nhật ký vẫn cho thấy đã tiếp nhận lại |
| R06 | Bản tin cũ không làm lùi kết quả đã được xác nhận | Sau E06 rồi E07, C vẫn giao đủ 3 kiện; nhật ký giữ được cả thời điểm phát sinh lẫn tiếp nhận |
| R07 | Chờ đồng bộ khác với trung tâm đã xác nhận | Trước 14:00, trung tâm chưa khẳng định C giao đủ từ E06; sau khi E06 và chứng cứ hợp lệ tới, ghi thời điểm giao 12:00 và tiếp nhận 14:00 |
| R08 | COD theo hàng thực nhận trong ví dụ | B nhận 30 bộ thì phải thu 900.000 đồng; 300.000 đồng của kiện chưa giao chưa được tính vào khoản thiếu nộp của đợt |
| R09 | Đối soát hàng và tiền có kết quả riêng | Sau E08, báo cáo có 110 bộ đã giao, 10 bộ chưa giao và chênh lệch nộp 50.000 đồng; không đóng đối soát tiền là khớp |
| R10 | Giao lại tạo lần giao mới | Khi `K09` được đưa đi giao lại, tạo lần giao mới liên kết `VD-B`; không ghi đè kết quả `LG-B-1` |
| R11 | Đổi điểm nhận phải có hiệu lực rõ ràng | Nếu chuyển `K09` từ B sang C được duyệt, lịch sử vẫn thấy kế hoạch cũ, kế hoạch mới và thời điểm hiệu lực; bảng kê cũ không âm thầm đổi thành phần |
| R12 | Điều chỉnh phải giải thích được chênh lệch | Khi sửa nhầm mã kiện, tra được sự kiện nguồn, người duyệt, lý do và các tổng số sau sửa; không mất bản ghi ban đầu |

### Một kịch bản kiểm thử kết hợp

```text
Cho trước:
- LO-120 đã chia đúng 5 / 4 / 3 kiện.
- Đối tác đã nhận đủ 12 kiện.
- LG-B-1 được phép giao một phần theo nguyên kiện.

Khi:
- Ghi nhận B nhận K06, K07, K08, tổng 30 bộ và thu 900.000 đồng.
- Gửi lại cùng sự kiện đó thêm một lần.
- Chưa có lần giao thành công nào cho K09.

Thì:
- VD-B thể hiện giao một phần, còn 1 kiện / 10 bộ.
- K06, K07, K08 có đúng một kết quả giao có hiệu lực cho LG-B-1.
- K09 vẫn do đối tác giữ theo lần bàn giao gần nhất, chờ giao lại.
- COD phải thu và thực thu của LG-B-1 đều là 900.000 đồng.
- Không phát sinh LG-B-2 chỉ vì bản tin được gửi lại.
- Lô gốc chưa được ghi nhận giao đủ.
```

### Vì sao chọn thiết kế này?

1. **Lấy kiện làm đơn vị xác nhận trong ca nguyên kiện:** Điểm B có thể nhận ba trong bốn kiện. Nếu chỉ lưu trạng thái vận đơn, không xác định được `K09` còn ở đâu và lần sau phải giao gì; vì vậy bằng chứng phải chỉ rõ tập kiện.
2. **Giữ phân bổ và bàn giao thành hai lớp:** E01 quyết định điểm nhận, còn E02 chứng minh người giữ. Cách tách này ngăn việc in một bảng kê làm hàng tự rời kho trên hệ thống, đồng thời giữ được trách nhiệm khi bàn giao thiếu.
3. **Tách sổ sự kiện khỏi kết quả hiện hành:** Nhật ký giữ cả gửi lại và dữ liệu đến muộn, nhưng kết quả chỉ tính tác động hợp lệ một lần. Nhờ đó có thể giải thích báo cáo mà không nhân đôi COD hoặc đảo ngược giao hàng đã xác nhận.
4. **Tách ba đối chiếu hàng, thu và nộp:** 300.000 đồng kế hoạch của `K09` chưa phát sinh phải thu theo hàng nhận; 50.000 đồng là thiếu nộp từ khoản đã thu. Chúng cần hai luồng xử lý khác nhau, không được bù trừ ngầm.

**Nhánh ngoại lệ bắt buộc của sản phẩm:** Nếu E05 được gửi lại cùng mã nhưng khác tập kiện hoặc số tiền, không áp dụng R05 như bản trùng hợp lệ. Giữ nguyên kết quả đã xác nhận, ghi cờ xung đột và chuyển người có quyền đối chiếu bằng chứng; chỉ bản điều chỉnh được duyệt mới được thay đổi kết quả và số tiền liên quan. Khi giao lại `K09`, R10 yêu cầu lần giao mới, còn 50.000 đồng thiếu nộp vẫn là việc độc lập cho đến khi được xử lý hợp lệ.

## 11. Màn hình điều hành và chỉ số cần phản ánh đúng mẫu số

Màn hình lô gốc nên trả lời ngay: tổng bao nhiêu, đã nhận bao nhiêu, còn bao nhiêu, còn ở đâu và đang vướng gì. Không bắt điều hành mở từng vận đơn mới biết còn `K09` chưa giao.

Một bố cục thông tin có thể gồm:

- Dòng tổng: 120 bộ, 12 kiện; đã giao 110 bộ, 11 kiện; còn 10 bộ, 1 kiện.
- Danh sách điểm: A giao đủ, B giao một phần, C giao đủ.
- Việc cần xử lý: hẹn lại `K09`; xác minh và xử lý chênh lệch nộp 50.000 đồng.
- Độ mới dữ liệu: thời điểm phát sinh gần nhất và thời điểm tiếp nhận gần nhất theo nguồn.
- Liên kết truy vết: lô → phần lô → vận đơn → lần giao → kiện → bàn giao/bằng chứng/COD.

Tại cuối ca trong ví dụ:

| Chỉ số | Kết quả | Ý nghĩa |
|---|---|---|
| Tỷ lệ kiện đã giao | 11/12, khoảng 91,67% | Theo số kiện, không phải số điểm |
| Tỷ lệ số bộ đã giao | 110/120, khoảng 91,67% | Trùng tỷ lệ kiện vì ví dụ mọi kiện có cùng 10 bộ |
| Điểm nhận đã giao đủ | 2/3, khoảng 66,67% | B chưa đủ dù đã nhận một phần |
| Phải thu theo hàng thực nhận | 3.300.000 đ | Không phải tổng COD kế hoạch 3.600.000 đ |
| Chênh lệch giữa thực thu kê và đã nộp | 50.000 đ | Khoản cần đối soát, không phải giá trị hàng chưa giao |

Nếu các kiện có số lượng khác nhau, tỷ lệ kiện và tỷ lệ số bộ có thể khác đáng kể. Không dùng số lần quét thành công làm số kiện đã giao. Với báo cáo theo thời gian, cần nói rõ đang nhìn theo thời điểm nghiệp vụ phát sinh hay theo dữ liệu đã nhận tại thời điểm chốt báo cáo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Cộng 120 bộ của lô gốc với 120 bộ của ba phần lô thành 240 bộ | Nhầm quan hệ nguồn–đích với hai tập tồn riêng; báo cáo tăng hàng không có thật | Chọn một cấp tổng hợp, lấy tập kiện duy nhất của các phần lô có hiệu lực; kiểm tra 50 + 40 + 30 = 120 |
| E01 vừa xác nhận chia đã ghi đối tác giữ đủ 12 kiện | Dùng phân công thay bằng chứng thực nhận; khi thiếu hàng không xác định được lần bàn giao lỗi | Giữ người giữ là kho cho đến E02; nếu thực nhận 11 thì chỉ chuyển 11 kiện và giữ riêng chênh lệch |
| Đối tác báo “delivered” là đánh dấu cả `VD-B` giao đủ | Ánh xạ chuỗi trạng thái mà không xác nhận phạm vi; `K09` biến mất khỏi việc phải giao | Yêu cầu phạm vi kiện và bằng chứng cho từng lần giao; ba kiện hợp lệ chỉ tạo trạng thái giao một phần |
| Mỗi bản E05 gửi lại cộng thêm 30 bộ và 900.000 đồng | Nhầm số bản tin với số nghiệp vụ; đội số đã giao và số tiền phải nộp | Khử tác động trùng theo định danh nguồn và sự kiện đã thống nhất, so nội dung; cùng mã khác nội dung đưa vào xung đột, không tự ghi lần hai |
| E07 đến cuối cùng nên đưa C về đang giao; hoặc lúc 13:00 đã khẳng định trung tâm nhận E06 | Nhầm thời điểm phát sinh với tiếp nhận; mất dấu độ trễ và làm sai ảnh chụp báo cáo | Lưu cả hai mốc, kiểm tra quan hệ sự kiện và chứng cứ; bản ra tuyến cũ không lùi giao đủ, dữ liệu chưa tới không được coi là đã xác nhận |
| Cộng 300.000 đồng của `K09` vào 50.000 đồng thiếu nộp hoặc sửa giao hàng để cân tiền | Trộn kế hoạch, phải thu, thực thu và nộp; giao sai người xử lý và che sai lệch | Hiển thị bốn cột COD riêng; giữ 300.000 đồng là kế hoạch chưa phát sinh, mở việc thiếu nộp 50.000 đồng theo E08 |
| Đổi `K09` sang C bằng cách sửa trực tiếp bảng kê cũ | Không quản lý hiệu lực và lịch sử; chứng từ từng xác nhận ở B bị thay đổi ngược | Lập điều chuyển có phê duyệt, phạm vi kiện và mốc hiệu lực; giữ bản cũ, phát hành phần điều chỉnh và xác nhận bàn giao mới nếu đổi người giữ |

## Bài thực hành

Bốn bài dưới đây là **các ca độc lập**, không cộng vào `LO-120` hoặc cộng chéo với nhau. Hàng đều là bộ văn phòng phẩm thông thường; theo dõi và chứng từ chỉ trong phạm vi được phép. Mỗi bài yêu cầu đầu ra có thể kiểm đếm hoặc kiểm thử.

### Bài 1 — Phân bổ không làm tăng hàng

Đơn `DH-24` có 24 bộ, đóng 6 kiện `P01`–`P06`, mỗi kiện 4 bộ; tất cả đang do kho giữ. Lô `LO-24` chia cho D nhận `P01/P02`, E nhận `P03`, F nhận `P04/P05/P06`. Mỗi điểm có một phần lô và một vận đơn riêng. Chỉ mới xác nhận phân bổ, chưa có bàn giao.

**Yêu cầu:** Lập bảng phần lô–điểm–kiện–số bộ–vận đơn bằng các mã tự đặt nhất quán; viết hai phép kiểm bảo toàn và xác định bên giữ sau chia. Nêu vì sao không cộng tồn của lô gốc lần nữa.

### Bài 2 — Hai loại “chưa nhận” trong cùng chuyến

Lô `LO-40` có `G01`–`G08`, mỗi kiện 5 bộ. H nhận `G01`–`G04`, I nhận `G05`–`G08`. Bảng kê dự kiến 8 kiện nhưng đối tác chỉ xác nhận thực nhận `G01`–`G07`; kiểm đếm xác nhận `G08` còn ở kho. Sau đó H nhận đủ bốn kiện; I nhận `G05/G06`, chưa nhận `G07` và đối tác tiếp tục giữ kiện này. Không có sự kiện nào khác.

**Yêu cầu:** Lập sổ hàng theo ba nhóm loại trừ nhau: đã giao, chưa giao do đối tác giữ, chưa giao do kho giữ. Tính số kiện và số bộ từng nhóm, trạng thái H/I/toàn lô; nêu hai chứng từ hoặc sự kiện cần có để tiếp tục xử lý `G07` và `G08` mà không sửa ngược bảng kê đầu.

### Bài 3 — Đồng bộ muộn và đối soát COD

Lô `LO-10` có 5 kiện `Q01`–`Q05`, mỗi kiện 2 bộ, cùng một điểm nhận; COD 50.000 đồng/bộ thực nhận. Đối tác đã nhận đủ năm kiện. Bản tin ra tuyến phát sinh 09:00 đã được trung tâm biết. Lúc 10:00, lần giao `LG-Q-1` ghi nhận người nhận lấy `Q01`–`Q04`, có bằng chứng hợp lệ và thu 400.000 đồng; `Q05` chưa nhận, vẫn do đối tác giữ. Thiết bị mất kết nối nên sự kiện `EV-Q` và bằng chứng chỉ tới trung tâm lúc 12:00. `EV-Q` cùng nội dung được gửi lại lúc 12:05; bản ra tuyến cũ tương thích tới lại lúc 12:10. Lúc 12:15 bảng kê nộp tiền xác nhận đã nộp 380.000 đồng; không có điều chỉnh khác.

**Yêu cầu:** Nêu trung tâm được kết luận gì lúc 11:00 và 12:15; lập năm số COD: kế hoạch, phải thu theo hàng nhận, thực thu, đã nộp, lệch nộp. Viết ba tiêu chí Cho trước–Khi–Thì cho gửi lại `EV-Q`, bản ra tuyến đến muộn và thiếu nộp; giải thích cách xử lý tiền kế hoạch của `Q05`.

### Bài 4 — Thiết kế điều chuyển trong khi chứng cứ chưa đủ

Lô `LO-20` gồm `U01` chứa 4 bộ, `U02` chứa 6 bộ, `U03` chứa 10 bộ. Phương án v1 đã duyệt phân `U01/U02` cho D1 và `U03` cho D2; đối tác P đã xác nhận giữ đủ ba kiện. D1 chỉ có bằng chứng hợp lệ nhận `U01` trong lần giao `LG-D1-1`, thu 80.000 đồng theo giá COD 20.000 đồng/bộ và đã nộp đủ 80.000 đồng. Một bản tin khác báo “D1 delivered” nhưng không nêu tập kiện, không có bằng chứng bổ sung. Điều hành đề nghị đổi `U02` sang D2; **đề nghị chưa được duyệt**. `U03` chưa giao, P vẫn giữ `U02/U03` theo bằng chứng gần nhất. Quy tắc của ca yêu cầu đủ bằng chứng đúng tập kiện mới xác nhận giao; đổi điểm nhận cần phê duyệt.

**Yêu cầu:** Lập bảng kết quả hiện tại theo kiện, số bộ, điểm nhận, người giữ và COD. Viết bảng quyết định ít nhất sáu quy tắc cho phạm vi bằng chứng, phê duyệt điều chuyển, hiệu lực kế hoạch, bàn giao, COD và quyền xem. Viết bốn tiêu chí Cho trước–Khi–Thì cho: bản tin mơ hồ, đề nghị chưa duyệt, điều chuyển được duyệt sau này, và giao lại. Không coi tình huống được duyệt sau này là sự kiện đã xảy ra.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một bảng hợp lệ:

| Phần lô | Điểm | Tập kiện | Số bộ | Vận đơn | Bên giữ hiện tại |
|---|---|---|---:|---|---|
| `LO-24-D` | D | `P01/P02` | 8 | `VD-24-D` | Kho |
| `LO-24-E` | E | `P03` | 4 | `VD-24-E` | Kho |
| `LO-24-F` | F | `P04/P05/P06` | 12 | `VD-24-F` | Kho |

Kiểm tra 2 + 1 + 3 = 6 kiện và 8 + 4 + 12 = 24 bộ, kèm điều kiện ba tập kiện không giao nhau và hợp đúng tập gốc. Kho vẫn giữ cả sáu kiện vì chưa có thực nhận bàn giao. Lô gốc là quan hệ tập hợp của chính các kiện này, không phải 24 bộ khác để cộng thêm.

**Bài 2.** Đã giao: `G01`–`G06`, 6 kiện/30 bộ; chưa giao do đối tác giữ: `G07`, 1 kiện/5 bộ; chưa giao do kho giữ: `G08`, 1 kiện/5 bộ. Tổng là 8 kiện/40 bộ; H giao đủ, I giao một phần 2/4 kiện, toàn lô giao một phần 6/8 kiện. `G07` cần lần giao mới và bằng chứng thực nhận khi hẹn lại; `G08` cần bảng kê hoặc xác nhận bàn giao bổ sung cho đối tác trước khi xác nhận đối tác giữ. Bảng kê đầu vẫn ghi thực nhận bảy kiện vì đó là sự thật tại lần bàn giao đầu.

**Bài 3.** Lúc 11:00 trung tâm chỉ xác nhận các mốc đã nhận, chưa thể kết luận giao thành công từ `EV-Q`; thiết bị đang chờ gửi không đồng nghĩa trung tâm đã biết. Lúc 12:15 có 4 kiện/8 bộ đã giao, `Q05` còn 1 kiện/2 bộ do đối tác giữ; trạng thái giao một phần. COD: kế hoạch 500.000 đ, phải thu 400.000 đ, thực thu 400.000 đ, đã nộp 380.000 đ, lệch nộp 20.000 đ. 100.000 đ của `Q05` chưa phát sinh phải thu theo hàng nhận, không cộng vào thiếu nộp.

- Cho trước `EV-Q` đã được áp dụng, khi nhận lại cùng mã/cùng nội dung, thì vẫn chỉ có 8 bộ giao và 400.000 đ thu, nhật ký ghi nhận gửi lại; vì số bản tin không phải số giao dịch.
- Cho trước bốn kiện đã xác nhận giao, khi bản ra tuyến 09:00 đến lại sau đó, thì không lùi trạng thái, vẫn tra được thời điểm phát sinh và tiếp nhận; vì bản cũ không phủ nhận bằng chứng giao.
- Cho trước phải thu và thực thu 400.000 đ, khi xác nhận nộp 380.000 đ, thì mở lệch nộp 20.000 đ và giữ bốn kiện đã giao; vì khâu nộp tiền độc lập với kết quả nhận hàng.

**Bài 4.** Kết quả hiện tại:

| Kiện | Số bộ | Điểm có hiệu lực | Người giữ / kết quả có chứng cứ | COD phải thu theo hàng nhận | Thực thu / đã nộp |
|---|---:|---|---|---:|---:|
| `U01` | 4 | D1 | D1 đã nhận hợp lệ | 80.000 đ | 80.000 / 80.000 đ |
| `U02` | 6 | D1 | P giữ, chưa xác nhận đã giao | 0 đ | 0 / 0 đ |
| `U03` | 10 | D2 | P giữ, chưa giao | 0 đ | 0 / 0 đ |

Lô đã giao 4/20 bộ nhưng chỉ 1/3 kiện; hai tỷ lệ không bằng nhau. COD kế hoạch là 400.000 đ, phải thu hiện tại 80.000 đ, không có lệch nộp theo dữ kiện đã cho. Phần 320.000 đ còn lại là kế hoạch, không phải tiền thiếu. D1 giao một phần theo chứng cứ; cờ chờ làm rõ bản tin không tự biến `U02` thành đã giao.

| Quy tắc | Điều kiện | Kết quả phải thiết kế |
|---|---|---|
| Phạm vi bằng chứng | Bản tin không xác định kiện hoặc thiếu chứng cứ bắt buộc | Chờ làm rõ, không tăng số đã giao hay COD |
| Phê duyệt điều chuyển | Mới có đề nghị chuyển `U02` | Giữ v1 và điểm D1 có hiệu lực |
| Hiệu lực kế hoạch | Sau này người có quyền duyệt đổi `U02` sang D2 | Tạo v2 và mốc hiệu lực, giữ v1; cập nhật chứng từ tương lai theo phạm vi được duyệt |
| Người giữ | Chỉ đổi điểm nhận, không có bàn giao cho bên khác | P vẫn giữ; nếu đổi người giữ phải có xác nhận thực nhận mới |
| COD | Nhận hàng hợp lệ theo số bộ; chưa có thu/điều chỉnh khác | Giữ 80.000 đ đã phát sinh, phân bổ kế hoạch còn lại theo v2 nếu duyệt; không ghi thu trước |
| Quyền xem | D1/D2 tra cứu kế hoạch và bằng chứng | Chỉ hiển thị phần được phép theo hiệu lực và vai trò; không chia sẻ bằng chứng/tiền của điểm khác chỉ vì cùng lô |

Bốn tiêu chí nghiệm thu tương ứng:

1. Cho trước D1 chỉ xác nhận `U01`, khi nhận “D1 delivered” thiếu phạm vi, thì giữ `U02` chưa xác nhận giao và mở việc bổ sung chứng cứ; vì không thể suy cả vận đơn từ một chuỗi trạng thái.
2. Cho trước đề nghị đổi `U02` chưa duyệt, khi xem kế hoạch vận hành, thì `U02` vẫn ở D1 theo v1 và không phát hành điều chuyển có hiệu lực; vì đề nghị chưa phải quyết định.
3. Cho trước chưa có bằng chứng `U02` giao thành công, khi sau này điều chuyển được duyệt, thì tạo v2 với `U02` ở D2 từ mốc được duyệt, giữ v1 và lịch sử `LG-D1-1`, P vẫn giữ nếu không có bàn giao mới; vì đổi phân bổ không đổi sự kiện quá khứ hoặc tự chuyển người giữ.
4. Cho trước v2 đã có hiệu lực và được phép giao tiếp, khi đưa `U02` giao tại D2, thì tạo lần giao mới liên kết đúng kiện, vận đơn có hiệu lực và lô nguồn; chỉ khi bằng chứng nhận 6 bộ hợp lệ mới phát sinh COD 120.000 đ theo quy tắc. Nếu v2 bị từ chối thì chỉ giao theo v1 hoặc phương án được duyệt khác, không tự giao D2.

</details>

## Câu hỏi tự kiểm tra

Dùng nguyên dữ kiện `LO-120` ở trên, không cộng thêm các nhánh minh họa độc lập.

1. Ngay sau E01, có được báo “đối tác đã nhận 12 kiện” không? Thiếu bằng chứng nào?
2. Sau E05 nhưng trước E06, thông tin nào đủ để kết luận B giao một phần? `K09` thuộc phần lô nào và bên nào đang giữ theo bằng chứng gần nhất?
3. Tại 13:00, trung tâm có được dùng E06 để chốt C giao đủ chưa? Sau 14:00 cần giữ hai mốc thời gian nào?
4. Sau E07, vì sao không đưa C về trạng thái đang giao?
5. Sau E08, hãy tách ba số: COD kế hoạch nếu giao đủ, COD phải thu theo hàng đã nhận và khoản thiếu nộp cần xử lý.
6. Nếu ngày sau `K09` giao thành công, cần thêm những liên kết và bằng chứng nào? Có được sửa `LG-B-1` thành “nhận đủ bốn kiện ngay lần đầu” không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa. E01 là phân bổ. Cần xác nhận thực nhận theo bàn giao, trong tình huống là E02.
2. Bằng chứng `LG-B-1` chỉ rõ nhận `K06` đến `K08` và chưa nhận `K09`. `K09` vẫn thuộc `LO-120-B`, do đối tác giữ theo E02 và chưa có bàn giao thay thế.
3. Chưa, vì E06 chỉ tới lúc 14:00. Sau khi nhận và kiểm tra hợp lệ, giữ thời điểm giao 12:00 và thời điểm tiếp nhận 14:00.
4. E07 là dữ liệu ra tuyến phát sinh trước, không phải một lần thu hồi hoặc điều chỉnh bằng chứng giao. Nó không phủ nhận E06.
5. Lần lượt là 3.600.000 đồng, 3.300.000 đồng và 50.000 đồng. 300.000 đồng gắn với `K09` chưa giao không phải thiếu nộp trong đợt này.
6. Tạo lần giao mới cho `K09`, liên kết `VD-B`, phần lô và lô nguồn; ghi nhận người nhận, kết quả, bằng chứng và COD phát sinh theo quy tắc. Giữ nguyên lịch sử lần đầu giao một phần. Nếu sau đó nhận đủ cả 12 kiện, có thể kết luận hàng đã giao đủ, nhưng đối soát tiền chỉ hoàn tất khi mọi khoản, bao gồm chênh lệch cũ, đã được xử lý hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Từ một mã kiện truy được đơn, lô nguồn, phần lô, vận đơn và từng lần giao; không dùng một mã thay thế mọi đối tượng.
- [ ] Phương án chia có tập kiện không trùng, hợp đúng phạm vi nguồn và tổng số lượng cùng đơn vị tính; lô gốc không bị cộng tồn thêm lần nữa.
- [ ] Mỗi thay đổi bên giữ đối chiếu được dự kiến, thực nhận và thiếu/thừa theo đúng bảng kê; kiện chưa nhận không tự chuyển trách nhiệm.
- [ ] Giao một phần nêu rõ kiện đã nhận, kiện còn lại, người đang giữ và bằng chứng theo phạm vi; giao lại tạo lần giao mới.
- [ ] Kiểm thử gửi lại cùng mã/cùng nội dung không tăng hàng hoặc tiền; cùng mã khác nội dung phải hiện xung đột và có luồng xử lý.
- [ ] Kiểm thử bản ra tuyến cũ đến sau bằng chứng giao không làm lùi trạng thái; trường hợp chứng cứ mâu thuẫn không tự chọn bản đến sau.
- [ ] Kiểm thử mất kết nối giữ cả thời điểm phát sinh và tiếp nhận; màn hình trung tâm không khẳng định kết quả từ bản tin chưa tới hoặc thiếu bằng chứng bắt buộc.
- [ ] COD có cột kế hoạch, phải thu theo hàng nhận, thực thu, đã nộp và hai loại chênh lệch thu/nộp; tiền của kiện chưa giao không bị gộp vào thiếu nộp.
- [ ] Điều chuyển hoặc sửa nhầm có người duyệt, lý do, phiên bản, mốc hiệu lực và chứng từ điều chỉnh; bảng kê và kết quả lần giao cũ không bị sửa ngầm.
- [ ] Trạng thái giao hàng và đối soát tiền được chốt riêng; lô có hàng hoàn hợp lệ không bị gọi nhầm là giao đủ.
- [ ] Điểm nhận và đối tác chỉ xem được dữ liệu, COD và bằng chứng thuộc phạm vi cho phép; biết mã kiện không tự mở hồ sơ của điểm khác.

## Kết luận

Theo dõi hàng theo lô khi chia nhiều điểm nhận cần giữ được **quan hệ nguồn và đích, thành phần kiện, sự kiện bàn giao và kết quả từng lần giao**. Trạng thái tổng hợp phải có thể mở xuống chứng cứ, không được làm mất phần chưa giao hoặc nhân đôi hàng sau khi chia.

Khi rà yêu cầu, hãy thử ba câu hỏi: từ một kiện có tìm được đúng điểm nhận và bên đang giữ không; từ lô gốc có đối chiếu đủ mọi phần hàng không; từ tiền COD có giải thích được phần phải thu, đã thu và đã nộp không. Nếu cả ba chưa trả lời được bằng dữ liệu cụ thể, mô hình theo dõi vẫn còn khoảng trống vận hành.

## Tài liệu tham khảo

Ba tài liệu chính thống dưới đây có thể tra theo tên tại cổng tiêu chuẩn GS1 được liên kết. Chúng hỗ trợ chuẩn hóa nhận diện và sự kiện truy vết; quy tắc COD, cho phép nhận một phần và phân quyền trong bài vẫn là giả định nghiệp vụ cần thống nhất riêng, không được suy ra là yêu cầu bắt buộc của GS1.

1. [GS1 EPCIS Standard, Release 2.0 — cổng tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra cấu trúc sự kiện quan sát, quan hệ tập hợp/đóng gói và các mốc thời gian để mô tả kiện qua chia, gom và bàn giao giữa các bên.
2. [GS1 Core Business Vocabulary Standard, Release 2.0 — cổng tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra từ vựng bước nghiệp vụ, tình trạng và ngữ cảnh sự kiện khi thống nhất ý nghĩa dữ liệu với đối tác, thay vì chỉ dịch tên trạng thái.
3. [GS1 General Specifications — cổng tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra quy tắc nhận diện đơn vị logistics, SSCC và nhãn mã vạch; dùng để phân biệt mã đơn vị vật lý với mã lô, đơn hàng hoặc vận đơn nội bộ.
