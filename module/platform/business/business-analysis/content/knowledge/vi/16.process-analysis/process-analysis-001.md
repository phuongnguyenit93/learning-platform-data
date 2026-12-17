# Đo lead time, cycle time, thời gian chờ và tỷ lệ hoàn thành

Một quy trình có thể mất 20 phút để xem xét hồ sơ nhưng khiến người đề nghị chờ vài giờ mới nhận kết quả. Nếu chỉ đo thời gian thực hiện task, Business Analyst (BA) có thể bỏ qua hàng đợi và các lần bổ sung. Nếu chỉ đếm số phiếu đã hoàn tất, BA có thể bỏ qua những phiếu chờ lâu nhất vẫn chưa xong.

Phân tích quy trình cần kết hợp thời lượng và trạng thái hoàn thành, đồng thời nêu rõ điểm bắt đầu, điểm kết thúc, tập hồ sơ và thời điểm chốt dữ liệu. Bài học hướng dẫn đo lead time, cycle time, thời gian chờ và tỷ lệ hoàn thành bằng một bộ dữ liệu duyệt phiếu đề nghị chi.

Các quy ước đo được ghi rõ trong bài để có thể tính lại. Chúng phục vụ thực hành phân tích nghiệp vụ, không phải cam kết thời gian xử lý hoặc chính sách vận hành được suy ra từ tình huống.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định ranh giới đo và đơn vị phân tích trước khi tính chỉ số.
- Phân biệt lead time, cycle time, thời gian thực sự làm việc và thời gian chờ.
- Tính tỷ lệ hoàn thành trên đúng nhóm hồ sơ được theo dõi.
- Xử lý phiếu chưa hoàn thành, dấu thời gian thiếu và dữ liệu phân công sai.
- Dùng số trung bình cùng thông tin về tồn đọng để tránh kết luận lệch.
- Giải thích kết quả theo điểm bàn giao, kiểm soát đầu vào và cấp duyệt.
- Đề xuất cách thu thập dữ liệu bổ sung để đánh giá quy trình sau thay đổi.

## 2. Chốt đơn vị và ranh giới trước khi đo

### 2.1. Một chỉ số phải có định nghĩa có thể tính lại

Trước câu hỏi “trung bình bao lâu?”, cần trả lời:

| Nội dung | Câu hỏi cần chốt |
|---|---|
| Đơn vị phân tích | Một phiếu, một lần gửi lại, một lần phân công hay một task? |
| Phạm vi | Toàn bộ hành trình hay riêng công đoạn xét duyệt? |
| Điểm bắt đầu | Lần gửi đầu, lúc đủ điều kiện, lúc phân công hay lúc thực tế bắt đầu làm? |
| Điểm kết thúc | Hoàn tất quyết định, thanh toán hay một trạng thái khác? |
| Đơn vị thời gian | Phút theo giờ lịch hay phút theo lịch làm việc đã xác định? |
| Nhóm theo dõi | Các phiếu gửi trong kỳ nào hoặc các phiếu hoàn tất trong kỳ nào? |
| Thời điểm chốt | Trạng thái và dữ liệu được quan sát đến lúc nào? |
| Ngoại lệ | Phiếu trả bổ sung, hủy, thiếu dữ liệu hoặc chuyển cấp được xử lý ra sao? |

Không thể so sánh hai con số đều tên “cycle time” nếu một bên đo từ lúc nhận phiếu, bên kia đo từ lúc nhân viên bắt đầu xem xét.

### 2.2. Quy ước phạm vi của bài học

Trong bài thực hành:

- Đơn vị là **một phiếu**, nhận biết bằng mã phiếu. Gửi lại để bổ sung vẫn thuộc cùng phiếu, không tạo một phiếu mới cho mẫu số.
- Lead time toàn trình bắt đầu tại lần gửi đầu và kết thúc khi cấp phù hợp hoàn tất quyết định về phiếu.
- Cycle time được đo riêng cho **công đoạn xét duyệt**, từ thực tế bắt đầu xem xét đến hoàn tất quyết định.
- Hoàn thành nghĩa là có quyết định đã được ghi nhận của cấp phù hợp, chưa bao gồm thanh toán.
- Một quyết định không chấp thuận, nếu là kết quả cuối cùng hợp lệ của cấp phù hợp, vẫn có thể kết thúc công đoạn. Tỷ lệ hoàn thành không phải tỷ lệ đồng ý chi.
- Thời gian trong bộ dữ liệu được tính theo giờ lịch, trong cùng một ngày, với một hệ quy chiếu thời gian.
- Bộ dữ liệu không có phiếu hủy hoặc rút yêu cầu.

