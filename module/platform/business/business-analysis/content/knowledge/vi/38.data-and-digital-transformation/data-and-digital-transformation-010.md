# Theo dõi chất lượng dữ liệu và kết quả sau khi đưa vào vận hành

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt chất lượng dữ liệu đầu vào, chất lượng luồng dữ liệu báo cáo và kết quả nghiệp vụ sau số hóa.
- Định nghĩa chỉ số có đơn vị quan sát, tử số, mẫu số, thời điểm chốt và người chịu trách nhiệm rõ ràng.
- Theo dõi thời gian chờ cùng tỷ lệ sai cấp duyệt mà không làm biến mất các phiếu đang tồn.
- Đọc một báo cáo sau triển khai, nhận diện kết luận chưa đủ bằng chứng và đề xuất hành động có thể nghiệm thu.

Trong phân tích nghiệp vụ, đưa hệ thống vào vận hành không phải điểm kết thúc của yêu cầu. BA cần kiểm tra xem quy tắc có thực sự được thực thi, dữ liệu có phản ánh đúng hoạt động và thay đổi có tạo ra giá trị như đã cam kết hay không.

## 1. Ba câu hỏi không nên gộp thành một

Giả sử doanh nghiệp chuyển phiếu đề nghị chi từ email sang hệ thống duyệt điện tử. Một bảng điều khiển hiển thị thời gian chờ giảm. Điều đó chưa đủ để kết luận dự án thành công.

| Câu hỏi | Ví dụ bằng chứng | Sai lầm nếu chỉ nhìn một mặt |
|---|---|---|
| Đầu vào có dùng được không? | Số tiền hợp lệ, chứng từ được xác nhận, mã phiếu không trùng | Tưởng hệ thống chậm trong khi nhiều phiếu chưa đủ điều kiện xử lý |
| Báo cáo có đáng tin không? | Sự kiện đầy đủ, loại trùng đúng, mốc thời gian hợp lý, số lượng khớp nguồn | Tưởng khối lượng tăng vì một sự kiện bị nhận hai lần |
| Quy trình tạo ra kết quả gì? | Chờ ít hơn, ít chuyển sai cấp, ít xử lý lại, vẫn giữ kiểm soát | Tưởng nhanh hơn là tốt trong khi phiếu được đưa sai người duyệt |

Một phiếu có số tiền bằng 0 được hệ thống từ chối đúng cách là **đầu vào không đạt nhưng kiểm soát hoạt động đúng**. Ngược lại, phiếu hoàn toàn hợp lệ nhưng bị chuyển sai cấp là **lỗi thực thi nghiệp vụ**, không phải lỗi số tiền.

Tương tự, một trường trống chưa chắc là lỗi dữ liệu. Phiếu đang chờ chưa có thời điểm bắt đầu xử lý là trạng thái bình thường. Phiếu đã bắt đầu xử lý nhưng không có thời điểm bắt đầu mới là dấu hiệu cần điều tra.

## 2. Khóa lại quy tắc nghiệp vụ trước khi đo

Tình huống xuyên suốt bài học dùng tiền Việt Nam, đơn vị đồng. Quy tắc xử lý theo đúng thứ tự sau:

1. Kiểm tra số tiền là **số nguyên dương**. Nếu không đạt, báo lỗi số tiền và không chọn cấp duyệt.
2. Với số tiền hợp lệ, kiểm tra chứng từ. Nếu thiếu, trả lại để bổ sung và chưa chọn cấp duyệt.
3. Chỉ khi số tiền hợp lệ và đủ chứng từ:
   - Dưới `20000000` đồng: trưởng bộ phận duyệt.
   - Từ `20000000` đồng: giám đốc duyệt.

| Số tiền | Chứng từ | Kết quả mong đợi |
|---|---|---|
| 0, số âm, số có phần thập phân hoặc không phải số | Bất kỳ | Báo lỗi số tiền; không phân cấp |
| Số nguyên dương | Thiếu | Trả bổ sung; không phân cấp |
| Số nguyên dương nhỏ hơn 20 triệu | Đủ | Trưởng bộ phận |
| Số nguyên dương từ 20 triệu | Đủ | Giám đốc |

