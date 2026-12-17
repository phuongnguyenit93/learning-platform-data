# Phân biệt tương quan với quan hệ nhân quả khi diễn giải kết quả

## 1. Mục tiêu của bài học

Sau khi đổi luồng xử lý, thời gian chờ giảm và số phiếu sai cấp ít đi. Nhóm có thể ghi nhận thay đổi đó, nhưng chưa chắc toàn bộ chênh lệch do giải pháp: lưu lượng, cơ cấu phiếu, nhân sự hoặc cách ghi log cũng có thể đổi. Nếu nhầm sự đi cùng nhau với quan hệ nhân quả, BA dễ đề xuất mở rộng một cách làm chưa được chứng minh hoặc loại bỏ một cách làm đang hữu ích.

Bài học giúp người học nối **quan sát → câu hỏi nguyên nhân → các giải thích có thể có → bằng chứng phù hợp → kết luận và quyết định có giới hạn**. Mục tiêu không phải tránh mọi kết luận, mà là dùng mức khẳng định đúng với dữ kiện và biết bước tiếp theo nào có ích.

Sau bài này, người học có thể:

- Phân biệt liên hệ quan sát, diễn tiến trước–sau và thay đổi do một can thiệp gây ra.
- Đặt câu hỏi phản thực: cùng đối tượng sẽ có kết quả thế nào nếu không áp dụng thay đổi được xét?
- Nhận ra yếu tố gây nhiễu, chiều ngược, chọn mẫu, cơ cấu nhóm và thay đổi phép đo.
- Diễn giải đúng chờ/sai cấp, log thiếu, chênh điểm phần trăm và thay đổi tương đối.
- Đọc một phép so nhóm hoặc chênh lệch của chênh lệch cùng những giả định cần có.
- Chọn bằng chứng bổ sung và viết báo cáo có ích cho quyết định, không vượt quá phạm vi.

Mọi tên giải pháp, mã, số liệu, nhóm, mốc và cách đo bổ sung trong bài là **giả lập hoặc đề xuất**, không phải kết quả thực của tổ chức. Quy tắc/dữ kiện nguồn được nêu tại ca tương ứng. Các bộ dữ liệu độc lập không cộng chung; bài không thực hiện thử nghiệm, gọi API, hoàn tiền hoặc thay đổi hệ thống thật.

## 2. Hai câu hỏi khác nhau: đi cùng nhau và gây ra thay đổi

### 2.1. Tương quan là một loại bằng chứng về liên hệ

Trong bài, “tương quan” được dùng theo nghĩa rộng là các biến/nhóm có liên hệ trong dữ liệu quan sát. Ví dụ giả lập: nhóm dùng giải pháp mới có thời gian chờ thấp hơn, hoặc số giờ hỗ trợ và số lỗi cùng tăng theo ngày. Chưa cần tính một hệ số tương quan để thấy nhóm đang diễn giải một liên hệ.

| Phát biểu | Nó đang nói gì? | Điều còn thiếu nếu muốn quy nguyên nhân |
|---|---|---|
| Nhóm dùng cách mới có chờ thấp hơn nhóm dùng cách cũ | khác biệt quan sát giữa các nhóm | các nhóm khác nhau ở đâu, vì sao được chọn và kết quả nếu không đổi |
| Sau ngày áp dụng, tỷ lệ sai cấp thấp hơn | thay đổi theo thời gian | xu hướng trước đó, thay đổi đồng thời và cách đo |
| Phiếu được hỗ trợ nhiều có nhiều lỗi hơn | liên hệ giữa hỗ trợ và lỗi trong tập | hỗ trợ gây lỗi hay hồ sơ khó/lỗi trước được hỗ trợ nhiều? |
| Luồng mới làm tỷ lệ sai cấp giảm | khẳng định nhân quả | thiết kế/bằng chứng cho phần thay đổi do luồng, giới hạn và giả định |

Tương quan có thể giúp dự báo, ưu tiên điều tra hoặc phát hiện nhóm có vấn đề. Nó không vô ích vì chưa chứng minh nhân quả. Tuy nhiên, dự báo nhóm có nhiều lỗi khác với kết luận can thiệp vào một biến sẽ làm lỗi giảm.

Nếu dùng hệ số như Pearson, cần hiểu nó đo liên hệ tuyến tính và chịu ảnh hưởng phạm vi dữ liệu/điểm bất thường; hệ số gần 0 chưa tự là không có mọi kiểu liên hệ. Hệ số cao, biểu đồ đẹp hoặc giá trị thống kê có ý nghĩa cũng chưa tự giải quyết câu hỏi nguyên nhân. Bài tập trung vào thiết kế lập luận, không yêu cầu tính hệ số.

### 2.2. Nhân quả đặt câu hỏi về cùng một can thiệp có phạm vi

Câu hỏi nhân quả ví dụ: “Với những phiếu/nhóm được xét, nếu áp dụng cơ chế định tuyến mới thay cho cơ chế đang có, kết quả chờ/sai cấp sẽ khác thế nào, trong kỳ nào?”. Cần chỉ rõ thay đổi, đối tượng, cách áp dụng và kết quả; “hệ thống mới có hiệu quả” còn quá rộng.

Ta quan sát một đối tượng trong điều kiện thực đã xảy ra, không đồng thời thấy chính nó ở cùng thời điểm/bối cảnh trong điều kiện còn lại. **Phản thực** là kết quả sẽ có nếu can thiệp được xét không xảy ra hoặc một phương án thay thế đã định được dùng. Nhóm so sánh, chuỗi thời gian và các phương pháp khác cố gắng tạo cơ sở ước lượng điều đó, với những giả định riêng.