Nếu thực tế có hủy hoặc rút yêu cầu, cần xác định cách báo cáo các trạng thái đó trước khi tính. Không tự loại chúng khỏi mẫu số để làm tỷ lệ tốt hơn.

## 3. Lead time: thời gian mà hồ sơ trải qua toàn trình

Theo phạm vi đã chọn:

```text
Lead time của phiếu đã hoàn thành
  = Thời điểm hoàn tất quyết định
    − Thời điểm gửi phiếu lần đầu
```

Lead time gồm nhiều loại thời gian: kiểm tra đầu vào, chờ bổ sung, chờ phân công, chờ người duyệt và công đoạn xét duyệt. Đây là số đo trải nghiệm thời gian của một phiếu qua phạm vi đang xét, không phải tổng số phút nhân viên thực sự làm việc.

Ví dụ, một phiếu gửi lúc 09:00, có quyết định lúc 09:50 thì lead time là 50 phút. Việc người duyệt chỉ xem xét trong 20 phút không làm lead time giảm còn 20 phút.

Nếu phiếu gửi lần đầu lúc 09:00, bổ sung lúc 10:00 và hoàn tất lúc 11:00, không đổi mốc bắt đầu thành 10:00 khi đang đo lead time toàn trình. Đổi mốc như vậy sẽ che mất thời gian bổ sung.

### Phiếu chưa hoàn thành chưa có lead time kết thúc

Tại thời điểm chốt, có thể tính:

```text
Tuổi hồ sơ đang mở
  = Thời điểm chốt − Thời điểm gửi lần đầu
```

Tuổi hồ sơ cho biết phiếu đã tồn tại bao lâu mà chưa kết thúc. Nó không phải lead time cuối cùng. Phiếu còn tiếp tục xử lý có thể có lead time lớn hơn giá trị đang quan sát.

Không gán lead time bằng 0 cho phiếu chưa xong. Cũng không trộn tuổi hồ sơ đang mở vào trung bình lead time đã hoàn tất mà không đổi tên và giải thích phương pháp.

## 4. Cycle time: thời gian từ bắt đầu xử lý đến hoàn tất trong phạm vi đã chọn

Thuật ngữ cycle time có thể được các tổ chức sử dụng với ranh giới khác nhau. Trong bài này, tên đầy đủ là **cycle time công đoạn xét duyệt**:

```text
Cycle time công đoạn xét duyệt
  = Thời điểm hoàn tất quyết định
    − Thời điểm thực tế bắt đầu xem xét
```

Ví dụ, người duyệt bắt đầu lúc 10:00 và hoàn tất lúc 10:25 thì cycle time công đoạn là 25 phút.

Nếu cần đo cycle time của một phạm vi rộng hơn, như từ lần đầu bộ phận xử lý bắt đầu kiểm tra đến hoàn tất, hãy định nghĩa chỉ số khác với ranh giới tương ứng. Không dùng cùng một nhãn để cộng hoặc so sánh những phạm vi khác nhau.

### 4.1. Cycle time không mặc nhiên bằng thời gian làm việc liên tục

Trong 25 phút của ví dụ, người duyệt có thể làm việc:

- 10:00–10:10: đọc và xem xét hồ sơ, 10 phút.
- 10:10–10:15: tạm dừng, 5 phút.
- 10:15–10:25: tiếp tục và ghi nhận quyết định, 10 phút.

Khi đó:

| Chỉ số | Kết quả |
|---|---:|
| Cycle time công đoạn | 25 phút |
| Thời gian thực sự làm việc được ghi nhận | 20 phút |
| Khoảng tạm dừng trong công đoạn | 5 phút |

Chỉ có dấu bắt đầu và hoàn tất chưa đủ để kết luận nhân viên làm việc liên tục trong toàn bộ khoảng đó. Muốn đo thời gian thực sự làm việc, cần dữ liệu về các khoảng hoạt động hoặc một phương pháp quan sát phù hợp.

### 4.2. Thời gian lao động cộng dồn khác thời gian trôi qua

Nếu hai người cùng thực hiện hai task độc lập trong 10 phút, tổng thời gian lao động có thể là 20 người-phút, trong khi thời gian trôi qua của hai nhánh song song là 10 phút.

Không cộng mọi thời lượng task rồi gọi kết quả là lead time. Với công việc chồng lấn, cần đọc quan hệ song song và ranh giới của số đo. Muốn ước lượng tải nhân sự, tổng thời gian lao động có thể hữu ích; muốn biết người đề nghị chờ bao lâu, phải dùng thời gian trôi qua theo hành trình của phiếu.

## 5. Thời gian chờ: làm rõ đang chờ ở đâu và chờ điều gì