Không được kiểm tra mức tiền rồi tự chọn người duyệt cho phiếu thiếu chứng từ. Mốc **đúng 20 triệu** thuộc giám đốc. Chuyển một phiếu dưới 20 triệu lên giám đốc vẫn là sai so với quy tắc đang xét, trừ khi có một quy tắc ngoại lệ được phê duyệt riêng.

BA nên gắn phiên bản quy tắc với dữ liệu vận hành. Khi quy tắc thay đổi, việc đối chiếu phải dùng phiên bản có hiệu lực tại thời điểm phân cấp, không dùng mặc định phiên bản mới nhất.

## 3. Thiết kế dữ liệu đo lường trước ngày vận hành

### 3.1. Chọn đúng đơn vị quan sát

Ba loại bản ghi thường bị nhầm lẫn:

- **Phiếu:** một yêu cầu nghiệp vụ, nhận diện bằng `request_id`.
- **Lần xử lý:** một lần gửi lại, vào hàng chờ hoặc chuyển cấp, có `attempt_id`.
- **Sự kiện:** một thông báo về thay đổi, có `event_id`.

Một phiếu gửi bổ sung hai lần vẫn là một phiếu, nhưng có thể có nhiều lần xử lý và nhiều sự kiện. Không lấy số dòng sự kiện làm số phiếu.

Nếu nhận lại cùng một `event_id` và cùng nội dung, kho tiếp nhận có thể giữ cả hai bản để truy vết, nhưng lớp tính toán chỉ áp dụng tác động nghiệp vụ một lần. Nếu cùng mã sự kiện nhưng khác nội dung, cần đưa vào danh sách xung đột để điều tra, không tùy ý giữ bản cuối.

### 3.2. Các trường tối thiểu cho tình huống

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Nhận diện | request_id, attempt_id, event_id | Đếm đúng đơn vị, truy vết và loại gửi trùng |
| Điều kiện | amount_vnd, documents_complete | Tái tính kết quả theo quy tắc |
| Quy tắc | rule_version | Biết phiên bản nào phải được áp dụng |
| Phân cấp | routed_tier, routed_at | So sánh cấp thực tế với cấp mong đợi |
| Thời gian | received_at, ready_at, review_started_at | Tách thời gian bổ sung khỏi thời gian chờ duyệt |
| Trạng thái | status, status_reason | Giải thích vì sao thiếu mốc thời gian |
| Luồng báo cáo | occurred_at, ingested_at, source_system | Phân biệt lúc việc xảy ra với lúc báo cáo nhận được |

Trong bài này, `ready_at` là lúc hệ thống xác nhận phiếu đủ điều kiện và đưa vào hàng chờ duyệt lần đầu. `review_started_at` là lúc người xử lý bắt đầu xem xét lần đầu, không phải lúc duyệt xong.

Vì vậy:

```text
Thời gian chờ bắt đầu xử lý = review_started_at - ready_at
Tuổi chờ của phiếu chưa bắt đầu = thời điểm chốt báo cáo - ready_at
```

Đây không phải thời gian từ lúc gửi phiếu đến lúc hoàn tất, cũng không phải thời gian thao tác của người duyệt. Nếu muốn đo thời gian chờ qua nhiều lần chuyển hàng đợi, phải ghi từng cặp vào hàng đợi/bắt đầu xử lý rồi cộng theo lần xử lý. Không suy ra chỉ số đó từ hai mốc của lần đầu.

### 3.3. Làm rõ đồng hồ và phạm vi

Một hợp đồng đo lường cần trả lời ít nhất:

- Ngày báo cáo theo múi giờ nào? Dữ liệu lưu và chuyển đổi ra sao?
- Đo phút liên tục hay chỉ tính trong giờ làm việc?
- Phiếu thuộc kỳ theo ngày nhận, ngày đủ điều kiện hay ngày hoàn tất?
- Có tính phiếu gửi lại, phiếu thử nghiệm và phiếu hủy không?
- Chốt lúc nào? Sự kiện đến muộn sẽ làm thay đổi số đã công bố thế nào?

Ví dụ: cohort là nhóm phiếu đủ điều kiện lần đầu trong ngày theo giờ Việt Nam; thời gian chờ tính bằng phút liên tục; chốt lúc 12:00; phiếu chưa bắt đầu được đưa vào tồn chờ, không gán thời gian chờ bằng 0.

