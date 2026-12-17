# Thiết lập đường cơ sở và mục tiêu trước khi thay đổi

## 1. Mục tiêu của bài học

Nếu chỉ bắt đầu đo sau khi giải pháp được triển khai, nhóm có thể biết tình trạng hiện tại nhưng khó xác định đã thay đổi bao nhiêu. Nếu đường cơ sở đếm sai đối tượng hoặc mục tiêu không có định nghĩa/mốc, báo cáo có thể trông tốt hơn chỉ vì loại hồ sơ còn chờ, bỏ log thiếu hoặc đổi cách tính.

Đường cơ sở giúp mô tả **trạng thái tham chiếu có bằng chứng**; mục tiêu nói **mức mong muốn cần đạt trong phạm vi và thời điểm cụ thể**. Cả hai cần được thiết lập cùng định nghĩa chỉ số, nguồn, giới hạn và người nhận trách nhiệm trước khi thay đổi làm mất khả năng quan sát cách làm cũ.

Sau bài này, người học có thể:

- Phân biệt chỉ số, đường cơ sở, mục tiêu, actual, mốc trung gian và điều kiện bắt buộc.
- Chọn tập/kỳ/mốc tham chiếu có lý do, giữ bối cảnh thay vì lấy một ngày thuận lợi.
- Xác minh grain, khóa, nguồn, chất lượng và phần chưa biết trước chốt đường cơ sở.
- Tính chờ/sai cấp đúng nghĩa, không gán hồ sơ mở hoặc log thiếu thành kết quả tốt.
- Đề xuất mục tiêu có cơ sở, thời hạn, chủ thể, giả định và phép đo cân bằng.
- Giữ phiên bản khi dữ liệu/định nghĩa thay đổi và đánh giá sau thay đổi mà không tự suy quan hệ nhân quả.

Tên kỳ, số liệu, nhóm, mốc và mục tiêu bổ sung trong bài đều là **giả lập hoặc đề xuất**, không là dữ liệu thực, SLA hay mục tiêu đã được tổ chức xác nhận. Quy tắc nguồn được nêu ngay trong từng ca. Các bộ dữ liệu độc lập không cộng chung; bài không thu thập hoặc sửa dữ liệu, triển khai hay gửi giao dịch thật.

## 2. Chỉ số, đường cơ sở và mục tiêu trả lời các câu hỏi khác nhau

| Khái niệm | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Chỉ số | đo cái gì, theo nghĩa/cách tính nào? | chờ tại cấp từ vào hàng đợi tới bắt đầu xử lý |
| Đường cơ sở — baseline | trước thay đổi hoặc tại mốc tham chiếu đã chốt, tình trạng thế nào? | trung bình chờ kết thúc 60 phút trên bốn tác vụ đủ dữ kiện; còn một mở và một chưa biết |
| Mục tiêu — target | muốn đạt mức nào, ở đâu, tới khi nào? | ứng viên giảm trung bình phần chờ kết thúc xuống không quá 45 phút trong kỳ đánh giá đã định |
| Actual | thực sự quan sát được mức nào trong kỳ? | giá trị từ dữ liệu/lần trích có nguồn và phiên bản |
| Mốc trung gian | kỳ vọng tiến độ/điều kiện nào ở một thời điểm trước đích? | hoàn tất ghi nhận mốc/đối soát nguồn trước dùng chỉ số để quyết định |
| Điều kiện bắt buộc | điều gì phải đúng với giao dịch/hành vi? | 20000000/FULL phải chuyển giám đốc, không được bỏ chứng từ để giảm chờ |

Các mức 60/45 phút chỉ minh họa, chưa là mục tiêu thật hoặc đủ cơ sở tuyên bố khả thi. Target phải đi cùng tập/mốc/phương pháp, không chỉ một số. Actual không được thay bằng mục tiêu, đường cơ sở không được chọn lại âm thầm cho khoảng cải thiện lớn hơn.