Quy trình có thể có nhiều khoảng chờ khác nhau:

| Khoảng chờ | Mốc bắt đầu có thể sử dụng khi được xác nhận | Mốc kết thúc |
|---|---|---|
| Chờ bổ sung chứng từ | Yêu cầu bổ sung được gửi đến người đề nghị | Bản bổ sung được tiếp nhận |
| Chờ phân công sau kiểm tra | Phiếu được xác nhận đủ điều kiện | Phiếu được đưa vào hàng đợi cấp duyệt |
| Chờ tại hàng đợi duyệt | Phiếu được phân công/đưa vào hàng đợi | Người duyệt thực tế bắt đầu xem xét |
| Chờ bên trong công đoạn xét duyệt | Công việc được ghi nhận tạm dừng hoặc chờ đầu vào | Công việc thực tế tiếp tục |

Bài thực hành tập trung đo **chờ tại hàng đợi duyệt**:

```text
Thời gian chờ tại hàng đợi duyệt
  = Thời điểm thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi duyệt
```

Không dùng thời điểm hoàn tất quyết định thay cho thời điểm bắt đầu xem xét. Làm như vậy sẽ cộng cả cycle time công đoạn vào thời gian chờ.

### 5.1. Chờ đã kết thúc và chờ đang diễn ra

- Đã bắt đầu xem xét: có thể tính khoảng chờ kết thúc nếu đủ hai mốc.
- Chưa bắt đầu tại thời điểm chốt: tính tuổi hàng đợi bằng thời điểm chốt trừ thời điểm phân công.
- Đã bắt đầu nhưng thiếu mốc bắt đầu: đây là thiếu dữ liệu, không phải phiếu vẫn đang chờ.

Tuổi hàng đợi không phải 0 và cũng chưa phải khoảng chờ cuối cùng. Cần báo riêng để người đọc biết các phiếu chưa bắt đầu vẫn đang tích lũy thời gian.

### 5.2. Chuyển cấp cần giữ lịch sử

Bài sử dụng mốc vào hàng đợi duyệt lần đầu để đo tổng chờ trước lần thực tế bắt đầu xem xét. Nếu phiếu bị phân công sai rồi sửa cấp **trước khi bất kỳ người duyệt nào bắt đầu**, tổng chờ có thể gồm:

```text
Chờ tổng
  = Thời gian ở hàng đợi sai cấp
    + Thời gian ở hàng đợi đúng cấp trước khi bắt đầu
```

Không đặt lại mốc chờ thành thời điểm sửa cấp rồi làm mất thời gian bị phân công sai.

Nếu đã có người xem xét, sau đó trả lại hoặc chuyển tiếp nhiều lần, cần ghi từng đoạn chờ và đoạn xử lý. Khi đó, khoảng từ lần phân công đầu đến lần bắt đầu cuối cùng không thể mặc nhiên được gọi hoàn toàn là thời gian chờ.

## 6. Ghép các khoảng thời gian mà không đếm trùng

Với một phiếu có chuỗi mốc liên tục như trong bộ thực hành:

```text
Gửi lần đầu      Vào hàng đợi duyệt      Bắt đầu xem xét      Hoàn tất quyết định
     |------------------|----------------------|---------------------|
        Trước hàng đợi       Chờ hàng đợi           Cycle xét duyệt

Lead time toàn trình = toàn bộ khoảng từ gửi lần đầu đến hoàn tất
```

Công thức phân rã của phạm vi này là:

```text
Khoảng trước hàng đợi
  = Thời điểm phân công lần đầu − Thời điểm gửi lần đầu

Lead time
  = Khoảng trước hàng đợi
    + Chờ tại hàng đợi duyệt
    + Cycle time công đoạn xét duyệt
```

“Khoảng trước hàng đợi” là thời gian trôi qua, có thể gồm kiểm tra, bổ sung và chờ. Không gọi toàn bộ khoảng này là thời gian thực sự làm việc.

Công thức đúng khi dùng các mốc tương ứng trên cùng phiếu và không có đoạn bị bỏ sót. Trong bộ thực hành, việc sửa cấp diễn ra trước lúc bắt đầu xem xét, nên thời gian sửa cấp vẫn nằm trong khoảng chờ tổng.

Không áp dụng máy móc công thức “lead time = cycle time + mọi thời gian chờ” cho mọi tổ chức. Nếu cycle time ở một phạm vi khác đã bao gồm một số khoảng chờ nội bộ, cộng chúng thêm lần nữa sẽ đếm trùng.

Khi lấy trung bình các thành phần, cần dùng cùng tập phiếu có đủ các mốc. Không cộng trung bình lead time của một nhóm với trung bình chờ của một nhóm khác rồi cho rằng chúng phải khớp.