Lưu thời gian có thông tin múi giờ hoặc chuẩn hóa về UTC và hiển thị theo múi giờ nghiệp vụ. Không trừ trực tiếp hai chuỗi thời gian không rõ múi giờ.

## 4. Bộ chỉ số tối thiểu: chất lượng, kiểm soát và giá trị

### 4.1. Chỉ số chất lượng dữ liệu

| Khía cạnh | Phép kiểm tra trong tình huống | Lưu ý diễn giải |
|---|---|---|
| Hợp lệ | amount_vnd là số nguyên lớn hơn 0 | Cho biết chất lượng đầu vào; chưa chứng minh số tiền đúng với chứng từ |
| Đầy đủ | Phiếu hợp lệ có xác nhận đủ chứng từ | Phân biệt thiếu chứng từ thực tế với mất trường dữ liệu khi truyền |
| Duy nhất | Số bản nhận thừa do trùng event_id | Đếm bản thừa, không đếm toàn bộ nhóm trùng là bản thừa |
| Nhất quán | Trạng thái đã bắt đầu phải có review_started_at | Trạng thái chờ được phép chưa có mốc này |
| Kịp thời | ingested_at - occurred_at | Đo độ trễ báo cáo, không phải thời gian chờ nghiệp vụ |
| Chính xác | Giá trị, chứng từ và cấp duyệt khớp bằng chứng nguồn | Cần đối chiếu nguồn hoặc lấy mẫu có kiểm soát |

Một giá trị vượt qua kiểm tra kiểu dữ liệu vẫn có thể sai thực tế. Ví dụ `12000000` là số nguyên dương, nhưng nếu chứng từ thể hiện `1200000` thì không chính xác. Không gọi kiểm tra định dạng là kiểm tra tính chính xác.

### 4.2. Viết công thức có mẫu số rõ ràng

Các công thức sau là định nghĩa dùng trong bài:

```text
Tỷ lệ số tiền hợp lệ
= Số phiếu có số tiền là số nguyên dương / Tổng phiếu tiếp nhận duy nhất

Tỷ lệ đủ chứng từ trong nhóm tiền hợp lệ
= Số phiếu tiền hợp lệ và đủ chứng từ / Số phiếu tiền hợp lệ

Tỷ lệ phân cấp lần đầu sai
= Số phiếu đủ điều kiện có cấp phân lần đầu khác cấp mong đợi
  / Số phiếu đủ điều kiện đã được phân cấp lần đầu

Tỷ lệ bản sự kiện nhận thừa
= (Số bản nhận thô - Số sự kiện duy nhất sau xác minh)
  / Số bản nhận thô
```

Không đưa phiếu bị từ chối số tiền hoặc trả bổ sung vào mẫu số của tỷ lệ sai cấp ở trên. Tuy nhiên, nếu hệ thống vẫn phân cấp cho những phiếu đó, phải ghi nhận **vi phạm điều kiện trước phân cấp** bằng một chỉ số kiểm soát riêng. Không để lựa chọn mẫu số làm lỗi này biến mất.

Tỷ lệ phân cấp lần đầu sai cũng không phát hiện mọi lỗi ở các lần chuyển tiếp theo. Trong vận hành thật, cần thêm phép kiểm tra mọi sự kiện phân cấp và báo riêng số phiếu có ít nhất một lần phân cấp sai.

Mẫu số bằng 0 phải hiển thị “không có dữ liệu đủ điều kiện”, không hiển thị 0% như thể đã kiểm chứng không có lỗi.

### 4.3. Không đo tốc độ chỉ bằng trung bình

Bộ theo dõi thời gian chờ nên hiển thị cùng nhau:

- Số phiếu đủ điều kiện, số đã bắt đầu, số còn chờ.
- Trung vị hoặc trung bình và P90 của nhóm đã bắt đầu.
- Tuổi chờ lớn nhất và số phiếu còn chờ vượt ngưỡng.
- Phân nhóm theo cấp duyệt, đơn vị và loại phiếu nếu đủ số quan sát.

P90 mô tả vùng chờ lâu trong dữ liệu đã quan sát. Phải thống nhất cách tính; bài thực hành dùng cách **nearest-rank**: sắp tăng dần và lấy giá trị ở vị trí `ceil(0,9 × n)`, tính vị trí từ 1.