Một baseline trước thay đổi hữu ích nhưng không tự là phản thực của kỳ sau: kỳ sau dù không đổi phần mềm vẫn có thể ít phiếu hơn. Nhóm khác bất kỳ cũng chưa tự là đối chứng phù hợp. J-PAL giải thích đánh giá tác động bằng so kết quả thực với điều sẽ xảy ra nếu không có can thiệp, và vì sao cần nhóm so sánh có căn cứ. Xem [J-PAL — Why Randomize?](https://www.povertyactionlab.org/why-randomize?lang=en).

### 2.3. Thứ tự thời gian và cơ chế cần có nhưng chưa đủ

Nguyên nhân được nêu phải đi trước tác động tương ứng; ngày sửa tài liệu sau khi số liệu đã giảm không giải thích được mức giảm trước đó. Nhưng “A xảy ra rồi B xảy ra” chưa chứng minh A gây B. Có thể một yếu tố khác thay đổi cùng lúc hoặc xu hướng B đã có từ trước.

Một cơ chế hợp lý, chẳng hạn đúng cấp giúp bớt chuyển việc qua lại, giúp đặt câu hỏi và tìm evidence. Nó chưa cho biết cơ chế đã xảy ra thật, có đủ lớn để tạo chênh quan sát hay có bị nút thắt khác triệt tiêu. Cần nối tới hành vi, mốc, tác vụ và dữ liệu phù hợp.

Ngược lại, thiếu tương quan tổng hợp không tự chứng minh giải pháp không có tác dụng. Tác dụng có thể khác theo nhóm, bị thay đổi lưu lượng che hoặc chưa đủ dữ liệu để nhận diện. Cũng không dùng khả năng đó để khẳng định tác dụng khi chưa có bằng chứng.

## 3. Chốt kết quả cần đo trước khi hỏi nguyên nhân

### 3.1. Quy tắc nguồn cho ca phiếu

Tình huống trung tâm là **giả lập** về đánh giá thay đổi xử lý phiếu. Quy tắc nguồn:

1. Trước tiên, số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước khi chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận; từ 20000000 đồng giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp, với mốc/tập đo được làm rõ.

FULL nghĩa đã được xác minh đủ cho đúng bộ chứng từ/bản, không chỉ upload thành công. MISSING là thiếu đã xác nhận; UNKNOWN/lỗi nguồn chưa tự là FULL hoặc MISSING. Hướng chờ xác minh khi chưa biết là **đề xuất cần xác nhận**, không phải cấp duyệt mới của nguồn.

0 đồng đồng thời MISSING phải xử lý tiền sai trước, chưa chọn cấp. 12000000/MISSING trả bổ sung trước cấp. 19999999/FULL thuộc trưởng bộ phận, 20000000/FULL thuộc giám đốc. Không làm tròn, đổi expected theo sản phẩm đang sai hoặc giảm mức kiểm tra để chỉ số tốc độ đẹp hơn.

### 3.2. Hai định nghĩa đo đề xuất

```text
Chờ tại cấp đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ

Sai cấp lần đầu = phiếu đủ điều kiện có cấp thực đầu sai theo nguồn
                 / phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền/FULL đạt và tác vụ đã ghi. Bắt đầu xử lý khác duyệt xong. Mốc gửi→duyệt xong, chờ xác minh hoặc chờ bổ sung là các đại lượng khác cần định nghĩa riêng. Cùng đơn vị, múi giờ/lịch, khóa tác vụ/lần và nguồn mốc phải được xác nhận.

So cấp thực với nguồn đúng trên cùng dữ kiện/bản, không chỉ cấp dự kiến trong request. Sửa cấp sau không xóa sai đầu; dữ kiện đổi hợp lệ cần lịch sử để phân biệt với lỗi. Phiếu tiền sai/MISSING vẫn được định tuyến là vi phạm tiếp nhận riêng dù ngoài mẫu số đủ điều kiện này. Sai người có quyền quyết định là vấn đề quyền riêng dù cấp được chọn đúng.

### 3.3. Dữ liệu chưa đủ có thể làm chênh lệch trông như hiệu quả

Bộ thời gian **giả lập độc lập**: W1 vào 08:00, bắt đầu 08:30 → chờ kết thúc 30 phút. W2 vào 08:10, xác nhận vẫn chờ lúc 11:00 → tuổi mở 170 phút, chưa có chờ kết thúc. W3 thiếu mốc bắt đầu và chưa rõ trạng thái → chưa biết, không tự là mở hoặc 0.

Chỉ trung bình phần chờ kết thúc trong bộ này là 30 phút trên một ca W1, không phải cả ba. Nếu kỳ sau chỉ lấy W1 còn kỳ trước bao gồm những ca chờ lâu đã xong, số mean thấp hơn có thể do cách chọn tập. Không trộn tuổi mở 170 với 30 như cùng đại lượng hoặc bỏ phần mở/chưa biết không giải thích.

Tập **giả lập khác** có 10 phiếu đủ điều kiện, 9 đủ log cấp đầu gồm 8 đúng/1 sai, 1 chưa xác nhận cấp thực. Sai cấp quan sát là 1/9≈11.11%, bao phủ 9/10=90%; toàn 10 chưa biết. Không dùng 1/10 như ca thiếu chắc đúng. 90% không là ngưỡng chấp nhận được cho sẵn; mẫu số 0 không tự là 0% lỗi.

Nếu trước log thiếu tập trung ở kênh khó còn sau ghi đủ, tỷ lệ có thể tăng chỉ vì quan sát tốt hơn. Ngược lại, mất log lỗi có thể làm tỷ lệ đẹp đi. Cần biết cách ghi/ánh xạ/cohort có đổi không trước khi quy chênh cho giải pháp. Log đầy đủ vẫn cần kiểm tra đúng nghĩa; số trường không NULL không tự là sự thật đã xác minh.

## 4. Tình huống: số liệu trước–sau tốt lên

### 4.1. Đề bài nhỏ trước khi diễn giải

Bộ **giả lập**, độc lập với W1–W3 và bộ 10 phiếu: kỳ trước có 100 phiếu đủ điều kiện/đủ bằng chứng cấp đầu, 10 sai; kỳ sau có 100 phiếu đủ điều kiện/đủ bằng chứng, 4 sai. Định nghĩa và cách kiểm tra nguồn cấp giữ nguyên. Một luồng mới được áp dụng trước kỳ sau.

Người soạn báo cáo muốn viết: “Luồng mới làm sai cấp giảm 60%, nên mở mọi đơn vị.” Chưa có dữ kiện về cơ cấu tiền/kênh, nhân sự, lưu lượng theo ngày, lựa chọn đơn vị hoặc thay đổi đồng thời. Hãy tính chênh quan sát, viết lại câu báo cáo và liệt kê bằng chứng cần thêm trước khi xem xét mở rộng.

### 4.2. Phần số học và phần nguyên nhân khác nhau

```text
Trước: 10/100 = 10%
Sau: 4/100 = 4%
Chênh tỷ lệ sau − trước = −6 điểm phần trăm
Giảm tương đối so với mức trước = (10% − 4%)/10% = 60%
```

Câu có căn cứ: **“Tỷ lệ sai cấp quan sát giảm từ 10% xuống 4% trên hai tập đủ bằng chứng theo cùng định nghĩa.”** Có thể nêu mức giảm 6 điểm phần trăm hoặc 60% tương đối, đúng đơn vị/phạm vi. Không viết giảm 60 điểm phần trăm hoặc chỉ “giảm 6%” nếu muốn nói chênh điểm phần trăm.

Dữ kiện chưa chứng minh toàn bộ mức giảm do luồng mới, mức giảm sẽ lặp ở nơi khác hoặc mọi điều kiện triển khai đã đạt. Bốn ca sai kỳ sau vẫn vi phạm nguồn và cần xác minh/khắc phục trong quyền; cải thiện tương đối không cấp quyền sai thẩm quyền còn lại.

Ghi nhận quan sát không đồng nghĩa phủ nhận giải pháp. Nó giữ kết luận đúng mức và hướng bước phân tích tiếp: cơ chế có hoạt động, nhóm có cùng đặc điểm, có thay đổi khác hoặc sai phép đo không? Chưa đủ causal evidence không ngăn xử lý một ca sai quy tắc đã rõ.

### 4.3. UAT đạt và một ca tái hiện lỗi nói được gì?

UAT hoặc ca kỹ thuật có thể chứng minh hành vi trên dữ kiện/bản/điều kiện đã thử. Ví dụ giả lập ca 20000000/FULL trả trưởng bộ phận chứng minh không đáp ứng nguồn trong ca đó. Nếu tái hiện có kiểm soát tìm ra nhánh sai rồi sửa/chạy lại, bằng chứng có thể hỗ trợ cơ chế kỹ thuật ở phạm vi đó.

Điều này khác khẳng định sửa đó gây toàn bộ mức giảm 60% ở mọi phiếu vận hành. Còn cần tỷ lệ ca bị ảnh hưởng, mức áp dụng và các yếu tố khác. Một ca không chứng minh tổng lỗi thực tế, một bộ UAT đạt không tự chứng minh giá trị sau triển khai hoặc dữ liệu chuyển chưa được thử.

Nếu expected cũ tại 20 triệu ghi trưởng bộ phận và actual cũng vậy, PASS đó dùng chuẩn sai. Giữ run cũ, sửa expected theo nguồn giám đốc, xử lý thực thi và thử lại phần liên quan; không dùng PASS sai làm mắt xích của câu chuyện hiệu quả.

## 5. Những đường giải thích khác cần xem

### 5.1. Yếu tố gây nhiễu: một nguyên nhân chung

Giả lập đơn vị có nhân sự nhiều kinh nghiệm hơn vừa được chọn dùng luồng mới trước, vừa vốn xử lý phiếu nhanh hơn. Nếu so đơn vị dùng mới với đơn vị chưa dùng, kinh nghiệm có thể ảnh hưởng cả việc vào nhóm và kết quả. Khác biệt chờ chưa tự là tác dụng của phần mềm.

Sơ đồ **giả thuyết để điều tra**, không khẳng định đây là dữ kiện thật:

```mermaid
flowchart LR
    C[Kinh nghiệm hoặc năng lực đơn vị] --> X[Được chọn áp dụng trước]
    C --> Y[Thời gian chờ hoặc sai cấp]
    X --> M[Cách tiếp nhận và định tuyến]
    M --> Y
```

Có thể có đường từ X qua cơ chế M tới Y, đồng thời có đường qua nguyên nhân chung C. Cần nguồn/quan sát để biết các yếu tố có thực sự hiện diện, khi nào và ảnh hưởng ra sao. Vẽ mũi tên không tự chứng minh quan hệ; nó giúp xác định câu hỏi và dữ kiện cần thu.

Các yếu tố khác **có thể cần xem**, tùy tình huống: lưu lượng/kênh, độ phức tạp chứng từ, cơ cấu tiền, mùa vụ, quyền/giờ làm việc, người nhận, đợt dọn backlog, nguồn dữ liệu và thay đổi chính sách. Không bắt mọi đánh giá thu tất cả trường; ưu tiên những yếu tố có cơ sở có thể ảnh hưởng chọn nhóm hoặc kết quả.

### 5.2. Chiều ngược và chọn hỗ trợ theo nhu cầu

Giả lập log cho thấy người được hỗ trợ nhiều có tỷ lệ sửa lại cao. Có thể hỗ trợ chưa hiệu quả, nhưng cũng có thể hồ sơ lỗi/khó **khiến** họ phải nhờ hỗ trợ nhiều. Hoặc cùng một độ khó tạo cả hai. Cắt hỗ trợ chỉ từ liên hệ này có thể làm việc xấu đi.

Cần biết vấn đề xuất hiện trước hay sau lần hỗ trợ, ai được chọn hỗ trợ, loại nhiệm vụ, mức trợ giúp và kết quả tiếp theo. Nếu muốn đánh giá cách hỗ trợ, định nghĩa can thiệp/nhóm/kết quả; đừng so người tự chọn hỏi với người không hỏi rồi mặc định ban đầu tương đương.

Chiều ngược cũng gặp khi đơn vị chậm được ưu tiên nâng cấp. Sau áp dụng, nhóm mới vẫn chậm hơn nhóm chưa áp dụng; điều đó chưa tự chứng minh nâng cấp làm chậm. Nhóm có thể vốn chậm hơn và đã cải thiện một phần; cần dữ liệu trước và thiết kế so sánh phù hợp.

### 5.3. Chọn mẫu và chỉ nhìn người/tác vụ còn quan sát được

Chỉ khảo sát người hoàn tất thành công bỏ nhóm bỏ dở; chỉ tính chờ trên tác vụ đã bắt đầu bỏ nhóm tồn lâu; chỉ giữ hồ sơ đủ log có thể bỏ đúng kênh bị lỗi. Lúc đó số đo mô tả phần được quan sát, không tự mô tả toàn bộ đối tượng đích.

Cần báo số vào tập, số bị loại/mất dấu, lý do và phân bố khi có thể xác minh. Nếu trước–sau tỷ lệ mất dữ liệu khác, chênh chỉ số có thể do điều đó. Không tự gán nhóm thiếu là đúng/sai, không loại họ mà vẫn gọi toàn tập.

Khảo sát hài lòng cao cũng có thể đi cùng chờ thấp vì ai nhận kết quả tốt dễ phản hồi hơn. Phản hồi định tính vẫn có giá trị để hiểu trải nghiệm, nhưng cách lấy mẫu/phạm vi cần rõ trước suy ra mức tác động toàn người dùng.

### 5.4. Quay về mức thường gặp sau một điểm bất thường

Giả lập một tuần có chờ đặc biệt cao nên nhóm quyết định thay luồng. Tuần sau chờ giảm. Có thể phần giảm do giải pháp, cũng có thể tuần đầu có sự cố ngắn hạn và hoạt động vốn sẽ trở lại bình thường. Nếu chọn một điểm xấu nhất làm baseline, dễ gán sự quay về này cho thay đổi.

Xem nhiều kỳ trước/sau, sự cố, lưu lượng và lịch can thiệp giúp đánh giá. Không gọi mọi giảm sau cao điểm là hiện tượng này đã được chứng minh, cũng không bỏ dữ liệu khó chỉ để đường xu hướng đẹp. Giữ bản/cohort/mốc và bối cảnh có nguồn.

### 5.5. Cơ cấu nhóm thay đổi: tổng tốt hơn dù từng nhóm không đổi

Bộ **giả lập độc lập** với ví dụ 10%→4%; mọi phiếu trong bảng tiền hợp lệ/FULL, có đủ bằng chứng cấp thực đầu theo cùng định nghĩa. Nhóm được xác định từ **số tiền trước định tuyến**, không từ cấp actual sai/đúng.

| Nhóm theo nguồn | Trước: tổng / sai | Trước: tỷ lệ | Sau: tổng / sai | Sau: tỷ lệ |
|---|---:|---:|---:|---:|
| Dưới 20000000 | 20 / 1 | 5% | 80 / 4 | 5% |
| Từ 20000000 | 80 / 16 | 20% | 20 / 4 | 20% |
| Tổng | 100 / 17 | 17% | 100 / 8 | 8% |

Tỷ lệ tổng giảm 9 điểm phần trăm, trong khi mỗi nhóm giữ nguyên tỷ lệ. Nhóm vốn có tỷ lệ quan sát thấp hơn chiếm phần lớn ở kỳ sau. Vì vậy chưa thể nói cách xử lý trong từng nhóm đã tốt lên chỉ từ tổng.

Nếu dùng cùng cơ cấu tham chiếu **đề xuất minh họa** 50% mỗi nhóm để so, cả hai kỳ đều cho 0.5×5% + 0.5×20% = 12.5%. Đây là phép chuẩn hóa mô tả theo trọng số đã chọn, không phải tỷ lệ actual toàn tập hoặc một ước lượng nhân quả tự động. Chọn trọng số cần câu hỏi/nguồn/lý do, không lựa sau để ra kết quả muốn có.

Bảng chỉ cho thấy thay đổi cơ cấu giải thích chênh tổng trong bộ số này; nó không chứng minh giải pháp không có mọi tác dụng khác. Hai nhóm có thể còn khác về kênh/chứng từ/nhân sự; tỷ lệ trong nhóm cùng số không bảo đảm mọi yếu tố bên trong bất biến. Tất cả ca sai vẫn cần xử lý theo nguồn, tỷ lệ 5% hay 20% không là mức sai được phép.

### 5.6. Thay đổi đo lường hoặc lỗi tổng hợp

Đổi từ thời gian gửi→duyệt xong sang hàng đợi→bắt đầu thường làm đại lượng khác nhau, không có một mức giảm “chờ” so được chỉ vì giữ tên cũ. Reset mốc vào ngày chuyển hệ thống cũng có thể làm số phút giảm giả. Cấp đầu bị ghi đè bằng cấp sửa sau có thể làm sai cấp trông bằng 0.

Khóa/grain cũng quan trọng: một ý định retry có nhiều receipts, một hồ sơ có nhiều tác vụ/lần. Join nhiều–nhiều có thể nhân số dòng, tiền và lỗi. COUNT(DISTINCT hồ sơ) lại có thể che một hồ sơ tạo hai tác động. Cần đối soát nguồn/đích theo khóa và mục tiêu trước tính tỷ lệ; không dùng DISTINCT hoặc SUM(DISTINCT amount) chữa mù.

Một đồ thị thời gian hoặc hệ số thống kê không tự phát hiện tất cả lỗi định nghĩa đó. Trước tìm nguyên nhân nghiệp vụ, xác nhận đang đo cùng kết quả trên tập/mốc/nguồn có thể so sánh.

## 6. Chọn thiết kế tăng độ tin cậy của kết luận

### 6.1. Trước–sau và nhiều kỳ có vai trò nhưng có giới hạn

Theo dõi một nhóm trước–sau giúp mô tả thay đổi và tìm thời điểm cần điều tra. Nhiều điểm dữ liệu có thể giúp xem xu hướng/mùa vụ/độ trễ khác với chỉ hai con số. Tuy nhiên một thay đổi khác đúng lúc vẫn có thể giải thích chênh, và điểm dữ liệu liên tiếp có thể không độc lập.

Hướng dẫn QPIE của HM Treasury lưu ý trước–sau không có nhóm so sánh thường cho cơ sở yếu để quy chênh cho can thiệp, nhất là chỉ có một điểm trước và sau. Bài dùng nhận định về thiết kế này để giới hạn câu báo cáo, không áp quy trình chính phủ Anh cho doanh nghiệp. Xem [Quality in Policy Impact Evaluation](https://www.gov.uk/government/publications/the-magenta-book/quality-in-policy-impact-evaluation-qpie-html).

Nếu dùng phân tích chuỗi thời gian có điểm can thiệp, cần chuyên môn về xu hướng, mùa vụ, sự phụ thuộc theo thời gian, thời điểm áp dụng và thay đổi đồng thời. Không chỉ kẻ một đường dọc trên dashboard rồi coi bước nhảy sau đó là tác động đã được xác định.

### 6.2. Nhóm so sánh cần tương đồng ở điều có ý nghĩa

Một đơn vị khác có thể giúp xem xu hướng chung, nhưng phải biết vì sao nó phản ánh điều nhóm áp dụng sẽ gặp nếu không đổi. Nhóm khác cấp duyệt, nguồn chứng từ, lịch làm hoặc năng lực có thể không so trực tiếp được. Nhóm tự nguyện áp dụng trước có thể vốn khác nhóm còn lại.

Có thể ghép/điều chỉnh theo yếu tố trước can thiệp có cơ sở và dữ liệu đủ; điều đó vẫn không tự loại yếu tố chưa đo. Không chọn biến chỉ vì nó cải thiện kết quả mong muốn. Phân nhóm theo kết quả sau can thiệp, ví dụ chỉ giữ người đã dùng thành thạo, có thể tạo sai lệch thay vì sửa nó.

Cơ chế trung gian cũng cần thận trọng: nếu luồng mới làm giảm số lần chuyển người xử lý, việc điều chỉnh bỏ toàn bộ khác biệt số lần chuyển có thể loại chính phần cơ chế muốn đo khi hỏi tổng tác dụng. Với mục tiêu phân tách cơ chế, cần thiết kế/câu hỏi riêng. Không “đưa mọi cột vào hồi quy” rồi coi hệ số còn lại chắc là nhân quả.

### 6.3. Phân bổ ngẫu nhiên: thiết kế, không phải tự chọn nhóm

Nếu phù hợp nhiệm vụ/quyền và điều kiện triển khai, có thể phân bổ đơn vị/người/hồ sơ vào các phương án hợp lệ trước khi kết quả xảy ra. Ngẫu nhiên giúp giảm khác biệt có hệ thống giữa nhóm theo kỳ vọng; không đảm bảo hai nhóm nhỏ giống nhau tuyệt đối ở mọi đặc điểm hoặc tự giải quyết mất dữ liệu, không tuân thủ và ảnh hưởng lan sang nhau.

Chọn ngẫu nhiên người để khảo sát khác với phân bổ ngẫu nhiên phương án áp dụng. Cũng không được đổi nhóm sau khi xem ai làm tốt rồi vẫn gọi thử ngẫu nhiên. Cần ghi đơn vị phân bổ, cách thực hiện, kết quả/tập/mốc và cách phân tích trước; giữ lịch sử người được phân và mức thực tế sử dụng.

Ví dụ **đề xuất** có thể so hai cách trình bày hướng dẫn đều đúng quy tắc trong môi trường/phạm vi được giao. Không cố tình cho một nhóm duyệt sai cấp, hoàn trùng hoặc bỏ điều kiện bắt buộc để có đối chứng. Lỗi đã rõ cần sửa trong quyền; bảo toàn bằng chứng và nêu giới hạn đánh giá thay vì để lỗi tiếp tục chỉ để đo.

Nếu dùng nhóm chung người duyệt/hàng đợi, phương án này có thể ảnh hưởng cả nhóm kia; phân bổ ở cấp hồ sơ chưa chắc tạo các đơn vị độc lập. Cần xem việc chia nhóm, nhiễm chéo và cách theo dõi/bất định với người có chuyên môn, không tự tuyên bố một A/B nhỏ đã chứng minh toàn dịch vụ.

### 6.4. Chênh lệch của chênh lệch: phép tính cùng giả định

Bộ **giả lập độc lập** sau chỉ minh họa số học. Mỗi số là trung bình chờ tại cấp theo cùng định nghĩa trên tập được giả định đã có đầy đủ dữ kiện và cách theo dõi tương ứng. Nhóm A áp dụng một thay đổi, B chưa áp dụng. Chưa có dữ liệu nhiều kỳ trước, cơ cấu hoặc bất định thống kê.

| Nhóm | Trước | Sau | Chênh sau − trước |
|---|---:|---:|---:|
| A | 60 phút | 40 phút | −20 phút |
| B | 50 phút | 40 phút | −10 phút |

```text
Chênh lệch của chênh lệch = (40 − 60) − (40 − 50)
                          = −20 − (−10) = −10 phút
```

Phép tính mô tả A giảm thêm 10 phút so với thay đổi của B. Để diễn giải như ước lượng tác động, cần cơ sở rằng **nếu A không áp dụng, xu hướng của A và B sẽ đi tương ứng theo giả định xu hướng song song**, cùng các điều kiện thích hợp về thành phần, không có cú sốc riêng, lan tác động hoặc thay đổi đo làm lệch so sánh. Hai nhóm không bắt buộc có cùng mức ban đầu, nhưng chỉ một điểm trước chưa chứng minh được giả định xu hướng.

Dữ liệu nhiều kỳ trước có thể giúp đánh giá tính hợp lý, không chứng minh chắc xu hướng phản thực tương lai. Nếu A đồng thời tăng nhân sự còn B không, phép tính trên có thể lẫn tác dụng nhân sự. Nếu B được hỗ trợ từ A, nó có thể không còn là nhóm không chịu ảnh hưởng. Không gán −10 là actual tác động của phần mềm từ bảng bốn số.

Magenta Book Annex A mô tả difference-in-difference cùng giả định về xu hướng nếu không can thiệp. Xem [Magenta Book — Analytical methods, mục A2.7](https://www.gov.uk/government/publications/the-magenta-book/magenta-book-annex-a-analytical-methods-for-use-within-an-evaluation-html). Bài không đưa một công thức thay cho đánh giá dữ liệu/thiết kế hoặc yêu cầu mọi BA tự thực hiện mô hình chuyên sâu.

### 6.5. Bằng chứng cơ chế và định tính cần kiểm tra giả thuyết cạnh tranh

Walkthrough, quan sát, nhật ký tác vụ, phỏng vấn và trường hợp cụ thể có thể làm rõ việc áp dụng, nút thắt và cơ chế. Ví dụ giải pháp được dùng ở đâu, có bớt bước chuyển sai thật không, người duyệt có nhận đúng việc không? Các nguồn cần đúng thời điểm/khóa và cách thu, không chỉ chọn lời khen phù hợp câu chuyện.

Viết trước điều sẽ thấy nếu giả thuyết đúng và điều sẽ làm nó yếu đi. Nếu nói giảm chờ do định tuyến đúng, tìm thay đổi số lần chuyển và các mốc tương ứng; nếu mọi cải thiện xảy ra trước áp dụng, giả thuyết thời gian cần xem lại. Nếu chỉ một nhóm được lợi, tìm bối cảnh/cơ chế thay vì tự mở rộng cho tất cả.

Bằng chứng định tính có phương pháp có thể hỗ trợ giải thích/đánh giá đóng góp, không chỉ là minh họa. Nhưng một câu “người dùng thấy tốt” chưa định lượng được số phút hoặc phần trăm tác động do giải pháp. Khi chưa có ước lượng đáng tin, giữ kết luận mô tả/cơ chế và phần cần kiểm chứng thay vì điền một số nguyên nhân giả.

### 6.6. Bất định thống kê và ý nghĩa thực tiễn khác nhau

Tập nhỏ, tỷ lệ hiếm, dữ liệu lặp theo người/đơn vị và chuỗi thời gian ảnh hưởng độ bất định. Cần phương pháp phù hợp đơn vị phân bổ/quan sát; không tự tính mỗi receipt là một mẫu độc lập nếu cùng ý định. Một ước lượng nên có bất định và giả định khi thực hiện phân tích thống kê, không chỉ một số đẹp nhiều chữ số.

Một khác biệt có ý nghĩa thống kê chưa tự là nhân quả khi thiết kế bị nhiễu. Không thấy khác biệt có ý nghĩa cũng chưa chứng minh hai phương án tương đương hoặc không có tác dụng; cần xem độ chính xác/cỡ tác dụng có thể còn phù hợp với dữ liệu. Ngược lại, một tác dụng nhỏ có thể không đủ ý nghĩa công việc hoặc không bù chi phí/tác động khác.

Bài không có dữ liệu cấp cá thể/lần/nhóm đủ để tính kiểm định hoặc khoảng tin cậy hợp lệ cho các bảng minh họa. Không tự tạo p-value hay mức tin cậy từ các số tóm tắt thiếu điều kiện đó.

## 7. Viết kết luận theo mức bằng chứng và mục đích quyết định

### 7.1. Một phát biểu có thể kiểm tra lại

Mẫu **đề xuất**:

```text
Câu hỏi/can thiệp/đối tượng/kỳ cần đánh giá:
Nguồn quy tắc và định nghĩa kết quả, phiên bản:
Quan sát: actual, số ca, độ bao phủ và chênh đúng đơn vị:
Thiết kế: trước–sau, nhóm so sánh/phân bổ và thời điểm áp dụng:
Giả thuyết cơ chế cùng evidence ủng hộ/làm yếu:
Giải thích khác, dữ liệu thiếu và giả định chưa đủ cơ sở:
Mức kết luận hiện được phép và phạm vi không mở rộng:
Quyết định/việc tiếp theo, người nhận và điều kiện xem lại:
```

Không nhất thiết báo cáo dài, nhưng các liên kết đó phải có chỗ tra. Dữ liệu giả lập, target, dự báo và actual phải được gắn nhãn riêng. Một ID run mẫu không phải evidence thật; một bảng expected chưa là kết quả vận hành.

### 7.2. Các câu có mức khẳng định khác nhau

| Mức | Câu mẫu giả lập | Điều cần để giữ câu đúng nghĩa |
|---|---|---|
| Mô tả | trên hai tập đủ log, sai cấp giảm từ 10% xuống 4% | định nghĩa/tập/mốc/nguồn đúng và giới hạn |
| Giả thuyết | giảm chuyển sai người có thể là một cơ chế giúp giảm chờ | nêu điều cần quan sát và giải thích cạnh tranh |
| Đóng góp có căn cứ | các bằng chứng đã nêu hỗ trợ luồng mới góp phần vào thay đổi trong phạm vi này | có cách đánh giá cơ chế/giải thích khác; không dùng từ góp phần để bỏ evidence |
| Ước lượng tác dụng | theo thiết kế/giả định/bất định đã đánh giá, tác dụng ước lượng là một mức cụ thể | dữ liệu/phương pháp đủ, chỉ rõ ước lượng và phạm vi thay vì gán chắc cho mọi hồ sơ |
| Khái quát/mở rộng | kỳ vọng có tác dụng ở nhóm khác | cơ sở về bối cảnh/năng lực/cơ chế tương ứng, kế hoạch kiểm chứng, không suy tự động |

Một kết luận mô tả đúng vẫn hữu ích để nhận diện vấn đề và chọn việc cần điều tra. Không cần bịa một số tác động để báo cáo trông đầy đủ. Cũng không viết “chưa chứng minh nhân quả nên không biết gì”: ca sai cấp đã có actual đúng nguồn vẫn cần xử lý ngay phần đã rõ.

Tránh câu “dữ liệu chứng minh” khi dữ kiện chỉ phù hợp giả thuyết; tránh chuyển “có thể” thành lời khẳng định ngay ở tiêu đề hoặc phần khuyến nghị. Nếu cần ra quyết định khi còn bất định, ghi điều đã biết, phần chưa rõ, hậu quả, phương án và điều kiện xem lại theo đúng quyền.

### 7.3. Mở rộng giải pháp là một quyết định khác với giải thích mức giảm

Có thể chọn tiếp tục một phạm vi đã được giao và đủ điều kiện, đồng thời thu thêm dữ liệu. Có thể chưa mở phần chưa có nguồn/quyền/khả năng không lặp tác động. Không có một quy tắc cứ thiếu RCT là dừng mọi cải tiến, hoặc cứ before–after tốt là triển khai toàn bộ.

Cần xem mức bất định có làm thay đổi lựa chọn không, điều kiện bắt buộc, chi phí/phụ thuộc và khả năng giám sát/khắc phục. Nếu có phương án giới hạn, ranh giới phải được kiểm chứng: người nhận, hồ sơ mới/cũ, quyền, retry, báo cáo và tác động ngoài. Chữ “pilot” không tự làm phương án ít rủi ro hoặc bằng chứng dễ diễn giải hơn.

Người có trách nhiệm nghiệp vụ/chỉ số, đội dữ liệu/đánh giá và chủ hệ thống xác nhận phần thuộc họ; BA nối câu hỏi, nguồn và bằng chứng. Việc đã được giao và đủ điều kiện thì tiếp tục theo cơ chế, không tạo cổng hỏi lại mọi lần số liệu đổi. Phần mở rộng hoặc thay chính sách vượt quyền cần quyết định đúng trách nhiệm.

### 7.4. Từ outcome tới giá trị còn có những câu hỏi khác

Nếu chờ tại cấp giảm, chưa tự là công sức thao tác giảm. Nếu công sức giảm, chưa tự là chi phí tiền mặt đã tiết kiệm; thời gian có thể được dùng cho việc khác. Nếu công việc trước duyệt nhanh hơn nhưng khâu sau vẫn nghẽn, tác động cấp cao hơn có thể chưa xuất hiện.

Không lấy số phút chờ nhân đơn giá rồi quy toàn bộ thành lợi ích do giải pháp. Một ước tính giá trị cần nguồn/giả định, cách dùng năng lực, chi phí triển khai/vận hành/hỗ trợ và tránh tính lợi ích hai lần. Ghi ước tính khác actual; chưa có dữ kiện trong bài để tính ROI thật.

Nhìn cả ảnh hưởng ngoài dự kiến: giảm chờ tại người duyệt nhưng tăng công sức người gửi, nhóm khó tiếp cận bị bỏ hoặc cơ chế tự động làm sai quyền. Đây là giả thuyết cần xem, không actual đã xảy ra. Tổng thuận lợi không bù điều kiện sai tiền/chứng từ/cấp hoặc tác động lặp.

## 8. Vận dụng trong các ca độc lập của module

### 8.1. Hoàn tiền: cơ chế chống lặp và tác dụng vận hành khác phạm vi

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng 500000, còn 400000. Ba receipts có thể chỉ hai ý định/tác động; không có khoản hoàn thứ ba vì bản gửi lại. Ngưỡng cấp duyệt phiếu 20 triệu không tự áp sang quyền/điều kiện hoàn tiền.

Một ca có kiểm soát replay và evidence nguồn chỉ ghi đúng hai khoản hỗ trợ kết luận cơ chế trong bản/đường đã thử. Nó chưa tự chứng minh tỷ lệ hoàn trùng toàn hệ thống đã giảm hoặc khách hàng quay lại nhiều hơn do cơ chế đó. Trước–sau số lỗi ít hơn có thể do ít yêu cầu retry, khác kênh/nguồn, thiếu log hoặc bản triển khai khác.

Cần nối mã đơn, ý định/nội dung/lần gọi, giao dịch nguồn/trạng thái và số dư. Cùng tiền không tự là trùng; cùng mã khác nội dung cần hợp đồng. Nguồn đã hoàn nhưng bên gọi chưa biết phải tra/đối soát, không tạo mã mới tùy ý. Màn hình còn 400000 hoặc cùng response chưa đủ chứng minh tác động tiền. Nếu replay ghi thêm 200000 thì tổng 700000/còn 200000 là actual sai, không đổi expected để báo nhiều tiền hoàn là kết quả tốt. Bài không hoàn thật.

### 8.2. Fit-Gap: hai CRM và khác biệt nhóm dùng

Ca Fit-Gap so sánh **đúng hai phương án CRM**, giả lập CRM-A/CRM-B. Nếu nhóm dùng A có doanh thu cao hơn nhóm dùng B, chưa thể suy A gây doanh thu cao hơn: nhóm có thể khác khách, người bán, thị trường hoặc cách chọn phương án. Fit-Gap cần cùng nhu cầu/tiêu chí, dữ liệu hành trình và mức bằng chứng theo cấu hình/phiên bản.

Prototype/mock do nhóm dựng chưa chứng minh khả năng sản phẩm thực; demo tốt hoặc số chức năng fit chưa chứng minh tác động sau dùng. Chưa đủ dữ liệu đáp ứng/chi phí thì chưa chọn thắng hoặc tính giá trị ròng. Không sửa nhu cầu theo bên ưa thích, không thêm một hồ sơ nhà cung cấp làm CRM thứ ba.

Muốn đánh giá tác dụng của cách dùng CRM, cần câu hỏi can thiệp/kết quả và thiết kế phù hợp, cùng cơ chế và giải thích khác. Không dùng một bảng điểm lựa chọn thay nhóm so sánh nhân quả, cũng không đòi một đánh giá tác động đầy đủ mới được ghi nhận một gap chức năng đã có bằng chứng.

### 8.3. Nhà cung cấp: ba hồ sơ riêng, điều kiện trước điểm

Có **ba hồ sơ độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này. Giá/điểm không bù điều kiện chưa chứng minh.

Giá thấp hơn hoặc điểm cao hơn chưa tự là nguyên nhân hiệu quả sử dụng về sau. Cần phân biệt tiêu chí lựa chọn, kết quả thực hiện, điều kiện hợp đồng/phạm vi và dữ liệu sau dùng. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Không cho NCC-2 vào chấm để có “nhóm so sánh” hoặc bù điều kiện bằng tổng điểm.

Nếu được phép bổ sung/xét lại, giữ bằng chứng/kết luận/phiên bản từng lần, không viết quá khứ như đủ từ đầu hoặc nói chưa chứng minh một lần là mãi mãi không thể đáp ứng. Các hồ sơ này không dùng dữ liệu CRM thay thế; số ca ít và khác vai trò không tự hỗ trợ kết luận nhân quả tổng quát.

### 8.4. API giao hàng: thứ tự nhận không là thứ tự nguyên nhân

Đối soát theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001, đích nhận E1,E3,E3,E2. Có bốn receipts/ba cặp khóa duy nhất; E3 trùng, E2 muộn; cuối chuỗi E2 đã có. Không suy thứ tự nghiệp vụ từ tên mã hoặc mạng nhận.

Đây cũng nhắc rằng thứ tự các log được nhìn thấy không tự là thứ tự tạo ra kết quả. Cần mốc nguồn/nhận/xử lý và liên kết tác động. Không để E2 cũ làm lùi chỉ vì tới sau E3. Cùng khóa khác nội dung cần xung đột; đã thấy khóa chưa tự là đã xử lý xong, bản trùng phải nối cùng công việc để tra/tiếp tục thay vì tạo lại tác động.

Nếu sau sửa retry số receipts giảm, chưa tự chứng minh ít sự kiện nghiệp vụ bị mất: có thể nguồn gửi ít hơn hoặc kênh/log khác. Chưa thấy E2 ngay sau E3 chưa đủ gọi thất lạc, cần tập kỳ vọng, mốc/hạn và đối soát hai bên. eventId rỗng ở một bản nhận khác sự kiện không tới.

API 2xx xác nhận phạm vi lời hứa của thao tác, chưa tự là nghiệp vụ hoàn tất hoặc bằng chứng tác dụng cấp cao. Đề hiện tại chưa cho nghĩa trạng thái cụ thể/chính sách thông báo, không tự gán E3 là Đã giao hoặc thêm quy tắc từ tình huống khác. Bài không replay/gửi thông báo thật.

## 9. Bài tập thực hành

Các bài dùng dữ liệu giả lập. Chỉ phân tích, viết báo cáo/thiết kế bằng chứng; không thực hiện thử nghiệm, giao dịch, gửi tin hoặc đổi hệ thống thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Chọn mức phát biểu

Đánh giá các câu và viết lại theo phần dữ kiện cho phép:

1. Sau luồng mới, hai tập đủ log/100 phiếu mỗi kỳ có sai cấp 10 rồi 4, nên phần mềm gây giảm 60% và sẵn sàng mở mọi đơn vị.
2. Người được hỗ trợ nhiều có nhiều lỗi, nên ngừng hỗ trợ sẽ giảm lỗi.
3. UAT ca 20000000/FULL đi giám đốc đúng, nên chờ toàn đơn vị đã giảm.
4. Một tuần chờ cao bất thường rồi nhóm đổi luồng; tuần sau giảm, nên toàn mức giảm do luồng.
5. Không thấy chênh có ý nghĩa thống kê trong một tập nhỏ, nên hai phương án chắc tương đương.

Nêu mỗi câu thiếu gì, dữ kiện/thiết kế nào có thể hỗ trợ bước tiếp và điều gì đã rõ vẫn cần hành động. Không tự tạo p-value hay actual ngoài đề.

### Bài 2. Dựng giả thuyết cạnh tranh

Nhóm dùng giải pháp trước có người xử lý giàu kinh nghiệm hơn và lưu lượng thấp hơn; nhóm chưa dùng nhiều phiếu phức tạp hơn. Chỉ có một mức chờ trung bình của mỗi nhóm sau thay đổi.

Vẽ sơ đồ giả thuyết hoặc lập bảng yếu tố → việc chọn nhóm/kết quả; chỉ rõ đó là giả thuyết cần xác minh. Nêu vì sao so sau giữa hai nhóm chưa đủ. Đề xuất dữ kiện trước can thiệp/cơ chế/định nghĩa cần có và cách phân biệt yếu tố gây nhiễu với bước trung gian như số lần chuyển sai giảm nhờ luồng.

### Bài 3. Cơ cấu tổng và từng nhóm

Dùng đúng bộ phần 5.5: trước dưới 20 triệu 20 phiếu/1 sai, từ 20 triệu 80/16; sau dưới 20 triệu 80/4, từ 20 triệu 20/4. Tất cả đủ điều kiện/đủ log, nhóm theo tiền trước định tuyến.

Tính tỷ lệ mỗi nhóm/tổng, chênh tổng và tỷ lệ chuẩn hóa khi minh họa cùng trọng số 50% mỗi nhóm. Viết kết luận mô tả đúng và giới hạn về nhân quả. Nếu có phiếu 0/MISSING, 12000000/MISSING, 19999999/FULL, 20000000/FULL và chỉ có tệp/UNKNOWN thì expected nghiệp vụ là gì? Không dùng phép chuẩn hóa để cho phép ca sai còn lại.

### Bài 4. Dữ liệu chưa biết và chênh lệch của chênh lệch

Các phần độc lập.

**a.** W1 vào 08:00/bắt đầu 08:30; W2 vào 08:10, xác nhận chờ lúc 11:00; W3 thiếu mốc/chưa rõ trạng thái. Tập khác có 10 phiếu đủ điều kiện, 9 đủ log gồm 8 đúng/1 sai, một chưa biết. Tính đại lượng/tỷ lệ/bao phủ có thể báo và phần chưa biết. Nếu trước–sau phần thiếu khác nhau, có thể ảnh hưởng diễn giải thế nào?

**b.** A chờ trung bình 60→40 phút, B 50→40, cùng định nghĩa theo giả định dữ liệu minh họa. Tính thay đổi từng nhóm và chênh lệch của chênh lệch. Nêu giả định cần để quy tác dụng; chỉ một điểm trước có chứng minh xu hướng song song không? Nếu A tăng nhân sự cùng lúc còn B không, kết luận nào phải xem lại?

### Bài 5. Thiết kế và báo cáo cho quyết định

Một đội có thể thử hai cách trình bày hướng dẫn đều tuân thủ nguồn, hoặc triển khai một thay đổi hợp lệ theo đợt. Chưa có thiết kế phân nhóm, chưa có phép đo/kỳ và chưa biết người duyệt dùng chung có làm ảnh hưởng chéo không.

Soạn thẻ câu hỏi can thiệp/đối tượng/kết quả/mốc, cách chọn/phân nhóm đề xuất, giả định/bằng chứng, mức thực dùng/mất dữ liệu, ảnh hưởng chéo và người nhận đánh giá. Nêu điều không được làm để tạo đối chứng với lỗi sai cấp đã rõ. Viết đoạn báo cáo có kết luận hiện tại và điều kiện xem lại; không tự phê duyệt thử hay triển khai.

### Bài 6. Bốn ca độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định hoàn 300000/200000, thứ hai trùng. Tính expected khi đã xác nhận và nêu khác biệt giữa bằng chứng một ca replay đúng với bằng chứng giảm tỷ lệ hoàn trùng vận hành hoặc tăng giữ chân khách. Không áp ngưỡng phiếu sang quyền hoàn.

**b. Fit-Gap.** Đúng hai CRM-A/CRM-B, nhóm dùng A doanh thu cao hơn nhưng nhóm/khách/nhân sự khác; mới có mock một phần, thiếu đáp ứng/chi phí. Có chọn thắng hoặc quy doanh thu cho A không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM; NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh điều kiện bắt buộc. Ai được chấm, có lấy điểm/giá bù hoặc đưa NCC-2 làm nhóm so sánh không? Chưa điểm/trọng số có xếp hai bên còn lại không?

**d. API.** Nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất, chỉ trùng/muộn/thiếu cuối. Nêu vì sao thứ tự log và receipt count chưa chứng minh trạng thái/tác động hoặc tác dụng sửa hệ thống, cùng bằng chứng cần trước gọi thất lạc.

## 10. Gợi ý tự đối chiếu

Các gợi ý là hướng giải cho dữ liệu giả lập, chưa là actual hoặc quyết định thật. Lựa chọn khác có thể phù hợp nếu công bố phạm vi, giữ nguồn và đánh giá giả định/bằng chứng đúng mức.

### 10.1. Đối chiếu Bài 1

**Câu 1:** quan sát tỷ lệ 10%→4%, giảm 6 điểm phần trăm/60% tương đối trên hai tập. Chưa có cơ sở toàn bộ do phần mềm hoặc mở mọi đơn vị. Cần xem nhóm/cohort/cơ cấu/quyền/nhân sự/lưu lượng/định nghĩa, thời điểm thực dùng, cơ chế và thiết kế so sánh. Bốn ca sai còn lại vẫn cần xử lý theo nguồn.

**Câu 2:** có thể lỗi/độ khó dẫn tới hỗ trợ hoặc gây cả lỗi lẫn hỗ trợ. Cần mốc trước/sau, lý do được hỗ trợ, loại nhiệm vụ và thiết kế đánh giá cách hỗ trợ. Chưa đủ căn cứ cắt hỗ trợ; liên hệ có ích để điều tra nhóm cần giúp.

**Câu 3:** ca UAT đúng chứng minh hành vi trên bản/dữ kiện/quyền/phụ thuộc đó, chưa chờ vận hành toàn đơn vị. Cần dữ liệu mốc/tập và giả định tới chờ. Nếu ca khác sai, vẫn ghi issue; không biến UAT đúng thành bằng chứng mọi kết quả đã tốt.

**Câu 4:** cần xem xu hướng nhiều kỳ, sự cố/ngày cao điểm, thay đổi khác và mốc áp dụng; mức giảm có thể gồm quay về trạng thái thường gặp. Chưa chứng minh toàn bộ do luồng, cũng chưa có căn cứ khẳng định luồng không giúp.

**Câu 5:** chưa thấy khác biệt có ý nghĩa không đồng nghĩa tương đương hoặc không tác dụng. Cần độ chính xác, tác dụng còn phù hợp dữ liệu và thiết kế; bài chưa có dữ kiện để tính kiểm định/khoảng tin cậy. Một kết quả có ý nghĩa thống kê nếu có cũng chưa tự là nhân quả.

### 10.2. Đối chiếu Bài 2

Kinh nghiệm/lưu lượng/độ khó có thể liên quan việc vào nhóm và chờ, nên các nhóm sau khác nhau chưa tạo phản thực phù hợp. Sơ đồ giả thuyết cần nêu các đường đó và đường giải pháp → cơ chế → kết quả; không gọi mũi tên là evidence đã xác nhận.

Cần nguồn về điều kiện trước, lý do chọn/áp dụng, số ca/cách đo, cấu trúc cấp/kênh/quyền, thời điểm, thay đổi đồng thời và cơ chế chuyển việc. Nhóm so sánh phải có căn cứ tương đồng/xu hướng, không chỉ là chưa áp dụng. Dữ liệu thiếu cần báo và giải thích, không gán đúng/0.

Số lần chuyển sai giảm **do luồng** có thể là trung gian trong tổng tác dụng; điều chỉnh bỏ nó có thể bỏ chính đường muốn đo. Kinh nghiệm trước áp dụng ảnh hưởng chọn nhóm/kết quả có thể là yếu tố gây nhiễu. Chọn biến theo câu hỏi/cơ chế và thời điểm, không đưa mọi cột vào mô hình hoặc chọn sau theo kết quả muốn có.

### 10.3. Đối chiếu Bài 3

Dưới 20 triệu: trước 1/20=5%, sau 4/80=5%. Từ 20 triệu: trước 16/80=20%, sau 4/20=20%. Tổng trước 17/100=17%, sau 8/100=8%, giảm 9 điểm phần trăm; tỷ lệ mỗi nhóm không đổi. Cơ cấu nhóm thay đổi đủ giải thích mức tổng trong bộ số này.

Trọng số minh họa 50% mỗi nhóm cho cả hai kỳ: 0.5×5%+0.5×20%=12.5%. Đây là chuẩn hóa mô tả theo trọng số chọn có lý do, không actual toàn tập hoặc ước lượng nhân quả tự động. Chưa có bằng chứng cách xử lý từng nhóm đã cải thiện, cũng chưa đủ khẳng định giải pháp không có tác dụng khác.

0/MISSING xử lý tiền sai trước/chưa cấp; 12000000/MISSING trả bổ sung trước cấp; 19999999/FULL trưởng bộ phận; 20000000/FULL giám đốc. Có tệp/UNKNOWN chưa đủ FULL, theo cơ chế xác minh được xác nhận; chờ xác minh là đề xuất, khác thiếu đã xác nhận. Nhóm theo tiền trước định tuyến tránh lấy cấp actual sai làm tiêu chí nhóm. Phép chuẩn hóa không cho phép bỏ ca sai còn lại.

### 10.4. Đối chiếu Bài 4

**a.** W1 chờ kết thúc 30 phút; W2 tuổi mở 170 phút tại 11:00, chưa có chờ kết thúc; W3 chưa biết, không tự mở/0. Mean phần chờ kết thúc chỉ có W1 chưa đại diện cả ba. Sai cấp quan sát 1/9≈11.11%, bao phủ 9/10=90%, toàn 10 chưa xác định. Không điền ca thiếu theo expected; sửa sau giữ cấp đầu và dữ kiện/bản.

Phần thiếu khác nhau có thể làm tập được quan sát khác trước–sau; nếu log lỗi mất hoặc nguồn quan sát tốt hơn thì tỷ lệ có thể đổi dù thực thi không cùng đổi. Cần nguồn/mốc/định nghĩa và cách mất dữ liệu, không tự gán nguyên nhân. Vi phạm tiếp nhận/quyền cần ghi riêng dù ngoài mẫu số đủ điều kiện này.

**b.** A giảm 20 phút, B giảm 10; chênh lệch của chênh lệch −10 phút. Phép tính chỉ cho A giảm thêm 10 so với thay đổi của B. Cần cơ sở xu hướng song song nếu không can thiệp, tập/đo tương ứng, không cú sốc riêng/lan tác động làm sai so sánh và dữ liệu/bất định phù hợp. Một điểm trước không chứng minh xu hướng; nhiều kỳ trước hỗ trợ đánh giá nhưng không bảo đảm phản thực tương lai.

A đồng thời tăng nhân sự có thể làm phần −10 lẫn tác dụng nhân sự. Chưa đủ gọi đó là tác động riêng phần mềm; cần điều tra/thiết kế bổ sung và ghi giới hạn. Không tự tạo p-value từ bốn số trung bình.

### 10.5. Đối chiếu Bài 5

Thẻ cần nêu hai phương án hợp lệ/can thiệp cụ thể, đơn vị phân bổ/áp dụng, kết quả đúng nghĩa, cohort/mốc và nguồn. Phân bổ ngẫu nhiên nếu phù hợp cần được thiết kế trước, khác tự chọn người tình nguyện hoặc lấy mẫu khảo sát ngẫu nhiên. Theo dõi cách phân/actual sử dụng, mất dữ liệu, thay đổi khác và ảnh hưởng chéo do cùng người/hàng đợi.

Nếu dùng triển khai theo đợt/nhóm so sánh, cần lý do phản ánh điều sẽ xảy ra nếu không đổi, điều kiện trước và xu hướng, không coi chưa dùng là đủ. Người có chuyên môn đánh giá giúp chọn phương pháp/bất định tương xứng câu hỏi; bài không tự cho phép một thử nghiệm thật.

Không giữ lỗi sai cấp/hoàn trùng hoặc cho một nhóm bỏ điều kiện bắt buộc để làm đối chứng. Sửa lỗi trong quyền, giữ evidence và giới hạn đánh giá. Kết luận hiện tại có thể là đã có giả thuyết/thiết kế đề xuất nhưng chưa actual đủ để quy tác dụng; nêu evidence cần có và điều kiện xem lại/mở rộng theo quyền đã giao. Việc được giao và đủ điều kiện thì tiếp tục, không thêm cổng xin lại mọi bước.

### 10.6. Đối chiếu Bài 6

**a. Hoàn tiền:** expected tổng 500000/còn 400000 sau hai khoản thành công, replay không khoản thứ ba. Một ca có kiểm soát/nguồn giao dịch hỗ trợ cơ chế trên bản/phạm vi thử; giảm tỷ lệ lỗi vận hành cần cohort/định nghĩa/độ bao phủ và thiết kế phù hợp, giữ chân khách còn là kết quả khác cần bằng chứng và giải thích cạnh tranh. Cùng tiền không tự là trùng, cùng mã khác nội dung cần hợp đồng, màn hình/2xx không thay tác động nguồn. Quyền hoàn chưa được nguồn bài cho, không suy từ ngưỡng phiếu. Không hoàn thật.

**b. Fit-Gap:** hai CRM vẫn là hai phương án, doanh thu khác có thể do nhóm/khách/nhân sự/cách chọn. Mock/prototype chưa chứng minh sản phẩm/cấu hình thực hoặc toàn bộ fit. Chưa đáp ứng/chi phí thì chưa chọn thắng/quy doanh thu cho A; cần cùng tiêu chí/evidence và câu hỏi/thiết kế vận hành riêng. Không sửa nhu cầu theo bên ưa thích.

**c. Nhà cung cấp:** NCC-2 chưa chứng minh đủ phải loại trước chấm, không bù bằng giá/điểm hoặc đưa vào chấm làm nhóm so sánh. Chỉ NCC-1/NCC-3 vào chấm; chưa điểm/trọng số thì chưa xếp hai bên. Ca độc lập CRM; bổ sung/xét lại nếu được phép giữ nguồn/bằng chứng/kết luận/phiên bản, không viết quá khứ như đã đủ. Điểm lựa chọn chưa tự gây hiệu quả sau sử dụng.

**d. API:** bốn receipts/ba cặp khóa duy nhất; E3 trùng, E2 muộn theo nguồn, cuối chuỗi E2 có rồi. Thứ tự log nhận không tự là thứ tự nghiệp vụ hoặc quan hệ tạo tác động. Cần nguồn/mốc/khóa/lịch sử xử lý/tác động; đã thấy khóa/2xx chưa tự xong. Chưa thấy ngay sau E3 chưa đủ gọi mất, cần tập kỳ vọng, mốc/hạn và đối soát; eventId rỗng là lỗi dữ liệu riêng. Không để E2 cũ làm lùi hay cùng khóa khác payload bị ghi đè tùy ý. Đề chưa cho nghĩa trạng thái/chính sách thông báo thì không tự thêm; tác dụng sửa hệ thống cần câu hỏi và thiết kế đánh giá riêng.

## 11. Những lỗi thường gặp khi diễn giải quan hệ

| Lỗi | Cách sửa lập luận |
|---|---|
| Sau A rồi B nên A gây B | kiểm tra mốc, xu hướng, cơ chế và giải thích cạnh tranh |
| Tương quan chưa nhân quả nên vô ích | dùng nó để mô tả/dự báo/điều tra đúng mục đích |
| Nhóm dùng mới tốt hơn nên phần mềm tốt hơn | xem lựa chọn nhóm, điều kiện trước, dữ kiện và phản thực |
| Người được hỗ trợ lỗi nhiều nên hỗ trợ gây lỗi | xem chiều ngược/độ khó/lý do nhận hỗ trợ và trình tự |
| Tổng tốt lên là từng nhóm đều tốt | phân nhóm có nghĩa, xem cơ cấu và chuẩn hóa mô tả khi phù hợp |
| Baseline là phản thực chắc của kỳ sau | xem xu hướng/bối cảnh và thiết kế so sánh |
| Có nhóm chưa dùng là có đối chứng hợp lệ | đánh giá tương đồng/xu hướng/lan tác động và các cú sốc riêng |
| Một phép DiD là tác dụng thật đã xác định | ghi giả định/dữ liệu/bất định, không chỉ công thức |
| Lấy mẫu khảo sát ngẫu nhiên là phân bổ phương án ngẫu nhiên | phân biệt hai hoạt động và mục tiêu của chúng |
| Cho nhóm đối chứng tiếp tục sai điều kiện bắt buộc | sửa trong quyền, giữ evidence, chọn phương án hợp lệ/thiết kế phù hợp |
| Đưa mọi biến vào mô hình là hết nhiễu | chọn theo câu hỏi/cơ chế/thời điểm, tránh loại chính trung gian hoặc tạo sai lệch |
| P-value hoặc hệ số lớn tự là nhân quả | xem thiết kế/giả định, mức tác dụng và ý nghĩa công việc |
| Không có khác biệt có ý nghĩa là tương đương | xem độ chính xác/tác dụng còn phù hợp dữ liệu, không suy tự động |
| Hồ sơ mở/log thiếu thành 0/đúng | báo phần biết/mở/chưa biết, grain/mẫu số và độ bao phủ |
| Cấp sửa sau xóa cấp đầu | giữ lịch sử/bản, phân biệt đổi dữ kiện đúng với sửa lỗi |
| Tỷ lệ lỗi giảm cho phép ca sai còn lại | giữ nguồn tiền/chứng từ/cấp/quyền và xử lý lỗi trong phạm vi |
| Ca UAT đúng là tác động kinh doanh đạt | giữ cấp bằng chứng từ ca/bản tới vận hành và công việc rộng hơn |
| Phút chờ giảm tự thành lợi ích tiền do giải pháp | tách chờ/công sức/năng lực/cost và phần causal evidence còn thiếu |

Một báo cáo có thể dùng để quyết định cần chỉ ra quan sát nào chắc, giải thích nào đang được xem, bằng chứng nào ủng hộ hoặc làm yếu và phần kết luận còn phụ thuộc giả định. Khi giữ đúng các mức đó, BA vừa xử lý được vấn đề đã rõ vừa thiết kế bước kiểm chứng tiếp theo có ích.