## 7. Tỷ lệ hoàn thành: tử số và mẫu số phải cùng một nhóm

### 7.1. Theo dõi một cohort hồ sơ

Cohort là nhóm hồ sơ được chọn theo một điều kiện chung, chẳng hạn gửi lần đầu trong một khung thời gian. Theo quy ước bài học:

```text
Tỷ lệ hoàn thành của cohort tại thời điểm chốt
  = Số phiếu trong cohort đã hoàn thành không muộn hơn thời điểm chốt
    / Tổng số phiếu duy nhất thuộc cohort
    × 100%
```

Mẫu số không chỉ gồm phiếu hợp lệ hoặc đã được phân công, trừ khi tên và định nghĩa chỉ số nói rõ đang đo nhóm đó. Phiếu sai đầu vào hoặc chờ bổ sung vẫn thuộc cohort gửi ban đầu trong bài này.

Phiếu được gửi lại nhiều lần vẫn chỉ đếm một lần theo mã phiếu. Việc quay lại bổ sung không làm reset ngày vào cohort.

### 7.2. Không lấy số ra và số vào bất kỳ để gọi là tỷ lệ hoàn thành cohort

Giả sử trong một ngày có 8 phiếu mới và 10 phiếu hoàn tất. Một phần phiếu hoàn tất có thể đã đến từ ngày trước. Tỷ số 10/8 = 125% mô tả quan hệ số ra với số vào của ngày đó, không phải tỷ lệ hoàn thành của 8 phiếu mới.

Cần phân biệt:

| Chỉ số | Câu hỏi trả lời |
|---|---|
| Tỷ lệ hoàn thành cohort | Trong nhóm phiếu đã chọn, bao nhiêu phiếu đã kết thúc tại thời điểm chốt? |
| Số phiếu hoàn tất trong kỳ | Có bao nhiêu kết quả hoàn tất được tạo trong cửa sổ quan sát? |
| Thông lượng theo thời gian | Trung bình có bao nhiêu phiếu hoàn tất trên một đơn vị thời gian của phạm vi đã xác định? |
| Số phiếu đang mở | Còn bao nhiêu phiếu chưa hoàn thành tại thời điểm chốt? |

Không đổi mẫu số hoặc nhóm hồ sơ giữa các kỳ mà vẫn giữ nguyên tên chỉ số. Nếu cohort vừa mới được tạo, tỷ lệ thấp tại thời điểm chốt sớm chưa đủ để kết luận năng lực xử lý giảm.

### 7.3. Hoàn thành khác với đạt thời hạn

Một phiếu có thể hoàn thành nhưng chậm so với một cam kết đã được xác nhận. Ngược lại, phiếu chưa hoàn thành vẫn có thể còn trong thời hạn.

Tình huống bài học không cung cấp SLA hoặc mức mục tiêu. Vì vậy, các số phút chờ không được tự chuyển thành kết luận “vi phạm SLA”. Muốn đo tỷ lệ đúng hạn cần thêm thời hạn, lịch tính và quy tắc áp dụng.

## 8. Gắn phép đo với quy tắc đầu vào và cấp duyệt

Dữ kiện nghiệp vụ bắt buộc:

1. Kiểm tra số tiền phải là số nguyên dương trước. Số 0, số âm hoặc có phần thập phân không hợp lệ; không làm tròn để vượt kiểm tra.
2. Phiếu có số tiền hợp lệ nhưng thiếu chứng từ phải được trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt, bao gồm đúng 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Bài thực hành giả định kế toán tiếp nhận kiểm tra, phân công; phiếu sai số tiền được trả sửa và phiếu thiếu chứng từ được bổ sung rồi kiểm tra lại. Các giả định trách nhiệm này không bổ sung chính sách ủy quyền, thanh toán hoặc danh mục chứng từ bắt buộc.

Để đo chất lượng định tuyến:

```text
Tỷ lệ sai cấp
  = Số phiếu đủ điều kiện bị phân công sai ở lần phân công đầu
    / Số phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Chỉ số này có mẫu số khác tỷ lệ hoàn thành cohort:

- Tỷ lệ hoàn thành trong bài xét toàn bộ phiếu duy nhất đã gửi trong cohort.
- Tỷ lệ sai cấp xét phiếu đủ điều kiện đã có lần phân công đầu.
- Sửa cấp về sau không xóa lỗi phân công đầu.
- Phiếu chưa đủ điều kiện nhưng đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số tỷ lệ sai cấp này.
- Mẫu số bằng 0 thì tỷ lệ chưa xác định, không báo 0%.

Số tiền và kết quả chứng từ phải gắn với thời điểm phân công liên quan. Không dùng một phiên bản dữ liệu được sửa về sau để đánh giá ngược một lần phân công cũ mà không xét lịch sử.

## 9. Bộ dữ liệu thực hành

### 9.1. Phạm vi quan sát

Cohort gồm các phiếu gửi lần đầu trong khoảng **[09:00, 10:00)** của cùng một ngày. Dấu ngoặc này nghĩa là gồm 09:00, không gồm 10:00. Chốt trạng thái lúc **12:00**; hoàn tất đúng 12:00 được tính là đã hoàn thành tại mốc chốt.

Mọi thời điểm tính theo giờ lịch trong cùng ngày. Các mã khác nhau là các phiếu độc lập. Không có phiếu từ cohort khác trong bảng.

### 9.2. Dữ liệu lần gửi đầu

| Mã phiếu | Gửi lần đầu | Số tiền, đồng | Chứng từ tại lần gửi đầu | Ghi chú |
|---|---|---:|---|---|
| P01 | 09:00 | 19.000.000 | Đủ | Đầu vào hợp lệ |
| P02 | 09:05 | 20.000.000 | Đủ | Có dữ liệu hai khoảng làm việc khi xem xét |
| P03 | 09:10 | 20.000.000 | Thiếu | Bổ sung được tiếp nhận lúc 10:00, sau đó kiểm tra lại |
| P04 | 09:20 | 12.000.000 | Đủ | Chưa bắt đầu xem xét tại 12:00 |
| P05 | 09:30 | 0 | Chưa kiểm tra | Bị trả sửa số tiền; chưa gửi lại tại 12:00 |
| P06 | 09:40 | 25.000.000 | Đủ | Phân công sai rồi sửa trước khi bắt đầu xem xét |
| P07 | 09:45 | 21.000.000 | Đủ | Đã bắt đầu nhưng thiếu dấu thời gian bắt đầu |

P05 không qua được kiểm tra số tiền nên chưa đánh giá chứng từ. Không hiểu “chưa kiểm tra” là “thiếu”.

Với P03, thời điểm 10:00 chỉ cho biết bản bổ sung được tiếp nhận. Chưa có đủ mốc để tách toàn bộ thời gian trước đó thành kiểm tra, chờ người đề nghị hay thao tác bổ sung. Không tự gán toàn bộ khoảng trước hàng đợi của P03 cho một loại công việc.

### 9.3. Dữ liệu phân công và xét duyệt

| Mã | Phân công lần đầu | Cấp nhận lần đầu | Bắt đầu xem xét | Hoàn tất quyết định | Trạng thái tại 12:00 |
|---|---|---|---|---|---|
| P01 | 09:10 | Trưởng bộ phận | 09:30 | 09:50 | Hoàn thành |
| P02 | 09:15 | Giám đốc | 10:00 | 10:25 | Hoàn thành |
| P03 | 10:10 | Giám đốc | 10:30 | 11:00 | Hoàn thành |
| P04 | 09:30 | Trưởng bộ phận | Chưa bắt đầu | Chưa có | Đang chờ duyệt |
| P05 | Chưa phân công | Chưa có | Chưa có | Chưa có | Đang chờ sửa số tiền |
| P06 | 09:50 | Trưởng bộ phận | 10:20 | 10:50 | Hoàn thành; đã sửa cấp |
| P07 | 09:55 | Giám đốc | Đã bắt đầu, thiếu thời điểm | Chưa có | Đang xem xét; thiếu dữ liệu |

Tại thời điểm phân công, P01, P02, P03, P04, P06 và P07 đều có số tiền hợp lệ và đủ chứng từ. P03 đã hoàn tất bổ sung và kiểm tra lại trước 10:10.

P06 được sửa sang giám đốc lúc **10:00**. Trước 10:20 chưa có người duyệt nào thực tế bắt đầu xem xét; giám đốc bắt đầu lúc 10:20 và hoàn tất lúc 10:50. Như vậy, thời gian 09:50–10:20 là chờ trước lần bắt đầu xem xét thực tế, gồm cả đoạn sai cấp.

P02 có hai khoảng làm việc được ghi nhận: **10:00–10:10** và **10:15–10:25**. Ngoài các mốc được nêu, không giả định có dữ liệu thời gian thực sự làm việc cho các phiếu khác.

## 10. Thực hành

Phần này chỉ chứa yêu cầu. Hãy tự tính trước khi đọc phần tự đối chiếu.

### Bài 1. Đo thời lượng cho phiếu đã hoàn thành

Với mỗi phiếu đã hoàn thành và có đủ mốc, tính:

1. Lead time từ lần gửi đầu đến quyết định.
2. Khoảng trước hàng đợi từ lần gửi đầu đến phân công lần đầu.
3. Chờ tại hàng đợi từ phân công lần đầu đến thực tế bắt đầu xem xét.
4. Cycle time công đoạn xét duyệt.
5. Kiểm tra các thành phần có cộng lại đúng lead time theo ranh giới đã định nghĩa không.

Riêng P06, tính thêm thời gian ở hàng đợi sai cấp và ở hàng đợi giám đốc trước khi bắt đầu.

### Bài 2. Tổng hợp mà không bỏ quên phiếu đang mở

Yêu cầu:

1. Tính trung bình lead time, chờ hàng đợi, cycle time và khoảng trước hàng đợi trên cùng tập phiếu hoàn thành có đủ dữ liệu.
2. Tính trung vị lead time trên tập đó.
3. Báo số phiếu đang mở, trạng thái, tuổi hồ sơ và tuổi hàng đợi nếu xác định được.
4. Nêu tại sao P07 không thể được tính là phiếu vẫn đang chờ, cũng không thể gán thời gian chờ bằng 0.
5. Dùng dữ liệu của P02 để tính thời gian thực sự làm việc và so sánh với cycle time.

### Bài 3. Tính tỷ lệ hoàn thành và sai cấp

Yêu cầu:

1. Tính tỷ lệ hoàn thành cohort tại 12:00.
2. Xác định mẫu số tỷ lệ sai cấp, phiếu sai và tỷ lệ.
3. Giải thích vì sao P05 thuộc mẫu số tỷ lệ hoàn thành nhưng không thuộc mẫu số tỷ lệ sai cấp.
4. Giải thích vì sao P06 vẫn bị tính sai cấp dù đã sửa.
5. Nếu một hệ thống đếm cả lần bổ sung của P03 thành một phiếu mới, chỉ ra ảnh hưởng đến mẫu số và lead time.

### Bài 4. Đọc một kết luận chưa đủ căn cứ

Một báo cáo viết:

> “Lead time trung bình dưới 80 phút nên toàn bộ phiếu được xử lý nhanh. P04 chưa bắt đầu nên có thời gian chờ 0 phút. P07 đã bắt đầu nên cũng coi là chờ 0 phút. P06 đã sửa cấp nên quy trình không có lỗi sai cấp.”

Hãy sửa từng nhận định bằng dữ liệu và định nghĩa chỉ số. Nêu thêm dữ liệu cần thu thập trước khi kết luận quy trình đáp ứng một mức thời gian cam kết.

## 11. Tự đối chiếu

### Đối chiếu Bài 1

Có bốn phiếu hoàn thành và đủ mốc: P01, P02, P03, P06.

| Phiếu | Lead time | Trước hàng đợi | Chờ hàng đợi | Cycle xét duyệt |
|---|---:|---:|---:|---:|
| P01 | 50 phút | 10 phút | 20 phút | 20 phút |
| P02 | 80 phút | 10 phút | 45 phút | 25 phút |
| P03 | 110 phút | 60 phút | 20 phút | 30 phút |
| P06 | 70 phút | 10 phút | 30 phút | 30 phút |

Ví dụ P03:

```text
Lead time = 11:00 − 09:10 = 110 phút
Trước hàng đợi = 10:10 − 09:10 = 60 phút
Chờ hàng đợi = 10:30 − 10:10 = 20 phút
Cycle xét duyệt = 11:00 − 10:30 = 30 phút