Không loại phiếu đang tồn khỏi bức tranh tổng thể chỉ vì chúng chưa có thời gian chờ hoàn chỉnh. Báo cáo về nhóm đã bắt đầu có thể rất đẹp trong khi những phiếu khó nhất vẫn nằm trong hàng đợi.

### 4.4. Gắn chỉ số với một quyết định

Ví dụ ngưỡng dưới đây chỉ là quy ước giả lập để học cách thiết kế giám sát, không phải chuẩn chung:

| Chỉ số | Ngưỡng ví dụ | Quyết định và chủ trì |
|---|---|---|
| Phiếu bị phân sai cấp | Chỉ cần 1 phiếu | Chủ quy trình xác minh, xử lý phiếu bị ảnh hưởng và phối hợp kỹ thuật chặn lỗi |
| Phiếu chưa đủ điều kiện vẫn được phân cấp | Chỉ cần 1 phiếu | Điều tra kiểm soát đầu vào; không chờ hết kỳ báo cáo |
| Phiếu đang chờ quá 120 phút | Chỉ cần 1 phiếu | Điều phối nghiệp vụ rà soát hàng chờ và năng lực xử lý |
| Độ trễ luồng báo cáo | Vượt 15 phút | Nhóm dữ liệu kiểm tra luồng nhận; gắn nhãn báo cáo chưa cập nhật |
| Tỷ lệ tiền hợp lệ giảm | Giảm trên 5 điểm phần trăm so với nền tương đương | BA cùng đơn vị nhập liệu tìm nguyên nhân trước khi đề xuất thay đổi |

Từ 95% xuống 89% là giảm **6 điểm phần trăm**, không phải giảm 6% tương đối. Mỗi cảnh báo cần người nhận, hạn phản hồi, bằng chứng kèm theo và điều kiện đóng. Không tạo chỉ số chỉ để tô màu bảng điều khiển.

## 5. Bảo đảm báo cáo không “đúng công thức, sai dữ liệu”

Một luồng theo dõi đơn giản có thể gồm:

```text
Nguồn nghiệp vụ
    → Lưu bản nhận thô để truy vết
    → Kiểm tra cấu trúc, mã sự kiện, thời gian và phiên bản quy tắc
    → Tạo tập chuẩn hóa, loại trùng tác động
    → Đối soát số lượng và trạng thái
    → Tính chỉ số, công bố thời điểm cập nhật
    → Tạo cảnh báo có người xử lý
```

Các điểm kiểm soát quan trọng:

1. **Lưu dấu vết, không xóa lỗi để làm đẹp tỷ lệ.** Bản bị loại khỏi tính toán phải có lý do và liên kết về bản nguồn. Giới hạn quyền xem thông tin nhạy cảm; bảng điều khiển tổng hợp thường không cần đính kèm chứng từ.
2. **Đối soát hai chiều.** Tìm phiếu có ở nguồn nhưng thiếu trong báo cáo, và phiếu có ở báo cáo nhưng không thấy ở nguồn. So sánh trong cùng cửa sổ thời gian và cùng quy tắc lọc.
3. **Không đồng nhất thứ tự nhận với thứ tự nghiệp vụ.** Sự kiện đến muộn có thể bổ sung mốc thời gian trước đó. Dùng thời điểm nghiệp vụ và quy tắc chuyển trạng thái đã thống nhất; không tùy tiện ghi đè trạng thái bằng bản nhận cuối.
4. **Công bố độ tươi của dữ liệu.** Có thể hiển thị “cập nhật đến…” và trạng thái tạm tính. Một bảng chưa nhận đủ dữ liệu không được dùng để kết luận không có vi phạm.
5. **Kiểm tra cả tổng và từng nhóm.** Tổng số phiếu khớp chưa bảo đảm từng phiếu hoặc từng cấp duyệt khớp.
6. **Tách thiếu dữ liệu khỏi không áp dụng.** Không có cấp duyệt ở phiếu bị trả bổ sung là đúng; không có cấp ở phiếu đã xác nhận được đưa vào hàng chờ là bất thường.