Đường cơ sở không chỉ là một con số. Nó có thể gồm phân bố, số ca, phần mở/chưa biết, phân nhóm và mô tả cách làm/bối cảnh. Một số tổng hợp vẫn cần gói định nghĩa/nguồn để có nghĩa. OECD mô tả baseline là trạng thái tham chiếu trước can thiệp hoặc đầu kỳ; target là mức mong đợi của chỉ số theo mốc và nguồn lực. Xem [OECD — Glossary of Key Terms in Evaluation](https://www.oecd.org/en/publications/2023/06/glossary-of-key-terms-in-evaluation-and-results-based-management-for-sustainable-development-second-edition_2767e14e.html).

### 2.1. Mục tiêu không thay quy tắc nghiệp vụ

Ví dụ nguồn yêu cầu không duyệt sai cấp, thì một mục tiêu theo dõi tỷ lệ không cấp quyền cho một phần phiếu được sai. Mục tiêu quan sát 0 ca sai trong kỳ cũng không chứng minh mọi giao dịch tương lai không thể sai. Khi phát hiện lỗi, vẫn phải xác minh phần ảnh hưởng/khắc phục trong quyền.

Tương tự, baseline đang có sai lệch không trở thành mức sai được phép. Nó giúp hiểu vấn đề và lập phương án, không hợp thức hóa thực thi cũ. Tốc độ tốt lên bằng cách bỏ xác minh, hạ cấp hoặc tạo tác vụ trùng không đạt kết quả mong muốn.

### 2.2. Giá trị 0 cần bằng chứng

Một chức năng mới chưa được cung cấp có thể có số đầu ra mới bằng 0 theo định nghĩa, nhưng chờ của cách làm cũ chưa tự bằng 0. “Không có log lỗi” khác “không có lỗi”; “không có tác vụ đủ điều kiện trong kỳ” khác “tỷ lệ sai bằng 0%”. Nếu mẫu số bằng 0, báo không có tập phù hợp để tính theo định nghĩa.

Không có dữ liệu cần ghi chưa có/chưa đủ và kế hoạch thu/khôi phục hợp lệ. Đừng nhập 0 để biểu đồ hiển thị đẹp. Một ước lượng từ phỏng vấn có thể là thông tin ban đầu nếu ghi phương pháp/giới hạn, chưa thay baseline đo trực tiếp theo cùng định nghĩa.

## 3. Bắt đầu trước khi thay đổi làm mất nguồn tham chiếu

### 3.1. Từ nhu cầu tới kế hoạch đo

GOV.UK nhấn mạnh xem xét cách đo ngay từ đầu, xác định dữ liệu và dùng nhiều nguồn phù hợp với câu hỏi dịch vụ. Bài tham khảo cách chuẩn bị đó, không áp các KPI bắt buộc của dịch vụ công Anh cho doanh nghiệp. Xem [GOV.UK — Using performance data to improve your service](https://www.gov.uk/service-manual/measuring-success/using-data-to-improve-your-service-an-introduction).

Một trình tự **đề xuất**:

```text
Nêu vấn đề/kết quả mong muốn và phạm vi thay đổi
→ đặc tả chỉ số và điều kiện đúng nghiệp vụ
→ xác định nguồn/tập/mốc, thu dữ liệu trước thay đổi
→ kiểm tra chất lượng/đối soát, mô tả baseline cùng giới hạn
→ phân tích nguyên nhân/khả năng/phương án và đề xuất mục tiêu
→ xác nhận mục tiêu/phép đo/quyền, lưu bản trước khi áp dụng
→ theo dõi actual, giải thích chênh và xem lại có lịch sử
```

Không nhất thiết dừng mọi sửa lỗi đã rõ trong quyền chỉ để chờ một baseline hoàn hảo. Với lỗi cấp/quyền/tác động sai cần xử lý, bảo toàn bằng chứng sẵn có và khắc phục theo trách nhiệm; ghi giới hạn đánh giá trước–sau. Nếu có thể thu một giai đoạn tham chiếu mà không để lỗi bắt buộc tiếp tục, dùng cách phù hợp. Đo lường không phải lý do cho phép giao dịch sai xảy ra.

### 3.2. Chọn mốc bắt đầu can thiệp đúng nghĩa

Ngày deploy có thể khác ngày người dùng bắt đầu dùng, ngày chuyển hồ sơ hoặc ngày đổi nguồn chứng từ. Đào tạo, tăng nhân sự hoặc sửa cấu hình trước đó cũng có thể ảnh hưởng số đo. Ghi mốc và các thay đổi liên quan, không tự gọi mọi dữ liệu trước deploy là chưa chịu ảnh hưởng.

Nếu triển khai theo nhóm/đợt, cần mốc của từng nhóm và cơ chế chọn hồ sơ theo thời điểm nghiệp vụ. Một phiếu nhận trước thay đổi nhưng chờ qua mốc áp dụng không tự là phiếu hoàn toàn cũ hoặc mới. Chốt cách theo dõi cohort, trạng thái và phiên bản; giữ lịch sử để diễn giải.

### 3.3. Nguồn nào nói được điều gì?

| Nguồn | Dữ kiện có thể hỗ trợ | Giới hạn cần xác minh |
|---|---|---|
| Quy trình/quy tắc/hợp đồng | hành vi đúng và mốc nghiệp vụ có nghĩa | không phải actual số liệu |
| Nguồn tác vụ/lịch sử | cấp thực, hàng đợi, bắt đầu, quyết định | thiếu log/ghi đè cấp đầu hoặc khác nghĩa mốc |
| Hồ sơ/chứng từ | tiền, bộ/bản, kết quả xác minh | có tệp không tự là đủ; dữ kiện hiện tại khác lúc định tuyến |
| API/log nhận | thao tác/lần nhận và liên kết | nhận thành công không tự có tác động cuối |
| Báo cáo hiện hành | số tổng hợp đang được dùng | chưa biết truy vấn/bộ lọc/độ mới có đúng không |
| Phỏng vấn/quan sát | cách làm, nguyên nhân giả thuyết, công sức và điểm khó | hồi tưởng/mẫu có giới hạn, không tự là thống kê toàn tập |

Chọn nguồn chịu trách nhiệm từng trường, đối chiếu mẫu hồ sơ–log–báo cáo. Không dùng baseline từ dashboard chưa rõ định nghĩa chỉ vì có biểu đồ sẵn. BA nối nghĩa/tập/quyết định; chủ dữ liệu/nghiệp vụ/vận hành xác nhận phần thuộc họ, không mặc định một người làm mọi khâu.

## 4. Chốt định nghĩa để trước và sau cùng đo một thứ

### 4.1. Thẻ chỉ số có baseline và target

Mẫu **đề xuất**:

```text
Mã/bản chỉ số, nhu cầu/kết quả liên quan:
Phạm vi can thiệp, nhóm/kênh/loại hồ sơ:
Đối tượng/grain và khóa, phiên bản dữ kiện:
Công thức, đơn vị, chiều mong muốn:
Tử số/mẫu số hoặc mốc bắt đầu/kết thúc:
Cohort/kỳ, mốc cắt báo cáo, thời gian trôi qua/giờ làm việc, múi giờ:
Nguồn/trường/sự kiện, ánh xạ và cách đối soát:
Thiếu/không hợp lệ/chưa biết, phần mở và độ bao phủ:
Baseline: kỳ, actual, số ca/phân bố/bối cảnh, bằng chứng và giới hạn:
Target: mức, kỳ/mốc, phạm vi, lý do/giả định, trạng thái đề xuất/đã xác nhận:
Điều kiện nghiệp vụ/chỉ số cân bằng không được vi phạm:
Owner dữ liệu/chỉ số/nghiệp vụ, người xác nhận và việc khi không đạt:
Lịch sử thay đổi định nghĩa/nguồn/baseline/target:
```

Không ghép receipt, ý định, hồ sơ, tác vụ và quyết định như cùng đối tượng. Nếu một ý định gửi trùng có ba receipts nhưng một tác vụ hợp lệ, tỷ lệ thành công theo mỗi mức khác nhau. Một khóa cần phạm vi và liên kết, không dùng tiền/tên/thời gian gần nhau để tự nối giao dịch.

### 4.2. Nguồn quy tắc cho ca phiếu

Dùng dữ kiện nguồn:

1. Tiền trước tiên phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước cấp.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 trưởng bộ phận, từ 20000000 giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

FULL là đã xác minh đủ cho đúng bộ/bản; MISSING là thiếu đã xác nhận; UNKNOWN/lỗi nguồn chưa tự là FULL/MISSING. Chờ xác minh là hướng **đề xuất cần chốt**, không phải ngưỡng/cấp mới từ nguồn bài. Có tệp chưa đủ chứng minh FULL.

0/MISSING xử lý tiền trước, chưa cấp. 12000000/MISSING trả bổ sung trước cấp. 19999999/FULL trưởng bộ phận; 20000000/FULL giám đốc. Không sửa baseline expected theo hành vi sai của hệ thống cũ hoặc làm tròn để đổi cấp.

### 4.3. Định nghĩa chờ đề xuất

```text
Chờ tại cấp đã kết thúc = bắt đầu xử lý tại cấp − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
```

Vào hàng đợi ở sau tiền/FULL đạt và tác vụ đã ghi. Bắt đầu xử lý khác duyệt xong; thời gian gửi tới duyệt xong là một đại lượng khác. Nếu cần đo bổ sung/xác minh hoặc toàn hành trình, đặt mốc/chỉ số riêng thay vì gộp vào tên “chờ” mơ hồ.

Ví dụ trong bài dùng thời gian trôi qua cùng ngày/múi giờ, chưa tự loại đêm/ngày nghỉ. Nếu dùng giờ làm việc, phải có lịch và quy tắc được xác nhận. Giữ task/lần vào hàng đợi để không join mọi mốc của một phiếu nhiều lần thành cặp sai.

Hồ sơ chưa bắt đầu nhưng được xác nhận còn chờ có tuổi mở; chưa có chờ đã kết thúc. Nếu thiếu mốc và trạng thái cũng chưa rõ thì chưa biết, không tự là còn mở hoặc 0. Chỉ đo hồ sơ kết thúc có thể bỏ nhóm chờ lâu chưa xong; baseline cần báo phần đó.

### 4.4. Định nghĩa sai cấp lần đầu đề xuất

```text
Tập đủ điều kiện: tiền hợp lệ và FULL đã xác minh,
                  có định tuyến lần đầu trong phạm vi được chọn
Sai cấp lần đầu = số phiếu đủ điều kiện có cấp thực đầu sai theo nguồn
                 / số phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

So cấp thực với nguồn đúng trên cùng dữ kiện/bản. Cấp mong muốn trong request không tự là actual ở hệ thống tác vụ. Sửa cấp sau không xóa sai đầu; thay dữ kiện hợp lệ cần lịch sử để phân biệt đổi cấp đúng với sửa lỗi.

Phiếu tiền sai/MISSING vẫn định tuyến là vi phạm điều kiện tiếp nhận riêng, cần ghi nhận dù ngoài mẫu số đủ điều kiện của chỉ số này. Sai người có quyền quyết định cũng là vấn đề riêng dù cấp được định tuyến đúng. Không bỏ các vấn đề đó khỏi kết luận chỉ vì một tỷ lệ sai cấp đang thấp.

## 5. Xây đường cơ sở có thể kiểm tra lại

### 5.1. Chọn kỳ và tập có lý do

Không có một số tuần tối thiểu đúng cho mọi luồng. Kỳ tham chiếu cần phản ánh câu hỏi, chu kỳ công việc, số lượng, biến động và thời gian chờ. Một ngày vắng có thể không đại diện cuối tháng; một đợt dọn backlog không tự là vận hành thường lệ. Không chọn điểm cao bất thường làm baseline chỉ để về sau dễ báo giảm.

Kế hoạch **đề xuất** có thể xem một số kỳ trước thay đổi, phân theo cấp/kênh/loại phiếu và kiểm tra ngày cao điểm. Nếu chưa đủ dữ liệu để chọn khoảng có ý nghĩa, ghi giới hạn và thu thêm phần cần thiết. Không có dữ kiện trong bài để tuyên bố một cửa sổ bốn tuần luôn đủ hoặc một cỡ mẫu nhỏ có ý nghĩa thống kê.

Cần chốt đang dùng:

- Cohort vào hàng đợi trong kỳ rồi theo dõi tới một mốc phù hợp.
- Tập đã bắt đầu xử lý/kết thúc trong kỳ, có thể gồm hồ sơ vào từ trước.
- Snapshot mọi hồ sơ còn chờ tại mốc, khác tập đã kết thúc.

Không đổi ba tập này cho nhau mà giữ cùng tên. Để theo dõi cohort chưa đủ thời gian quan sát, báo phần mở/chưa biết. Khi so sau thay đổi, dùng cách chọn và thời gian theo dõi tương ứng hoặc giải thích khác biệt.

### 5.2. Đối soát dữ liệu trước chốt baseline

| Bước kiểm tra | Điều cần xác nhận |
|---|---|
| Phạm vi/cohort | đúng loại phiếu, kênh, mốc và phiên bản đã chọn |
| Grain/khóa | một dòng là gì; hồ sơ/lần nộp/ý định/tác vụ/receipt không bị gộp |
| Mốc/độ mới | nguồn phản ánh tới đâu, lịch sử đủ để dựng trạng thái tại mốc không? |
| Tiền/chứng từ/cấp | input hợp lệ và FULL có nghĩa, expected đúng nguồn, cấp thực đầu còn giữ |
| Thiếu/trùng/xung đột | raw bao nhiêu, phần không nối được/thiếu mốc/log ở đâu? |
| Tổng hợp | số ca và công thức có cân với chi tiết, không nhân dòng do join |
| Bối cảnh | nhân sự/lưu lượng/cơ cấu/quyền/sự cố hoặc thay đổi khác trong kỳ |

Nguồn hai dòng/khóa, đích ba dòng/khóa có thể tạo sáu cặp khi join nếu mọi cặp cùng điều kiện. Phải biết đó là lịch sử, lần nhận hay tác động trước chọn/tổng hợp; không DISTINCT bỏ bằng chứng hoặc SUM(DISTINCT amount) gộp hai giao dịch khác cùng tiền. Đường cơ sở sai không trở nên đáng tin vì tính ra nhiều chữ số.

Nếu hai bên tổng bằng nhưng thiếu một hồ sơ và thừa một hồ sơ cùng tiền, vẫn sai tập. Nếu hai bên cùng ghi 20 triệu/FULL ở trưởng bộ phận, vẫn sai nguồn nghiệp vụ. Giữ lớp đối chiếu dữ liệu và lớp đúng quy tắc riêng.

### 5.3. Bộ thời gian trước thay đổi: tính và giữ phần chưa biết

Bộ **giả lập để luyện cách chốt baseline**, một cohort sáu tác vụ có mốc vào hàng đợi trong cùng ngày và được xem tại 11:00, cùng múi giờ. Nó độc lập với bộ sai cấp ở phần 5.4; không phải dữ liệu toàn tổ chức hoặc mẫu đại diện đã được chứng minh.

| Tác vụ | Vào hàng đợi | Bắt đầu xử lý | Trạng thái được xác nhận tại 11:00 | Đại lượng tính được |
|---|---|---|---|---|
| B1 | 08:00 | 08:20 | đã bắt đầu | chờ kết thúc 20 phút |
| B2 | 08:10 | 08:50 | đã bắt đầu | chờ kết thúc 40 phút |
| B3 | 08:20 | 09:20 | đã bắt đầu | chờ kết thúc 60 phút |
| B4 | 08:30 | 10:30 | đã bắt đầu | chờ kết thúc 120 phút |
| B5 | 08:00 | chưa có | xác nhận còn chờ | tuổi mở 180 phút |
| B6 | 08:15 | thiếu | chưa rõ | chưa biết, không tự là đang mở |

Trên **bốn ca có chờ đã kết thúc**:

```text
Tổng = 20 + 40 + 60 + 120 = 240 phút
Trung bình = 240/4 = 60 phút
Trung vị = (40 + 60)/2 = 50 phút
Giá trị lớn nhất quan sát trên bốn ca = 120 phút
```

Gói baseline cần ghi cả bốn số chờ, bốn ca kết thúc, B5 tuổi mở 180 và B6 chưa biết. Không báo “trung bình sáu tác vụ là 60”, không trộn 180 như một chờ kết thúc, không gán B6 bằng 0. Số lớn nhất 120 trên bốn ca không có nghĩa mọi tác vụ đã chờ không quá 120; B5 đang có tuổi mở 180.

Có thể dùng thêm phân vị với định nghĩa/cách tính được xác nhận khi tập phù hợp; không cần tính phân vị từ sáu dòng để làm ví dụ trông chính xác hơn. Một lần trích nhỏ giúp kiểm tra logic, chưa đủ cơ sở ước lượng mức ổn định hoặc chọn mục tiêu cho toàn đơn vị.

### 5.4. Bộ sai cấp trước thay đổi: phân biệt tỷ lệ quan sát và toàn tập

Tập **giả lập độc lập**: 100 phiếu tiền hợp lệ/FULL đã định tuyến lần đầu trong cohort tham chiếu; 90 có bằng chứng đủ để xác định cấp thực đầu, gồm 84 đúng và 6 sai. Mười phiếu chưa xác nhận cấp thực do log/liên kết thiếu. Không có dữ kiện rằng mười phiếu đó đúng hay sai.

```text
Sai cấp trên phần xác định được = 6/90 × 100% ≈ 6.67%
Bao phủ xác định cấp thực đầu = 90/100 × 100% = 90%
Tỷ lệ sai cấp toàn 100 = chưa xác định từ gói hiện có
```

Không ghi baseline toàn tập 6%, vì 6/100 ngầm coi mười phiếu thiếu đều đúng. Nếu lập giới hạn số học trên cùng 100 với giả định mọi phiếu còn thiếu đều có thể đúng hoặc sai, số sai toàn tập nằm từ 6 tới 16, tức 6%–16%; đây là **khoảng khả dĩ do thiếu dữ liệu**, không là khoảng tin cậy thống kê và không thay actual được xác minh.

Nhóm thiếu có thể tập trung ở một kênh/cấp gây lỗi, nên 6.67% quan sát chưa chắc đại diện toàn 100. Báo nguồn/đặc điểm thiếu và việc đối soát; đừng chọn tử số trên tập đủ log nhưng mẫu số toàn tập để làm tỷ lệ thấp. 90% không là ngưỡng chấp nhận được cho sẵn.

### 5.5. Khi khôi phục được dữ liệu trước thay đổi

Biến thể **nối tiếp giả lập trên đúng 100 phiếu**, không phải thêm mười phiếu mới: đối soát từ lịch sử nguồn đáng tin xác nhận mười ca thiếu gồm chín đúng/một sai. Khi đó tổng 93 đúng/7 sai, đủ 100; baseline được hoàn thiện là 7/100=7%, bao phủ 100%.

Giữ bản gói ban đầu 6/90 với mười chưa biết, bản bổ sung, nguồn/thời điểm xác minh và cách chứng minh đây là **cấp đầu trước thay đổi**. Không suy từ cấp hiện tại sau khi đã sửa hoặc tự điền theo expected. Bản bổ sung mô tả rõ dữ liệu đã khôi phục, không viết như mọi người biết 7% ngay từ lần trích đầu.

Tốt nhất hoàn thiện/cố định baseline trước áp dụng. Nếu nguồn bổ sung được lấy về sau nhưng phản ánh lịch sử trước thay đổi một cách kiểm tra lại được, ghi là baseline tái dựng/hoàn thiện sau cùng giới hạn và rủi ro chọn dữ liệu. Không lấy một kết quả sau thay đổi rồi gọi baseline cũ. Nếu không khôi phục được, giữ baseline giới hạn và kế hoạch đo từ mốc rõ, không tạo số.

## 6. Đề xuất mục tiêu có lý do và điều kiện

### 6.1. Đi từ vấn đề/cơ chế tới mức mục tiêu

Mục tiêu cần cân nhắc nhu cầu người dùng, quy tắc bắt buộc, baseline đáng tin, khả năng cải thiện nút thắt, nguồn lực và các phụ thuộc. Benchmark bên ngoài hoặc kỳ tốt nhất có thể gợi câu hỏi nhưng chưa tự là target phù hợp khi định nghĩa/cohort/bối cảnh khác.

Ví dụ mục tiêu chờ 45 phút cần biết phần chờ nào có thể thay đổi: chuyển sai người, xác minh, khả năng người duyệt nhận hay lưu lượng. Nếu nút thắt nằm ở công việc không được can thiệp, một số mong muốn chưa có cơ sở khả thi. Pilot/mô phỏng có thể hỗ trợ lập ước tính với giới hạn; chưa được ghi đó là lợi ích thật đã đạt.

Một dự báo là ước tính có thể xảy ra theo giả định; target là mức mong muốn/phải theo dõi do đúng trách nhiệm xác nhận. Hai thứ có thể khác, cần nêu khoảng cách/nguồn lực/phương án, không sửa actual để khớp target. Nếu chưa đủ dữ kiện, dùng mục tiêu ứng viên có điểm xem lại thay vì giả một cam kết chắc chắn.

### 6.2. Bảng mục tiêu ứng viên cho bài học

Các mốc T và T+8 tuần dưới đây **được đề xuất để học**, chưa phải SLA, kế hoạch hay cam kết thật. T là mốc bắt đầu áp dụng của phạm vi can thiệp được xác nhận, không mặc định ngày deploy.

| Nội dung | Baseline từ ví dụ | Mục tiêu ứng viên/điều kiện đề xuất | Việc cần trước xác nhận |
|---|---|---|---|
| Chờ kết thúc | bốn ca: mean 60, median 50; một còn chờ/một chưa biết | ứng viên mean không quá 45 phút trên cohort/định nghĩa và thời gian theo dõi đã chốt ở kỳ T+8 tuần; báo phần mở/phân bố/thiếu và nhóm liên quan | lấy baseline đủ kỳ/nhóm, phân tích nút thắt/khả năng, chốt tập/mốc sau và tiêu chí phần mở/đuôi để không tối ưu một số |
| Xác định cấp đầu | ban đầu 90/100; biến thể sau khôi phục đủ 100/100 | mọi phiếu trong cohort đánh giá có cấp đầu/tính đủ điều kiện xác định được từ nguồn đáng tin, không loại log thiếu để báo đạt | kiểm chứng log/khóa/phiên bản và đối soát, người nhận dữ liệu thiếu |
| Sai cấp đầu | ban đầu 6/90, toàn tập chưa rõ; bản khôi phục 7/100=7% | ứng viên 0 ca sai được xác nhận trên cohort đánh giá đầy đủ ở kỳ đã chốt, theo dõi/hành động với từng ca | ranh giới đúng và đủ, expected theo nguồn, cơ chế thực thi/quyền và cách xử lý lỗi |
| Điều kiện tiếp nhận/quyền | không suy mức toàn tập từ bộ đủ điều kiện sai cấp | mọi giao dịch vẫn tuân thủ tiền → chứng từ → cấp/quyền; không đổi quy tắc để đạt tốc độ | ca tiền sai/MISSING/UNKNOWN, cấp biên và quyền thực thi, nguồn dữ kiện đủ nghĩa |

45 phút là **ứng viên minh họa**; gói sáu tác vụ chưa đủ để xác nhận mục tiêu cho toàn đơn vị. Một câu có SMART về hình thức vẫn có thể thiếu nguồn/khả năng. Bảng không tuyên bố target đã được duyệt hoặc đạt.

Với sai cấp, 0 quan sát không chứng minh mọi giao dịch tương lai không thể sai hoặc cho phép bỏ theo dõi. Quy tắc cho từng phiếu giữ nguyên; mọi lỗi mới cần xác minh/khắc phục trong quyền. Nếu chưa xác định đủ cohort vì log thiếu, chưa được báo đạt mục tiêu toàn cohort dù không thấy lỗi trong phần còn lại.

Nếu baseline được hoàn thiện 7% trước áp dụng và target0 theo cùng định nghĩa, mức mong muốn là giảm 7 điểm phần trăm. Từ baseline ban đầu chưa đầy đủ, không được tính một mức giảm toàn tập chắc chắn; 6.67% quan sát không thay thế 7% toàn cohort đã khôi phục. Những con số này không chứng minh tính khả thi hoặc lợi ích nhân quả.

### 6.3. Không hoàn thiện một mục tiêu bằng cách giấu phần khó

Cần giữ số tác vụ còn mở, tuổi tồn và phần thiếu mốc; trung bình hồ sơ đã bắt đầu có thể tốt lên chỉ vì hồ sơ chờ lâu chưa được xử lý. Có thể đặt thêm tiêu chí tuổi tồn/khối lượng backlog theo nhu cầu được xác nhận; bài chưa có dữ kiện để tự đặt một ngưỡng đúng cho tổ chức.

Tách thời gian chờ xác minh/bổ sung và toàn hành trình nếu can thiệp có thể chuyển gánh nặng giữa các khâu. Nếu chờ tại cấp giảm nhưng tổng hành trình tăng do phải làm thêm, báo cả phần phù hợp, không tự gọi đã đạt lợi ích người dùng.

Mục tiêu độ bao phủ100% không có nghĩa ghi mốc bất kỳ để đủ trường; cần mốc đúng nghĩa có nguồn. Mục tiêu số lượng xử lý tăng không được tạo nhiều tác vụ từ replay hoặc đưa phiếu thiếu chứng từ vào cấp. Chất lượng/quyền/không lặp tác động là điều kiện đi cùng hiệu suất, không là điểm trừ có thể bù bằng tốc độ.

### 6.4. Ai xác nhận và làm gì khi chưa đạt?

Chủ nghiệp vụ/chỉ số và người được giao quyết định cần hiểu mục tiêu, phạm vi, giả định và nguồn lực; chủ nguồn dữ liệu nhận cách ghi/đối soát; vận hành nhận theo dõi/việc khi có lỗi; BA liên kết các nội dung. Khi áp dụng thật, ghi người/cơ chế cụ thể, không để owner là “đội dự án” vô thời hạn.

Một mục tiêu có điều kiện cần nói điều kiện trước bước nào, ai xác nhận và bằng chứng gì. Việc đã được giao và đủ điều kiện theo cơ chế thì tiếp tục; không tạo cổng xin lại mọi kỳ báo cáo. Nếu vượt quyền/phạm vi, thay giả định quan trọng hoặc cần nguồn lực chưa được giao, đưa gói số liệu/phương án tới đúng trách nhiệm.

Khi actual không đạt, xác minh định nghĩa/dữ liệu và phần ảnh hưởng trước kết luận nguyên nhân. Có thể sửa thực thi, hỗ trợ người dùng, điều chỉnh năng lực/luồng hoặc xem lại mục tiêu với lý do/phạm vi; không tự hạ target sau kỳ để báo đạt hoặc giữ một target thiếu khả thi như lời hứa không có người nhận.

## 7. Cố định hồ sơ và chuẩn bị cách so sau thay đổi

### 7.1. Lưu gói baseline/target có phiên bản

Gói **đề xuất** gồm nguồn nhu cầu/quy tắc, thẻ chỉ số, thời kỳ/cohort, bản trích hoặc khả năng tái hiện từ lịch sử, truy vấn/bộ lọc/ánh xạ, kết quả kiểm tra chất lượng, số liệu/phân bố, bối cảnh và giới hạn. Ghi target ứng viên/đã xác nhận, mốc, lý do, giả định và người nhận hành động.

Không cần sao mọi dữ liệu nhạy cảm vào biên bản; giữ nguồn/liên kết được phép đủ để kiểm tra. Đường dẫn “báo cáo mới nhất” chưa đủ nếu về sau dữ liệu/định nghĩa đổi. Bản dùng để ra quyết định và bản được tính lại cần quan hệ rõ.

Ba loại thay đổi phải phân biệt:

| Thay đổi | Cách ghi |
|---|---|
| Sửa lỗi tính hoặc khôi phục dữ liệu trước thay đổi | giữ bản cũ/sai số, nguồn và cách sửa; tính lại đúng nghĩa khi có thể; nêu tác động tới target/so sánh |
| Đổi định nghĩa/tập đo | tạo bản chỉ số mới, kiểm tra tính tương đương/tính lại lịch sử từ nguồn tin cậy; nếu không thì báo hai giai đoạn khác nghĩa |
| Đổi mục tiêu/phạm vi do quyết định mới | giữ target cũ, actual theo bản cũ, lý do/quyền/hiệu lực bản mới; không đổi quá khứ thành đã đạt |

Cố định không có nghĩa giữ một lỗi đã biết cho nhất quán. Sửa đúng với lịch sử/bằng chứng; đừng dùng câu “baseline đã ký” để tiếp tục báo sai. Cũng không có nghĩa tự thay mọi baseline bất lợi thành một kỳ khác.

### 7.2. Chọn kỳ sau đủ điều kiện so

Ghi thời điểm áp dụng thật theo nhóm, mức sử dụng, giai đoạn học/chuyển tiếp và các thay đổi đồng thời. Không âm thầm bỏ giai đoạn khó để báo tốt, hoặc trộn nhóm chưa dùng vào nhóm đã dùng mà không giải thích. Có thể báo riêng giai đoạn ổn định/giai đoạn chuyển, với lý do đã được xác nhận.

Nếu baseline theo cohort vào hàng đợi và xem sau một khoảng, kỳ sau cần cách chọn/thời gian theo dõi tương ứng. Một cohort mới có nhiều hồ sơ còn mở chưa thể so như tất cả đã kết thúc. Giữ phân nhóm theo cấp, kênh hoặc loại phiếu có ý nghĩa khi có dữ liệu/quyền; tổng tốt có thể che một nhóm chờ nhiều hơn.

So cả tải công việc, người xử lý/quyền, lịch làm, cơ cấu tiền/chứng từ và nguồn log. Không chỉ so hai số cùng tên nhưng khác hoàn cảnh. Nếu không thể làm tương đương, mô tả giới hạn và dùng cách phân tích thích hợp thay vì khẳng định giống nhau.

### 7.3. Đọc mức tiến tới target mà không đổi nghĩa

Ví dụ **đơn giản hóa để luyện số học**, không là kết quả thật hoặc hai tập đã đủ tương đương: baseline mean60, target45, actual mean50 phút theo cùng đơn vị/định nghĩa.

```text
Chênh quan sát so baseline = 50 − 60 = −10 phút
Giảm tương đối = (60 − 50)/60 × 100% ≈ 16.67%
Actual chưa đạt target không quá 45 vì 50 > 45
Phần khoảng cách baseline → target đã đi được = (60 − 50)/(60 − 45)
                                                 = 10/15 ≈ 66.67%
```

Chỉ dùng cách tính “khoảng cách đã đi” khi baseline/target/công thức phù hợp và được giải thích; không là tỷ lệ giao dịch đạt hoặc bằng chứng mọi tiêu chí đạt. Nếu baseline bằng target, mẫu số bằng 0 nên không tính theo công thức này. Nếu chỉ số có chiều/ngưỡng khác, không sao công thức một cách máy móc.

Trước báo đạt, còn cần phần mở/đuôi, dữ liệu thiếu và điều kiện bắt buộc đi kèm. Mean45 trên hồ sơ đã bắt đầu nhưng bỏ toàn bộ backlog chưa tự đạt gói mục tiêu. 0 sai trong tập thiếu log chưa tự đạt 0 sai trên cohort đầy đủ.

### 7.4. Baseline giúp so sánh, không tự là đối chứng nhân quả

Mức trước thay đổi không nhất thiết là điều sẽ xảy ra nếu không triển khai: lưu lượng, cơ cấu phiếu, nhân sự/quyền hoặc mùa vụ có thể đổi. Có target cũng không làm actual tốt lên trở thành phần cải thiện do riêng giải pháp.

Muốn đánh giá đóng góp/nhân quả, cần kế hoạch bằng chứng phù hợp câu hỏi, chẳng hạn theo dõi nhiều kỳ, nhóm so sánh có căn cứ, triển khai theo đợt hoặc phương pháp được chuyên môn đánh giá xác nhận. Không tự coi nhóm bất kỳ là đối chứng tương đương hoặc bắt buộc một thiết kế thí nghiệm cho mọi quyết định. Có thể báo kết quả quan sát/giới hạn khi chưa đủ để quy tác động, thay vì bịa phần lợi ích do dự án.

CDC phân biệt đánh giá kết quả với đánh giá tác động so điều kiện nếu can thiệp không xảy ra. Bài chỉ tham khảo nguyên tắc giới hạn kết luận, không áp quy trình y tế cho phiếu. Xem [CDC Program Evaluation Framework 2024](https://www.cdc.gov/mmwr/volumes/73/rr/rr7306a1.htm).

Chờ giảm không tự là giờ lao động giảm; giờ thao tác giảm không tự là tiền mặt tiết kiệm. Không nhân mọi phút chờ với đơn giá để báo lợi ích hiện thực. Nếu có ước tính kinh tế, cần nguồn/giả định, chi phí triển khai/vận hành/hỗ trợ, cách dùng năng lực và tránh tính hai lần; chưa có dữ kiện trong bài để tính ROI thật.

## 8. Áp dụng trong các ca độc lập của module

### 8.1. Hoàn tiền: baseline phải ở đúng mức tác động

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi cả hai khoản được nguồn xác nhận thành công, expected tổng hoàn 500000, còn 400000. Các khoản hoàn là số nguyên dương. Ba lần nhận có thể chỉ hai ý định/tác động tiền.

Nếu cải tiến luồng hoàn, baseline có thể xem số tác động lặp, công sức đối soát và thời gian từ các mốc được chốt, không chỉ đếm API 2xx. Tách receipt, ý định, giao dịch nguồn và trạng thái, giữ khóa/nội dung/lần. Cùng tiền không tự là trùng, cùng mã khác payload cần hợp đồng. Khoản còn chờ/chưa biết không được cộng như hoàn thành.

Mục tiêu không thêm tác động khi replay phải kiểm chứng ở nơi tiền được ghi. Nếu nguồn đã hoàn nhưng cục bộ chưa biết, tra/đối soát trước gửi lại theo cơ chế, không tạo mã mới chỉ vì không thấy dòng. Màn hình còn 400000 chưa thay bằng chứng nguồn chỉ có đúng hai khoản. Nếu replay ghi thêm 200000 thì tổng 700000/còn 200000 là actual sai, không là baseline cho mức sai được phép.

500000 là tiền hoàn của bộ dữ kiện, không tự là chi phí dự án hoặc tiền tiết kiệm. Ngưỡng duyệt phiếu 20 triệu không tự áp sang quyền/điều kiện hoàn. Chưa có nhiều kỳ/định nghĩa/actual phù hợp thì chưa tính tỷ lệ vận hành thật hay lợi ích sau thay đổi. Bài không hoàn tiền thật.

### 8.2. Fit-Gap với đúng hai CRM

So sánh **hai phương án CRM**, giả lập CRM-A/CRM-B. Nhu cầu hiện trạng, dữ liệu chất lượng/thời gian/công sức được xác nhận có thể giúp đặt mục tiêu cho hành trình cần cải thiện. Hai phương án cần cùng tiêu chí, cohort, phiên bản/cấu hình và mức bằng chứng để đánh giá.

Một con số demo hoặc prototype/mock do nhóm dựng chưa tự là baseline hiện trạng hay actual của sản phẩm CRM thật. Chưa đủ đáp ứng/chi phí thì chưa chọn thắng hoặc cam kết lợi ích. Benchmark của bên cung cấp chưa là target phù hợp khi nguồn/mốc/người dùng khác. Không sửa nhu cầu/baseline để phương án ưa thích trông tốt hơn.

Khi đánh giá một quy trình lựa chọn, bảng Fit-Gap có nguồn là đầu ra; khi đánh giá công việc sau dùng CRM, cần baseline/target/actual của hành trình vận hành riêng. Không dùng số chức năng fit để thay bằng chứng tác động kinh doanh.

### 8.3. Ba hồ sơ nhà cung cấp độc lập

Ca nhà cung cấp có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Không đặt target chấm đủ ba rồi lấy giá/điểm bù điều kiện NCC-2 chưa chứng minh. Số hồ sơ nhận khác số đủ điều kiện/được chấm; ba nhận, hai đủ/hai chấm có thể đúng nguồn. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Nếu được phép bổ sung/xét lại, giữ nguồn/bằng chứng/kết luận/phiên bản từng lần, không viết quá khứ như đã đủ từ đầu hoặc dùng điểm CRM thay hồ sơ.

Nếu muốn giảm thời gian đánh giá, baseline cần mốc/khối lượng/điều kiện tương đương và quyền/chất lượng đi kèm. Bảng đánh giá hoàn tất chưa là evidence hiệu quả của nhà cung cấp sau sử dụng. Chưa có dữ kiện thì ghi câu hỏi/mục tiêu ứng viên, không bịa benchmark để chốt thắng.

### 8.4. API giao hàng: không lấy số receipt làm kết quả cuối

Đối soát theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001, đích nhận E1,E3,E3,E2. Có bốn receipts/ba cặp khóa duy nhất; E3 trùng, E2 muộn; cuối chuỗi E2 đã có. Không suy thứ tự chỉ từ tên mã hoặc mạng nhận.

Baseline cần đúng grain và gói nguồn/mốc: nhận, sự kiện duy nhất, khoảng trống/trạng thái xử lý và tác động theo hợp đồng. Đã thấy khóa chưa tự là đã xử lý xong; bản trùng phải nối cùng công việc để tra/tiếp tục, không làm lại tác động đã có. Cùng khóa khác nội dung cần xung đột, E2 cũ không được làm lùi chỉ vì tới sau E3.

Chưa thấy E2 ngay sau E3 không đủ gọi thất lạc, cần tập kỳ vọng, mốc/hạn và đối soát hai bên. eventId rỗng trong một bản nhận là lỗi định danh khác sự kiện không tới. Đề chưa cho nghĩa trạng thái cụ thể/chính sách thông báo, không tự gán E3 là Đã giao hoặc thêm target từ tình huống khác.

Mục tiêu tăng tốc nhận hoặc 2xx không thay kết quả nghiệp vụ; không gán sự kiện chưa tới độ trễ 0 để mean đẹp hơn. Khi đổi nguồn/kênh/phiên bản, giữ khả năng so sánh và phạm vi chìa khóa; chưa có dữ kiện đầy đủ thì baseline chỉ có giới hạn, không actual toàn hệ thống. Bài không replay hoặc gửi thông báo thật.

## 9. Bài tập thực hành

Các đề dùng dữ liệu giả lập. Chỉ lập thẻ chỉ số, bảng số liệu và kế hoạch, không sửa dữ liệu hay thao tác nghiệp vụ thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Phân biệt năm nội dung

Trong cùng bài cải tiến luồng phiếu, người soạn ghi: “Thời gian chờ 45 phút; hiện tại 60 phút; sau 8 tuần phải đạt; log thiếu thì nhập 0; phiếu từ 20 triệu vẫn do trưởng bộ phận nếu bận vì target tốc độ”.

Viết lại để phân biệt chỉ số, baseline có phạm vi/nguồn, target ứng viên, actual chưa có và điều kiện bắt buộc. Nêu gì cần xác nhận trước khi 45 phút thành mục tiêu thật. Không lấy 60 phút trong ví dụ làm dữ liệu tổ chức.

### Bài 2. Chọn tập trước thay đổi

Một nhóm muốn lấy ngày có chờ cao nhất của tháng làm baseline, dùng các phiếu đã xử lý xong trong ngày ở baseline, nhưng sau thay đổi dùng phiếu vào hàng đợi trong ngày. Nhân sự cũng đã được tăng trước ngày deploy, không được ghi trong hồ sơ. Đội chưa có nguồn mốc đáng tin cho một kênh.

Lập kế hoạch lựa chọn kỳ/cohort/mốc/bối cảnh, cách giữ kênh thiếu dữ liệu và nguồn bằng chứng. Có nhất thiết mọi sửa lỗi phải chờ baseline hoàn hảo không? Nếu phải sửa lỗi sai cấp ngay trong quyền, cần bảo toàn gì và giới hạn đánh giá thế nào?

### Bài 3. Tính và mô tả đường cơ sở

Dùng đúng bộ B1–B6 phần 5.3: bốn chờ đã kết thúc 20, 40, 60, 120 phút; B5 còn chờ có tuổi mở 180 phút tại 11:00; B6 thiếu mốc bắt đầu/chưa rõ trạng thái. Tính tổng/mean/median/max trên phần đủ dữ kiện và mô tả cả cohort.

Tập độc lập 100 phiếu đủ điều kiện, 90 xác định được cấp đầu gồm 84 đúng/6 sai, 10 chưa biết. Tính observed rate/coverage, nêu giới hạn toàn tập và khoảng khả dĩ do thiếu dữ liệu nếu cần. Biến thể nối tiếp nguồn đáng tin xác nhận 10 ca thiếu là 9 đúng/1 sai: lập baseline mới và cách giữ bản cũ. Không cộng 10 như cohort mới.

### Bài 4. Viết mục tiêu và điều kiện cân bằng

Với gói trước thay đổi, một người đề xuất mean chờ 45 phút và 0 sai cấp trong kỳ đánh giá T+8 tuần. Hãy ghi chúng là ứng viên chưa được xác nhận, nêu lý do/khả năng/phạm vi/cohort/nguồn/owner cần làm rõ, phần mở/thiếu phải đi cùng và điều kiện tiền–chứng từ–cấp/quyền không được vi phạm.

Viết một điều kiện trước dùng dữ liệu để kết luận và một điểm xem lại. Có thể chốt 45 chỉ từ bốn chờ kết thúc không? Nếu 0 sai trên phần có log nhưng còn hồ sơ chưa biết thì đã đạt target toàn cohort chưa?

### Bài 5. Phiên bản và actual

Ví dụ số học riêng: baseline mean 60, target 45, actual 50 phút theo giả định cùng định nghĩa/tập tương đương. Tính chênh phút, giảm tương đối và mức đi được trong khoảng baseline→target. Có đạt target không? Nếu baseline bằng target thì công thức khoảng cách còn dùng được không?

Biến thể khác: sau triển khai người soạn đổi định nghĩa từ gửi→duyệt xong sang hàng đợi→bắt đầu, hoặc hạ target sau khi thấy actual. Nêu cách giữ phiên bản/giới hạn và điều gì không được ghi như actual cũ. Có đủ suy toàn bộ chênh do giải pháp hoặc đổi mọi phút chờ thành tiền tiết kiệm không?

### Bài 6. Các ca độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định 300000/200000, thứ hai gửi trùng. Tính expected tổng/còn lại khi đã xác nhận; đề xuất grain/khóa/nguồn cho baseline chống tác động trùng. Có coi 500000 là tiền tiết kiệm hoặc lấy ngưỡng phiếu 20 triệu làm quyền hoàn không?

**b. Fit-Gap.** Hai CRM-A/CRM-B chỉ có demo/mock một phần, dữ liệu hiện trạng/đáp ứng/chi phí chưa đủ. Có dùng số demo làm baseline hoặc target thật, ghi toàn bộ fit/chọn thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM; NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc. Có đặt target chấm đủ ba rồi lấy điểm/giá bù điều kiện không? Chưa điểm/trọng số thì xếp hạng được không?

**d. API.** Nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất, nêu trùng/muộn/thiếu cuối và bằng chứng trước gọi thất lạc. Nếu chưa thấy một sự kiện, có gán độ trễ 0 để làm baseline tốt không?

## 10. Gợi ý tự đối chiếu

Các gợi ý là expected của dữ liệu giả lập, chưa là actual hoặc mục tiêu đã được xác nhận của tổ chức. Cách trình bày khác vẫn phù hợp nếu giữ nguồn, phạm vi, quyền và phần chưa biết.

### 10.1. Đối chiếu Bài 1

Chỉ số phải nêu chờ từ đâu tới đâu, trên đối tượng/tập/mốc nào. Nếu chọn định nghĩa bài, chờ tại cấp là từ vào hàng đợi sau đủ điều kiện tới bắt đầu xử lý. Baseline 60 chỉ có nghĩa trên bốn ca đủ dữ kiện trong bộ minh họa, cùng phần mở/chưa biết; chưa là dữ liệu thật. Target ứng viên là không quá 45 trong kỳ T+8 tuần đã định, còn actual sau chưa có.

Trước xác nhận 45 cần baseline đủ ý nghĩa theo kỳ/nhóm, nguồn/mốc đáng tin, cơ chế thay đổi nút thắt, nguồn lực/khả năng, owner và cách đo phần mở/đuôi/thiếu. Điều kiện đúng tiền/chứng từ/cấp/quyền giữ nguyên. Phiếu từ 20 triệu/FULL thuộc giám đốc, không đưa trưởng bộ phận vì bận để đạt tốc độ; tiền sai trước, MISSING trả bổ sung trước cấp. Log thiếu không tự là 0 hoặc đúng.

Một mục tiêu có ngày và số vẫn có thể thiếu cơ sở. Không gọi target đã được duyệt khi chỉ mới đề xuất, không dùng nó như điều kiện nghiệm thu thật nếu chưa có nguồn/quyết định tương ứng.

### 10.2. Đối chiếu Bài 2

Chọn kỳ theo chu kỳ/biến động và nhu cầu đánh giá, không lấy ngày xấu nhất chỉ vì dễ báo giảm. Giữ cohort và thời gian theo dõi nhất quán; tập đã kết thúc trong ngày khác tập vào trong ngày. Nêu các nhóm/cỡ tập/bối cảnh, nhân sự tăng và mốc áp dụng thật; không tự coi mọi dữ liệu trước deploy chưa chịu tác động.

Kênh thiếu dữ liệu cần được giữ trong inventory với giới hạn, nguồn cần thu/khôi phục và người nhận; không bỏ khỏi báo cáo rồi gọi toàn hệ thống. Đối soát hồ sơ/log/báo cáo, xác nhận grain/khóa/mốc và trạng thái. Nếu dùng ước lượng ban đầu, ghi rõ phương pháp/giới hạn, chưa thay baseline đo thật.

Không để sai cấp tiếp tục chỉ để thu baseline đẹp. Với sửa lỗi được giao, giữ input, nguồn quy tắc, bản/run lỗi và log/lịch sử có thể dùng, rồi sửa/kiểm chứng đúng phần. Báo giới hạn nếu chưa có một baseline đầy đủ trước can thiệp. Không tự tạo quyền triển khai hoặc cổng xin lại cho công việc đã được giao và đủ điều kiện.

### 10.3. Đối chiếu Bài 3

Bốn chờ kết thúc có tổng 240 phút, mean 60, median 50, max quan sát 120. Cohort sáu còn B5 tuổi mở 180 tại 11:00 và B6 chưa biết. Chưa có mean chờ kết thúc cho cả sáu; max 120 trên bốn ca không bao phủ tác vụ đang chờ 180. Không gán B5/B6 bằng 0, không biến B6 thành mở chỉ vì thiếu mốc bắt đầu.

Bộ cấp đầu: observed sai 6/90≈6.67%, coverage 90/100=90%; toàn 100 chưa xác định. Khoảng khả dĩ số học là 6%–16% nếu 10 ca chưa biết lần lượt đều đúng hoặc đều sai; đó không là khoảng tin cậy thống kê hoặc actual toàn tập.

Biến thể khôi phục đúng 10 ca cũ thành 9 đúng/1 sai cho tổng 93 đúng/7 sai trên 100, baseline hoàn thiện 7%, coverage 100%. Giữ bản cũ, bằng chứng lịch sử trước thay đổi, thời điểm/nguồn xác minh và lý do cập nhật. Không cộng thành 110, không dùng cấp hiện tại sau sửa làm cấp đầu hoặc ghi như ban đầu đã biết toàn bộ.

Nếu dữ liệu không khôi phục được từ nguồn đáng tin, giữ giới hạn/chưa biết và kế hoạch đo; không suy 7% từ bản giả lập sang dự án thật. Một nguồn đầy đủ trường vẫn cần kiểm tra đúng nghĩa/phạm vi.

### 10.4. Đối chiếu Bài 4

Viết target ứng viên có phạm vi/cohort/định nghĩa, kỳ T+8 tuần và giả định về khả năng. Mean không quá 45 trên tập chờ đã kết thúc phải đi cùng phần mở/tuổi tồn/thiếu, nhóm và tiêu chí xem lại; bốn ca minh họa chưa đủ chốt cho toàn đơn vị. Cần phân tích nút thắt, dữ liệu kỳ/nhóm và nguồn lực, không chọn chỉ vì giảm 25% trông hợp lý.

0 sai toàn cohort cần xác định đầy đủ từng cấp đầu/tính đủ điều kiện theo nguồn đáng tin; còn thiếu log thì chưa được báo toàn cohort đạt. Một điều kiện trước kết luận có thể là kiểm chứng mốc/khóa/cấp đầu và đối soát đủ tập, có owner/tiêu chí/evidence. Mốc xem lại có thể gắn T và kỳ đánh giá đề xuất, với người nhận và hành động khi giả định/độ bao phủ không đạt.

Giữ tiền nguyên dương trước; MISSING trả bổ sung trước cấp; FULL/hợp lệ dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc; quyền/tác động không lặp theo hợp đồng. Zero quan sát không chứng minh tương lai không thể có lỗi, mọi lỗi mới cần xử lý. Không biến mục tiêu tốc độ thành quyền bỏ điều kiện hoặc xóa cấp đầu sai.

### 10.5. Đối chiếu Bài 5

Actual 50 so baseline 60 giảm 10 phút, giảm tương đối 10/60≈16.67%. Khoảng mục tiêu là 60−45=15, đi được 10/15≈66.67%. Actual 50 vẫn lớn hơn 45 nên chưa đạt target; còn cần các điều kiện/bao phủ/phần mở đi kèm. Đây là ví dụ tính toán, chưa actual vận hành có thể quy cho giải pháp.

Baseline bằng target làm mẫu số 0, không dùng công thức khoảng cách đó. Các chỉ số có chiều/đơn vị khác cần công thức phù hợp, không sao một tỷ lệ cho mọi báo cáo.

Gửi→duyệt xong khác hàng đợi→bắt đầu, phải tạo bản định nghĩa, kiểm tra nguồn/tính lại lịch sử khi có thể hoặc báo hai giai đoạn khác nghĩa. Không sửa số cũ thành như đã đo theo bản mới nếu không có dữ kiện. Target đổi cần lý do/quyền/phạm vi/hiệu lực và giữ target/actual cũ; không hạ sau rồi tuyên bố quá khứ đạt.

Baseline không tự là đối chứng không can thiệp. Cần xem nhân sự, lưu lượng/cơ cấu, lịch/quyền, việc khác và thiết kế so sánh phù hợp trước quy tác động. Phút chờ không tự là giờ lao động/tiền mặt tiết kiệm; một ước tính cần nguồn/giả định/cost và tránh tính hai lần, khác lợi ích đã hiện thực.

### 10.6. Đối chiếu Bài 6

**a. Hoàn tiền:** expected tổng 500000/còn 400000 sau hai khoản thành công; replay thứ hai không thêm khoản thứ ba. Đếm riêng receipt, ý định và tác động tiền, nối mã đơn/ý định/nội dung/lần/giao dịch nguồn/trạng thái/số dư. Đích thiếu kết quả không chứng minh chưa hoàn, cần tra/đối soát trước retry theo hợp đồng. Cùng tiền không tự là trùng; cùng mã khác nội dung cần hành vi xung đột. 500000 là giá trị hoàn, chưa tiền tiết kiệm; ngưỡng phiếu không tự cấp quyền hoàn. Không thực hiện hoàn thật.

**b. Fit-Gap:** hai CRM vẫn là hai phương án. Demo/mock chỉ hỗ trợ phạm vi thử, chưa baseline hiện trạng hoặc actual sản phẩm/cấu hình thật. Target cần nguồn/nhu cầu/khả năng, không mặc định số bên bán đưa là cam kết phù hợp. Chưa đủ đáp ứng/chi phí thì chưa toàn bộ fit/chọn thắng. Không thay nhu cầu/baseline để hợp bên ưa thích.

**c. Nhà cung cấp:** NCC-2 chưa chứng minh đủ phải loại trước chấm; chỉ NCC-1/NCC-3 vào chấm ở lần xét này. Ba nhận/hai chấm có thể đúng theo grain/trạng thái; target chấm ba không cho bỏ điều kiện, giá/điểm không bù. Chưa điểm/trọng số thì chưa xếp hai bên. Ca độc lập CRM; bổ sung/xét lại nếu được phép giữ nguồn/bằng chứng/kết luận/phiên bản từng lần, không viết quá khứ thành đủ từ đầu.

**d. API:** bốn receipts, ba cặp khóa duy nhất, E3 trùng/E2 muộn theo nguồn, cuối chuỗi E2 đã tới. Trước gọi thất lạc cần tập kỳ vọng, mốc/hạn và đối soát nguồn–đích; eventId rỗng ở một bản nhận là lỗi dữ liệu riêng. Không gán sự kiện chưa tới độ trễ 0; giữ phần chờ/chưa biết và định nghĩa đúng. Đã thấy khóa/2xx chưa tự tác động xong; không để E2 cũ làm lùi vì tới sau hoặc cùng khóa khác payload bị ghi đè tùy ý. Đề chưa cho trạng thái/thông báo cụ thể thì không tự thêm.

## 11. Những lỗi thường gặp khi đặt baseline và target

| Lỗi | Cách sửa |
|---|---|
| Không có dữ liệu điền baseline 0 | ghi chưa đủ, nguồn/giới hạn và kế hoạch thu/khôi phục có owner |
| Chọn ngày xấu nhất hoặc kỳ thuận lợi sau khi xem số | chọn kỳ có lý do trước, giữ bối cảnh/biến động và lịch sử quyết định |
| Baseline là một số không định nghĩa | kèm chỉ số/grain/cohort/mốc/nguồn/phiên bản/độ bao phủ |
| Tập đã kết thúc so với tập mới vào | giữ cách chọn/thời gian theo dõi tương ứng hoặc báo giới hạn |
| Ngày deploy là mốc can thiệp duy nhất | ghi lúc áp dụng thật, đào tạo/nhân sự/đợt và thay đổi liên quan |
| Log thiếu coi đúng, hồ sơ mở coi 0 | giữ phần quan sát/mở/chưa biết, số ca và coverage |
| Khôi phục dữ liệu viết đè như đã biết từ đầu | giữ bản cũ/bản bổ sung, nguồn và thời điểm/giới hạn |
| Target là benchmark/demo chưa cùng nghĩa | đối chiếu nhu cầu/định nghĩa/bối cảnh/khả năng, ghi ứng viên khi chưa đủ |
| Có số/ngày là target đã khả thi | nêu cơ chế cải thiện, nguồn lực/phụ thuộc, owner và bằng chứng |
| Giảm chờ bằng bỏ chứng từ/sai cấp | giữ điều kiện bắt buộc và phép đo cân bằng |
| 0 sai trong phần có log gọi toàn cohort đạt | xác định đủ cohort/nguồn đúng; không xóa nhóm chưa biết |
| Sửa cấp sau xóa sai đầu | giữ lịch sử/dữ kiện/bản, phân biệt đổi dữ kiện đúng với sửa lỗi |
| Đổi định nghĩa hoặc hạ target để báo đạt | quản lý bản/lý do/hiệu lực, giữ actual/target cũ và giới hạn |
| Mẫu số 0 vẫn báo 0% lỗi/100% tiến độ | báo không có tập phù hợp hoặc không tính theo công thức |
| Trước–sau khác nhau tự là do giải pháp | dùng thiết kế/bối cảnh/bằng chứng phù hợp, giới hạn khẳng định |
| Phút chờ giảm tự thành tiền đã tiết kiệm | phân biệt chờ/công sức/năng lực/cost, ước tính khác actual |
| Đo lường trở thành lý do để lỗi bắt buộc tiếp tục | giữ bằng chứng sẵn, sửa trong quyền, nêu giới hạn đánh giá |

Một gói baseline và target có thể sử dụng cần chỉ ra điều gì đã đo trước thay đổi, phần nào chưa biết, mức mong muốn có cơ sở gì và tới đâu thì được kết luận. Giữ những liên kết đó giúp nhóm học từ actual và điều chỉnh đúng phần, thay vì để một số tham chiếu hoặc mục tiêu đẹp thay bằng chứng về công việc.