60 + 20 + 30 = 110 phút
```

P03 có khoảng trước hàng đợi lớn nhất trong bốn phiếu này. Chỉ từ bảng chưa thể phân bổ đủ 60 phút đó cho thao tác kiểm tra, chờ bổ sung và thao tác của người đề nghị; cần thêm các mốc tương ứng.

Với P06:

- Hàng đợi sai cấp: 09:50–10:00, **10 phút**.
- Hàng đợi giám đốc trước bắt đầu: 10:00–10:20, **20 phút**.
- Tổng chờ trước xem xét: **30 phút**.
- Lead time: 10:50–09:40, **70 phút**.

Nếu chỉ lấy 10:00–10:20, báo cáo chỉ phản ánh đoạn chờ ở cấp đúng và bỏ mất 10 phút do phân công sai. Có thể báo hai đoạn riêng, nhưng không đổi tên đoạn 20 phút thành tổng chờ của phiếu.

### Đối chiếu Bài 2

Các trung bình dùng cùng bốn phiếu:

| Chỉ số | Phép tính, phút | Trung bình |
|---|---|---:|
| Lead time | (50 + 80 + 110 + 70) / 4 | 77,5 phút |
| Trước hàng đợi | (10 + 10 + 60 + 10) / 4 | 22,5 phút |
| Chờ hàng đợi | (20 + 45 + 20 + 30) / 4 | 28,75 phút |
| Cycle xét duyệt | (20 + 25 + 30 + 30) / 4 | 26,25 phút |

Tổng các trung bình thành phần là **22,5 + 28,75 + 26,25 = 77,5 phút**, khớp vì cùng dùng bốn phiếu, cùng ranh giới và đủ mốc.

Lead time sắp tăng dần là 50, 70, 80, 110 phút. Trung vị là **(70 + 80) / 2 = 75 phút**. Mẫu chỉ có bốn phiếu hoàn thành, vì vậy không nên dùng một giá trị trung bình hoặc trung vị để mô tả chắc chắn toàn bộ biến thiên của quy trình.

Ba phiếu còn mở:

| Phiếu | Trạng thái tại 12:00 | Tuổi hồ sơ từ lần gửi đầu | Thông tin hàng đợi |
|---|---|---:|---|
| P04 | Chưa bắt đầu xem xét | 160 phút | Đang chờ từ 09:30; tuổi hàng đợi 150 phút |
| P05 | Chờ sửa số tiền | 150 phút | Chưa được phân công; không nằm trong hàng đợi duyệt |
| P07 | Đã bắt đầu, chưa hoàn tất | 135 phút | Đã rời trạng thái chưa bắt đầu nhưng thiếu mốc để tính chờ kết thúc |

P04 đã tồn tại 160 phút, nhiều hơn lead time lớn nhất của bốn phiếu hoàn thành đang quan sát. Điều này cho thấy chỉ đọc trung bình của nhóm đã xong có thể che mất hồ sơ chờ lâu.

P07 có trạng thái đã bắt đầu nên không được báo là đang chờ bắt đầu. Tuy nhiên, thiếu thời điểm thực tế bắt đầu khiến chưa tính được khoảng chờ và cycle time kết thúc. Gán 0 sẽ tạo dữ liệu giả.

Với P02:

```text
Thực sự làm việc = 10 phút + 10 phút = 20 phút
Cycle xét duyệt = 10:25 − 10:00 = 25 phút
Tạm dừng bên trong = 5 phút
```

Không suy ra thời gian thực sự làm việc của các phiếu khác chỉ từ cycle time của chúng.

### Đối chiếu Bài 3

Cohort có bảy mã phiếu duy nhất. P01, P02, P03 và P06 hoàn thành tại 12:00:

```text
Tỷ lệ hoàn thành cohort = 4 / 7 × 100% ≈ 57,14%
```

Sáu phiếu đủ điều kiện đã có phân công lần đầu là P01, P02, P03, P04, P06 và P07. P06 là một phiếu sai cấp lần đầu vì 25.000.000 đồng phải thuộc giám đốc:

```text
Tỷ lệ sai cấp = 1 / 6 × 100% ≈ 16,67%
```

P05 thuộc cohort vì đã gửi lần đầu trong cửa sổ theo dõi và chưa hoàn thành. P05 không đủ điều kiện và chưa phân công nên không thuộc mẫu số sai cấp. Trong dữ liệu này không có phiếu chưa đủ điều kiện bị phân công; nếu có, cần báo lỗi kiểm soát đầu vào riêng.

P06 được sửa cấp nhưng lần phân công đầu vẫn sai. Xóa lỗi đó sẽ làm mất tín hiệu về thời gian và công sức do định tuyến sai gây ra.

Nếu đếm bản bổ sung P03 như một phiếu mới, mẫu số có thể bị tăng sai từ 7 lên 8. Nếu còn lấy 10:00 làm mốc đầu của P03, lead time bị giảm sai từ 110 xuống 60 phút. Cả hai lỗi làm báo cáo không còn theo đúng đơn vị phiếu và lần gửi đầu đã chốt.

### Đối chiếu Bài 4

Lead time trung bình 77,5 phút chỉ thuộc bốn phiếu đã hoàn thành có đủ mốc. Nó không chứng minh toàn bộ bảy phiếu đều được xử lý nhanh. Cần báo kèm tỷ lệ hoàn thành 57,14%, ba phiếu còn mở và tuổi hồ sơ của chúng.

P04 đang chờ 150 phút tính đến 12:00, chưa có khoảng chờ cuối cùng. Không được ghi bằng 0. P07 đã bắt đầu nhưng thiếu dấu thời gian; cần báo thiếu dữ liệu và bổ sung mốc, không coi thời gian chờ bằng 0.

P06 vẫn là lỗi sai cấp lần đầu, dù đã sửa và hoàn thành. Cần giữ lịch sử để liên hệ lỗi với 10 phút ở hàng đợi sai cấp.

Muốn kết luận đáp ứng cam kết thời gian, cần có mức cam kết đã được xác nhận, phạm vi áp dụng, mốc bắt đầu/kết thúc, lịch tính thời gian và cách xử lý ngoại lệ. Bài chưa cung cấp những nội dung đó nên không đủ căn cứ kết luận đạt hay vi phạm SLA.

## 12. Thiết kế ghi nhận dữ liệu để phép đo đáng tin cậy

BA nên xác định các sự kiện hoặc trường dữ liệu tối thiểu sau:

| Dữ liệu | Mục đích |
|---|---|
| Mã phiếu, phiên bản hoặc lần gửi | Không đếm trùng, không dùng kết quả của bản cũ cho bản mới |
| Gửi lần đầu | Xác định cohort và mốc lead time |
| Kết quả số tiền, chứng từ tại lúc liên quan | Xác định đủ điều kiện trước khi phân công |
| Phân công lần đầu, cấp nhận và thời điểm | Đo sai cấp và mốc vào hàng đợi |
| Các lần chuyển cấp | Giải thích thời gian ở từng nơi mà không xóa lịch sử |
| Trạng thái đã bắt đầu và thời điểm bắt đầu thực tế | Phân biệt đang chờ với thiếu dữ liệu |
| Hoàn tất quyết định và cấp thực hiện | Xác định kết thúc trong phạm vi đo |
| Các khoảng hoạt động/tạm dừng nếu cần | Đo thời gian thực sự làm việc, không suy từ hai mốc đầu/cuối |
| Thời điểm chốt báo cáo | Tái hiện trạng thái và tuổi hồ sơ tại lúc quan sát |

Khi dữ liệu có thời điểm đảo ngược, chẳng hạn bắt đầu trước phân công do lỗi ghi nhận, không tự lấy trị tuyệt đối để tạo ra thời lượng dương. Cần kiểm tra nguồn và ý nghĩa sự kiện. Khi thiếu dữ liệu, báo số lượng thiếu theo từng chỉ số; không âm thầm thay bằng 0 hoặc loại bỏ mà không giải thích.

Nếu phép đo dùng giờ làm việc, phải có lịch làm việc, ngày nghỉ và quy tắc tạm dừng đã chốt. Không lấy thời gian giờ lịch của kỳ này so với thời gian đã loại ngày nghỉ của kỳ khác.

## 13. Từ kết quả đo đến giả thuyết cải tiến

Số đo giúp định vị vấn đề, nhưng chưa tự chứng minh nguyên nhân. P04 đang chờ lâu có thể do tải, lịch làm việc, thiếu người hoặc nguyên nhân khác; cần dữ liệu và khảo sát bổ sung. P03 có nhiều thời gian trước hàng đợi, nhưng không thể quy toàn bộ cho người đề nghị chỉ từ mốc tiếp nhận bổ sung.

Có thể ghi các giả thuyết kiểm tra:

| Quan sát | Giả thuyết cần xác minh | Dữ liệu hoặc khảo sát tiếp theo |
|---|---|---|
| P04 chưa bắt đầu sau 150 phút trong hàng đợi | Có tắc nghẽn tại cấp duyệt hoặc cách nhận việc | Số phiếu chờ theo thời gian, năng lực xử lý, lịch và cách phân công |
| P03 mất 60 phút trước hàng đợi | Kiểm tra hoặc bổ sung có thể kéo dài hành trình | Mốc yêu cầu bổ sung, tiếp nhận, kiểm tra lại và thời gian thực hiện |
| P06 đi sai cấp rồi sửa | Quy tắc hoặc thao tác phân công có sai sót | Giá trị đầu vào, quy tắc đã áp dụng, lịch sử người/hệ thống phân công |
| P07 thiếu mốc bắt đầu | Cơ chế ghi nhận chưa đầy đủ | Cách phát sinh sự kiện bắt đầu và tỷ lệ thiếu theo nguồn |

Khi đánh giá sau thay đổi, giữ cùng định nghĩa, phạm vi và cách chọn cohort. Cần xem cả chất lượng phân công lẫn thời lượng, tỷ lệ hoàn thành và tồn đọng. Giảm thời gian trung bình của phiếu đã xong mà tăng phiếu đang chờ không đủ để kết luận quy trình đã tốt hơn.

Một báo cáo hữu ích nên nêu rõ số phiếu quan sát, tập đã dùng cho mỗi phép tính, mức dữ liệu thiếu và các giả thuyết còn cần xác minh. Nhờ đó, bên nghiệp vụ và nhóm triển khai có thể thảo luận về cùng một hành vi thực tế của quy trình.