Nếu phải sửa dữ liệu lịch sử, cần giữ bản gốc, lý do, người cho phép, thời điểm sửa và phạm vi tính lại. BA không nên đề nghị sửa thẳng số liệu báo cáo mà không xử lý nguồn hoặc nguyên nhân.

## 6. Đánh giá kết quả sau thay đổi mà không kết luận quá sớm

### 6.1. Lập đường cơ sở

Đường cơ sở là kết quả trước thay đổi, được đo bằng định nghĩa có thể so sánh với giai đoạn sau. Với quy trình duyệt, nên ghi:

- Khối lượng phiếu và tỷ trọng từng cấp duyệt.
- Mức độ đủ chứng từ, số vòng bổ sung.
- Thời gian chờ và tồn chờ.
- Tỷ lệ sai cấp, số lần xử lý lại.
- Nguồn đo, độ đầy đủ và giới hạn của dữ liệu.

Nếu trước đây chỉ đo giờ làm việc còn sau triển khai đo phút liên tục, hai số chưa thể so trực tiếp. Nếu giai đoạn sau có nhiều phiếu giám đốc hơn, tổng thời gian chờ tăng có thể do cơ cấu khác chứ chưa chắc hệ thống kém đi.

### 6.2. Đọc kết quả theo bốn lớp

1. **Dữ liệu đủ tin cậy chưa?** Kiểm tra sự kiện thiếu, trùng và trễ trước.
2. **Thực thi đúng quy tắc chưa?** Kiểm tra điều kiện đầu vào, mức tiền biên và cấp thực tế.
3. **Tốc độ và công sức thay đổi ra sao?** So sánh nhóm tương đương, hiển thị cả tồn chờ.
4. **Giá trị ròng có đạt không?** Cân nhắc lợi ích cùng chi phí vận hành, xử lý lại và rủi ro kiểm soát.

Ví dụ trung bình trước triển khai là 60 phút, sau triển khai là 42 phút:

```text
Mức giảm tương đối quan sát được = (60 - 42) / 60 = 30%
```

Câu nói đúng là “trung bình quan sát giảm 30% trong phạm vi đo này”. Không tự động chuyển thành “hệ thống giúp tiết kiệm 30% thời gian lao động”. Thời gian chờ không đồng nghĩa thời gian làm việc; còn cần đối chiếu cơ cấu phiếu, số quan sát, mức tồn và cách đo.

Nếu tốc độ giảm nhưng có phiếu phân sai cấp, không đánh giá là đạt chỉ vì một KPI đẹp. Quy tắc kiểm soát là điều kiện bảo vệ, không phải điểm có thể bù trừ bằng tốc độ.

### 6.3. Chuyển kết quả thành hành động

Một báo cáo BA hữu ích có cấu trúc:

> Trong nhóm nào, ở kỳ nào, chỉ số nào thay đổi; mức độ tin cậy ra sao; nguyên nhân nào đã được xác minh và nguyên nhân nào mới là giả thuyết; ai làm gì tiếp theo; khi nào đo lại.

Nếu nghi lỗi cấu hình ngưỡng 20 triệu, cần truy vết phiên bản cấu hình và sự kiện phân cấp trước khi khẳng định. Nếu nghi tồn chờ do thiếu người, cần nhìn tải hàng đợi và thời điểm bắt đầu xử lý trước khi đề xuất tăng nhân sự.

## 7. Bài thực hành: báo cáo buổi đầu sau vận hành

### 7.1. Dữ kiện

Một hệ thống phiếu chi mới vận hành. Dữ liệu dưới đây hoàn toàn giả lập. Tất cả thời điểm thuộc ngày **04/08/2026**, múi giờ **Asia/Ho_Chi_Minh**. Chốt báo cáo lúc **12:00**. Đo phút liên tục, không trừ giờ nghỉ.

Áp dụng quy tắc R1 tại mục 2. Đây là toàn bộ 9 phiếu duy nhất đã tiếp nhận trong phạm vi bài tập. Không có phiếu hủy, gửi bổ sung lại hoặc chuyển cấp lần hai. Bảng là dữ liệu sau khi xử lý bản gửi trùng; dấu “—” nghĩa là chưa có hoặc không áp dụng theo trạng thái.

“Cấp đã phân” là cấp ở lần phân cấp đầu tiên. Phiếu ở trạng thái chờ cũng đã được phân vào hàng đợi của cấp đó.

| Phiếu | Số tiền, đồng | Chứng từ | Trạng thái lúc chốt | ready_at | review_started_at | Cấp đã phân |
|---|---:|---|---|---|---|---|
| P01 | 12000000 | Đủ | Đã bắt đầu | 09:00 | 09:20 | Trưởng bộ phận |
| P02 | 20000000 | Đủ | Đã bắt đầu | 09:00 | 09:50 | Trưởng bộ phận |
| P03 | 35000000 | Đủ | Đã bắt đầu | 09:00 | 10:10 | Giám đốc |
| P04 | 5000000 | Thiếu | Trả bổ sung | — | — | — |
| P05 | 0 | Đủ | Lỗi số tiền | — | — | — |
| P06 | 7500000.5 | Đủ | Lỗi số tiền | — | — | — |
| P07 | 19999999 | Đủ | Đã bắt đầu | 09:00 | 09:30 | Giám đốc |
| P08 | 20000001 | Đủ | Đã bắt đầu | 09:00 | 09:40 | Giám đốc |
| P09 | 10000000 | Đủ | Chờ bắt đầu | 09:00 | — | Trưởng bộ phận |

Số tiền của P06 là giá trị số có phần thập phân, không phải số nguyên.

Kho nhận thô có **10 bản sự kiện tiếp nhận phiếu**. Mỗi phiếu có một sự kiện tiếp nhận riêng; riêng sự kiện của P03 có mã `E003` được gửi hai lần với nội dung giống hệt nhau. Không có bản thiếu, xung đột nội dung hay sự kiện đến muộn trong tập bài tập này.

Để ra quyết định cho bài tập, dùng hai điều kiện bảo vệ:

- Có bất kỳ phiếu phân sai cấp nào thì phải điều tra ngay.
- Có phiếu đang chờ trên 120 phút thì phải rà soát tồn chờ.

### 7.2. Nhiệm vụ

1. Xác định kết quả mong đợi của từng phiếu theo đúng thứ tự kiểm tra.
2. Tính tỷ lệ tiền hợp lệ và tỷ lệ đủ chứng từ trong nhóm tiền hợp lệ.
3. Tính tỷ lệ bản sự kiện nhận thừa. Giải thích vì sao không được đếm 10 phiếu.
4. Tính tỷ lệ phân cấp lần đầu sai, nêu rõ tử số và mẫu số.
5. Tính trung bình và P90 thời gian chờ của các phiếu đã bắt đầu. Báo cáo thêm số phiếu tồn và tuổi chờ lớn nhất.
6. Chỉ ra ô trống nào là hợp lệ theo trạng thái. Có bằng chứng mất trường review_started_at không?
7. Viết kết luận không quá năm câu: kết quả đã quan sát, rủi ro chính, giới hạn bằng chứng và hai hành động tiếp theo.

Dừng tại đây để tự làm trước khi đọc phần đối chiếu.

## 8. Tự đối chiếu

### 8.1. Phân loại đúng trước khi tính

| Phiếu | Kết quả mong đợi | Nhận xét |
|---|---|---|
| P01 | Trưởng bộ phận | Đúng cấp |
| P02 | Giám đốc | Sai cấp tại đúng mốc 20 triệu |
| P03 | Giám đốc | Đúng cấp; chỉ tính một phiếu dù sự kiện nhận trùng |
| P04 | Trả bổ sung | Chưa chọn cấp; không thuộc mẫu số phân cấp |
| P05 | Lỗi số tiền | 0 không phải số nguyên dương |
| P06 | Lỗi số tiền | Có phần thập phân nên không hợp lệ |
| P07 | Trưởng bộ phận | Sai cấp dù cấp thực tế cao hơn |
| P08 | Giám đốc | Đúng cấp |
| P09 | Trưởng bộ phận | Đúng cấp, nhưng còn chờ bắt đầu |

Có 7 phiếu tiền hợp lệ: P01, P02, P03, P04, P07, P08 và P09. Trong đó 6 phiếu đủ chứng từ.

```text
Tỷ lệ tiền hợp lệ = 7 / 9 ≈ 77,8%
Tỷ lệ đủ chứng từ trong nhóm tiền hợp lệ = 6 / 7 ≈ 85,7%
Tỷ lệ bản sự kiện nhận thừa = (10 - 9) / 10 = 10%
```

Tỷ lệ đủ chứng từ này phản ánh chất lượng chuẩn bị hồ sơ trong nhóm được xét. Không có bằng chứng rằng P04 bị hệ thống làm mất chứng từ. P05 và P06 cho thấy đầu vào không đạt; trạng thái của chúng lại cho thấy hệ thống đã chặn đúng.

### 8.2. Sai cấp và thời gian chờ

Nhóm đã phân cấp gồm P01, P02, P03, P07, P08 và P09, tổng cộng 6 phiếu. P02 và P07 sai cấp:

```text
Tỷ lệ phân cấp lần đầu sai = 2 / 6 ≈ 33,3%
```

Không dùng mẫu số 5 phiếu đã bắt đầu vì chỉ số phân cấp có thể đánh giá cả P09 đang chờ. Không dùng mẫu số 9 vì ba phiếu chưa đủ điều kiện không phải cơ hội phân cấp hợp lệ.

Năm phiếu đã bắt đầu có thời gian chờ:

| Phiếu | Phút chờ |
|---|---:|
| P01 | 20 |
| P02 | 50 |
| P03 | 70 |
| P07 | 30 |
| P08 | 40 |

```text
Trung bình = (20 + 50 + 70 + 30 + 40) / 5 = 42 phút
Dãy tăng dần = 20, 30, 40, 50, 70
Vị trí P90 = ceil(0,9 × 5) = 5
P90 = 70 phút

Số phiếu đủ điều kiện = 6
Số đã bắt đầu = 5
Số còn chờ = 1
Tuổi chờ của P09 = 12:00 - 09:00 = 180 phút
```

P09 chưa có thời gian chờ hoàn chỉnh để đưa vào trung bình của nhóm đã bắt đầu. Nhưng 180 phút tồn chờ phải xuất hiện trên báo cáo. Không gán cho P09 0 phút và cũng không gán 180 phút như thể đã bắt đầu.

Các mốc trống ở P04, P05 và P06 đúng với trạng thái không được đưa vào duyệt. Mốc bắt đầu trống của P09 cũng hợp lệ. Trong phạm vi dữ kiện đã cho, chưa có bằng chứng mất trường review_started_at.

### 8.3. Kết luận mẫu

> Có 6 phiếu đủ điều kiện được phân cấp, trong đó P02 và P07 sai cấp, tương đương 33,3%. Năm phiếu đã bắt đầu có trung bình chờ 42 phút và P90 70 phút, nhưng P09 còn chờ 180 phút nên đã vượt ngưỡng rà soát. Một bản nhận trùng đã được loại khỏi tác động tính toán, còn các mốc thời gian trống phù hợp với trạng thái. Chưa có đường cơ sở tương đương và mẫu còn nhỏ nên chưa thể kết luận số hóa đã cải thiện kết quả chung. Chủ quy trình cần xử lý hai phiếu sai cấp và phối hợp kỹ thuật tìm nguyên nhân, đồng thời điều phối nghiệp vụ kiểm tra P09.

Hai phiếu sai cấp cần được xác minh tình trạng thực tế trước khi sửa. Dữ liệu chỉ nói đã bắt đầu xem xét, không nói đã phê duyệt hoặc đã chi tiền. Không tự kết luận doanh nghiệp đã trả sai tiền.

## 9. Cách BA theo đến khi vấn đề được đóng

### 9.1. Phân trách nhiệm theo quyết định

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ quy trình | Chấp thuận quy tắc, ngưỡng rủi ro và cách xử lý phiếu bị ảnh hưởng |
| BA | Định nghĩa chỉ số, truy vết về yêu cầu, phân tích sai lệch và điều phối làm rõ |
| Đơn vị nhập liệu | Xác minh dữ liệu nguồn, bổ sung hồ sơ theo quy trình |
| Nhóm kỹ thuật/dữ liệu | Xác định lỗi thực thi hoặc luồng báo cáo, sửa và cung cấp bằng chứng |
| Kiểm thử | Kiểm tra lại trường hợp lỗi và các biên liên quan |
| Người vận hành | Theo dõi cảnh báo, rà soát hàng chờ và thực hiện quy trình ứng phó |

BA không cần sở hữu mọi hệ thống nhưng phải làm rõ ai quyết định, ai thực hiện và ai xác nhận hoàn tất. Nếu chưa phân biệt được lỗi quy trình với lỗi báo cáo, ghi rõ điều chưa biết, không đẩy mặc định toàn bộ sang kỹ thuật.

### 9.2. Quy trình xử lý một cảnh báo

1. **Xác nhận tín hiệu:** số liệu cập nhật đến đâu, có trùng hoặc thiếu không, có tái hiện trên phiếu nguồn không?
2. **Khoanh phạm vi:** phiếu nào, đơn vị nào, phiên bản quy tắc nào, từ thời điểm nào?
3. **Giảm ảnh hưởng:** chủ quy trình quyết định kiểm tra hoặc giữ lại các phiếu có nguy cơ trong phạm vi cần thiết.
4. **Tìm nguyên nhân:** ví dụ sai điều kiện biên, mapping cấp sai, thay đổi cấu hình hoặc sự kiện phản ánh sai.
5. **Sửa và nghiệm thu:** kiểm thử lại lỗi cụ thể và các trường hợp bảo vệ.
6. **Đo lại và đóng:** xác minh dữ liệu được tính lại đúng, phiếu bị ảnh hưởng đã được xử lý và cảnh báo không tái diễn trong cửa sổ theo dõi đã thống nhất.

Không đóng cảnh báo chỉ vì màu trên bảng điều khiển đã chuyển xanh sau khi lọc bỏ phiếu lỗi.

### 9.3. Tiêu chí nghiệm thu cho việc sửa lỗi

Với tình huống của bài, một gói kiểm tra tối thiểu có thể gồm:

- Số tiền 0, số âm, số có phần thập phân và giá trị không phải số đều bị chặn trước phân cấp.
- Phiếu có tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung, không có cấp duyệt.
- Ba mốc `19999999`, `20000000`, `20000001` đồng được đưa đúng cấp khi đủ chứng từ.
- Một sự kiện tiếp nhận gửi lại không tăng số phiếu hoặc tạo thêm tác động nghiệp vụ.
- Phiếu đang chờ vẫn xuất hiện trong tồn chờ và không bị gán thời gian bắt đầu giả.
- Báo cáo có thể truy ngược từng số tổng hợp về tập phiếu và phiên bản quy tắc.
- Kết quả sửa lỗi không làm mất dấu vết sai lệch và các hành động khắc phục đã thực hiện.

Tần suất theo dõi có thể dày trong giai đoạn đầu rồi giảm khi vận hành ổn định. Tuy vậy, vi phạm quy tắc phân cấp vẫn cần cảnh báo theo mức rủi ro, không chỉ chờ báo cáo tổng kết tháng.

## 10. Checklist trước khi ký kết quả sau vận hành

- [ ] Mỗi chỉ số có mục đích, đơn vị quan sát, công thức, phạm vi và chủ trì.
- [ ] Đã tách đầu vào không đạt khỏi lỗi kiểm soát và lỗi luồng báo cáo.
- [ ] Đã xác định múi giờ, thời điểm chốt, cách xử lý bản trùng và dữ liệu đến muộn.
- [ ] Đã tách phiếu chưa đủ điều kiện, phiếu đã bắt đầu và phiếu còn chờ.
- [ ] Báo cáo tốc độ luôn đi cùng tồn chờ và tỷ lệ sai cấp.
- [ ] So sánh trước–sau dùng định nghĩa và nhóm có thể so sánh.
- [ ] Mỗi sai lệch quan trọng có bằng chứng, người xử lý, hạn và tiêu chí đóng.
- [ ] Không tuyên bố lợi ích tài chính hoặc nguyên nhân chỉ từ một mức giảm thời gian chờ.

**Điểm cốt lõi:** theo dõi sau vận hành là một vòng khép kín từ yêu cầu, dữ liệu, chỉ số đến quyết định và xác minh kết quả. Bảng điều khiển chỉ có giá trị khi nó giúp phát hiện đúng vấn đề và đưa vấn đề đó đến chỗ được xử lý.

