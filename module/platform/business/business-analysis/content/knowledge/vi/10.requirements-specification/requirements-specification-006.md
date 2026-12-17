# Dùng phản ví dụ và giá trị biên để phát hiện tiêu chí còn mơ hồ

Một tiêu chí có thể trông rõ khi đọc bằng lời nhưng cho hai kết quả khác nhau ở một trường hợp cụ thể. “Dưới 20 triệu do trưởng bộ phận, trên 20 triệu do giám đốc” bỏ mất đúng 20 triệu. “Tiền hợp lệ thì chọn cấp” chưa nói hồ sơ thiếu phải đi đâu. BA có thể dùng phản ví dụ và giá trị biên để phát hiện những khoảng trống này trước khi chúng đi vào mô hình, mã hoặc nghiệm thu.

Bài học thuộc chương **Viết và đặc tả yêu cầu** của module **BUSINESS_ANALYSIS**. Kỹ thuật trong bài hỗ trợ làm rõ BPMN, DMN, đặc tả, tiêu chí chấp nhận và đối soát SQL. Nó cũng giúp chọn tình huống kiểm chứng CRM, hồ sơ nhà cung cấp và trao đổi API mà không chỉ xem các ca thuận.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Dùng một trường hợp cụ thể để phân biệt hoặc bác bỏ một cách diễn đạt quá rộng.
- Chia đầu vào thành những lớp có kết quả mong đợi khác nhau.
- Chọn giá trị sát biên với đơn vị và miền giá trị rõ ràng.
- Kết hợp biên số tiền với điều kiện chứng từ và thứ tự kiểm tra.
- Chuyển điều học được thành tiêu chí rõ, ca kiểm chứng và câu hỏi cần xác nhận.

## 2. Phản ví dụ giúp phát hiện điều gì?

Phản ví dụ là một trường hợp không phù hợp với mệnh đề đang được đưa ra. Nếu một người nói “mọi số tiền dưới 20 triệu đều chuyển trưởng bộ phận”, số tiền bằng 0 là trường hợp đủ để chỉ ra phát biểu thiếu điều kiện số tiền hợp lệ. Một phiếu 10 triệu đồng thiếu chứng từ chỉ ra phát biểu còn thiếu điều kiện hồ sơ.

Điều bị bác bỏ ở đây là cách diễn đạt, chưa tự là một lỗi đã quan sát trong phần mềm. Muốn kết luận hệ thống sai, cần thực hiện hoặc đối chiếu dữ liệu thật trong phạm vi được phép và so kết quả với quy tắc có căn cứ.

### 2.1. Ba cách dùng một ví dụ cụ thể

| Mục đích | Ví dụ | Kết quả mong muốn |
|---|---|---|
| Phân biệt hai cách hiểu | “Trên” hay “từ” 20 triệu? Dùng đúng 20 triệu. | Xác định cách hiểu phù hợp nguồn. |
| Phát hiện thiếu điều kiện | 10 triệu nhưng thiếu chứng từ. | Bổ sung điều kiện, không chỉ nhìn ngưỡng. |
| Phát hiện thứ tự sai | 25 triệu thiếu chứng từ vẫn được ghi cấp giám đốc trước khi trả lại. | Làm rõ khi nào chưa được chọn cấp và dữ liệu nào không được tạo. |

Một ca thuận thành công không chứng minh mọi ca đều đúng. Ngược lại, một phản ví dụ có căn cứ đủ để chỉ ra mệnh đề “mọi trường hợp đều đúng” không còn đúng trong phạm vi đã kiểm tra. Nó chưa cho biết tần suất lỗi hoặc nguyên nhân.

### 2.2. Khi kết quả mong đợi chưa rõ

Không chọn đáp án theo cảm giác. Ghi hai cách hiểu, đầu vào cho kết quả khác nhau, nguồn cần xem và người có quyền xác nhận. Nếu dữ kiện đã quy định rõ, dùng chúng để sửa cách diễn đạt; không mở lại chính sách chỉ vì bản nháp viết thiếu.

Ví dụ, dữ kiện bài đã nói “từ 20 triệu”. Đúng 20 triệu đủ điều kiện phải đến giám đốc. Câu hỏi còn lại có thể là cách xác nhận đủ chứng từ hoặc cách ghi cấp, không phải tự đặt một ngưỡng khác.

## 3. Chia lớp đầu vào trước khi chọn giá trị biên

Đầu vào được chia theo cách xử lý mong đợi. Trong phiếu chi, có ít nhất hai khía cạnh: điều kiện số tiền và tình trạng chứng từ. Với số tiền hợp lệ, ngưỡng quyết định cấp tạo thêm hai nhóm.

| Chiều | Nhóm cần xem | Ví dụ |
|---|---|---|
| Số tiền | Số nguyên không dương. | -1, 0 đồng. |
| Số tiền | Số dương nhưng không nguyên. | 1.000.000,5 đồng. |
| Số tiền | Số nguyên dương dưới 20 triệu. | 1; 19.999.999 đồng. |
| Số tiền | Số nguyên dương từ 20 triệu. | 20.000.000; 20.000.001 đồng. |
| Chứng từ | Đủ theo dữ kiện tình huống. | Dùng để kiểm tra nhánh định tuyến sau số tiền. |
| Chứng từ | Thiếu theo dữ kiện tình huống. | Trả lại trước chọn cấp nếu tiền hợp lệ. |

Đây là những lớp phục vụ phân tích bài, không khẳng định mọi kiểu dữ liệu kỹ thuật đã được bao phủ. Dữ liệu rỗng, chữ, đơn vị khác hoặc biểu diễn chuỗi cần quy ước tiếp nhận và cách đọc rõ. Chúng không tự là số nguyên dương; tuy nhiên thông báo, trường lỗi, cách phân tích định dạng và quyền sửa cụ thể vẫn cần đặc tả theo kênh.

### 3.1. “Cùng lớp” phụ thuộc câu hỏi đang kiểm tra

10 triệu và 19.999.999 đồng đều thuộc nhánh trưởng bộ phận khi hợp lệ, đủ chứng từ. Nhưng số sát ngưỡng giúp phát hiện sai ranh giới mà số ở giữa có thể không làm lộ.

Tương tự, mọi số không nguyên đều không đáp ứng điều kiện, nhưng cách hệ thống đọc dấu thập phân hoặc tự làm tròn có thể khác nhau. Chọn đại diện giúp kiểm tra có mục tiêu; chưa chứng minh mọi biểu diễn kỹ thuật sẽ được xử lý giống nhau.

## 4. Giá trị biên: chọn sát điểm thay đổi hành vi

Phân tích giá trị biên tập trung vào ranh giới của các lớp có thứ tự. ISTQB phân biệt kỹ thuật này với việc chỉ chọn đại diện trong mỗi lớp, và mô tả các biến thể chọn giá trị biên cùng giá trị lân cận. [Nguồn: ISTQB – CTFL Syllabus v4.0.1, mục 4.2.1–4.2.2](https://www.istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf).

Bài này dùng các bộ lân cận thực hành để làm rõ tiêu chí, không tuyên bố một tập nhỏ đã đạt mọi loại bao phủ kiểm thử.

### 4.1. Biên số tiền hợp lệ

Trên miền số nguyên theo đơn vị đồng, số nhỏ nhất đáp ứng điều kiện nguyên dương là **1**. Cặp **0 và 1** phân biệt không hợp lệ với hợp lệ. Có thể thêm **-1 và 2** để xem các giá trị liền kề hai phía, giữ chứng từ đủ khi muốn cô lập điều kiện tiền.

```text
-1        0        1        2
không dương       nguyên dương
```

Một tiêu chí chỉ ghi “không âm” sẽ cho 0 đi tiếp. Một tiêu chí chỉ ghi “lớn hơn 0” sẽ chưa loại số dương có phần lẻ. Vì vậy, cần cả lớp không nguyên; kiểm tra biên nguyên không thay thế kiểm tra điều kiện nguyên.

### 4.2. Biên chọn cấp

Với phiếu đã có số tiền nguyên dương và đủ chứng từ, miền hai nhánh là:

```text
1 ... 19.999.999           20.000.000 ...
Trưởng bộ phận             Giám đốc
```

Cặp 19.999.999 và 20.000.000 đồng kiểm tra hai giá trị nằm sát nhau ở hai bên quyết định. Có thể dùng thêm 19.999.998 và 20.000.001 đồng để xem lân cận bên trong hai nhánh, giúp phát hiện cách triển khai chỉ đúng ở một giá trị đơn lẻ.

Không tự dùng bước 0,01 đồng như một giá trị hợp lệ chỉ vì kỹ thuật có thể lưu số thập phân. Miền hợp lệ của bài là số nguyên đồng, nên bước nguyên gần nhất là 1 đồng. Giá trị 19.999.999,5 đồng vẫn hữu ích nhưng thuộc lớp không nguyên, không phải một điểm hợp lệ giữa hai cấp.

### 4.3. Không tự tạo biên trên chưa có căn cứ

Dữ kiện quy định giám đốc từ 20 triệu, không cho một hạn mức tối đa. Không tự suy 100 triệu là số tiền bị từ chối chỉ vì muốn có đủ một bộ ca.

Nếu có giới hạn lưu trữ, nhập liệu hoặc chính sách khác, phải xác minh nguồn và phân biệt giới hạn kỹ thuật với nghiệp vụ. Có thể ghi câu hỏi “có mức tối đa không?” khi nó liên quan, nhưng trong bài chưa có quy tắc đó để đổi kết quả.

## 5. Kết hợp điều kiện thay vì chỉ thử từng chiều riêng

Chứng từ đủ/thiếu là các lớp điều kiện, không có thứ tự số để áp dụng biên như số tiền. Cần dùng tổ hợp và bảng quyết định để xem tác động cùng thứ tự kiểm tra.

Quy tắc bắt buộc của tình huống:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** dưới 20.000.000 đồng; **giám đốc** từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

| Số tiền | Chứng từ | Kết quả bắt buộc | Cấp duyệt đã được chọn chưa? |
|---|---|---|---|
| Không phải số nguyên dương | Đủ hoặc thiếu trong đầu vào | Không hợp lệ; chưa đi đến bước chọn cấp. | Chưa. |
| Nguyên dương | Thiếu | Trả lại bổ sung. | Chưa. |
| Nguyên dương, dưới 20 triệu | Đủ | Chuyển trưởng bộ phận. | Có, trưởng bộ phận. |
| Nguyên dương, từ 20 triệu | Đủ | Chuyển giám đốc. | Có, giám đốc. |

Với tiền không hợp lệ và chứng từ thiếu, kết quả của bài là không hợp lệ ở bước tiền trước; không dùng nhánh thiếu chứng từ để bỏ qua thứ tự. Hình thức hiển thị mọi lỗi hay chỉ lỗi đầu cần được xác nhận riêng nếu liên quan, nhưng chưa được chọn cấp trong bất kỳ cách hiển thị nào.

### 5.1. “Chưa chọn cấp” cũng là kết quả kiểm chứng

Một phiếu 25 triệu đồng thiếu chứng từ không được ghi cấp giám đốc rồi mới hiển thị “trả lại”. Nếu tiêu chí chỉ kiểm tra thông báo, hành vi sai có thể vẫn tồn tại trong dữ liệu hoặc công việc được tạo phía sau.

Bằng chứng cần phù hợp thiết kế thật: trạng thái, cấp được ghi, sự kiện, bản ghi hàng chờ hoặc tác động đến hệ thống khác. Không mặc định một công nghệ kiểm tra duy nhất, nhưng phải quan sát được điều không được phát sinh.

### 5.2. Định tuyến đúng chưa là phê duyệt chi

Phiếu đủ điều kiện 20 triệu đồng phải đến cấp giám đốc. Điều đó không có nghĩa giám đốc đã đồng ý chi hoặc giao dịch thanh toán được thực hiện. Khi viết ca, dùng kết quả “chọn cấp/chuyển hàng chờ” đúng phạm vi để tránh đặc tả thêm hành vi chưa có nguồn.

## 6. Tìm phản ví dụ có mục tiêu cho một tiêu chí nháp

Có thể dùng quy trình:

1. Viết lại mệnh đề cùng điều kiện nó đang tuyên bố.
2. Liệt kê những điều kiện có trong nguồn nhưng chưa hiện trong câu.
3. Chọn đầu vào chỉ thay một yếu tố quan trọng khi có thể.
4. So kết quả theo câu nháp và theo nguồn.
5. Nếu khác, sửa tiêu chí, ghi nguồn và ca phân biệt.
6. Nếu nguồn chưa đủ quyết định, mở câu hỏi với đúng người thay vì tự chọn đáp án.

### Ví dụ

| Câu nháp | Ca phân biệt | Điểm phải sửa |
|---|---|---|
| Số tiền dưới 20 triệu chuyển trưởng bộ phận. | 0 đồng, đủ chứng từ. | Thêm điều kiện số nguyên dương và đủ chứng từ; giữ thứ tự. |
| Số tiền dương được tiếp nhận để chọn cấp. | 1.000.000,5 đồng, đủ chứng từ. | Điều kiện phải nguyên, không chỉ dương. |
| Giám đốc duyệt trên 20 triệu. | 20.000.000 đồng, đủ chứng từ. | Dùng “từ”, bao gồm đúng mốc. |
| Tiền hợp lệ thì chọn cấp. | 25.000.000 đồng, thiếu chứng từ. | Trả lại bổ sung trước khi chọn cấp. |
| Có tệp thì đủ chứng từ. | Tệp đã tải nhưng chưa đáp ứng tiêu chí hồ sơ. | Không có nguồn cho sự đồng nhất này; cần tiêu chí và quyền xác nhận. |

Dòng cuối cần bối cảnh để xác định hồ sơ cụ thể, vì dữ kiện bài chưa có danh mục chứng từ. Nó chỉ chỉ ra giả định “có tệp” chưa được chứng minh là “đủ”; không tự ban hành danh mục hoặc kết luận mọi tệp tải lên đều thiếu.

## 7. Viết ca để người khác có thể đối chiếu

Một ca nên ghi:

```text
Mã ca, yêu cầu và nguồn quy tắc:
Mục đích: lớp / biên / tổ hợp / thứ tự / phản ví dụ nào?
Điều kiện ban đầu và dữ liệu:
Kích hoạt hoặc bước được thực hiện:
Kết quả mong đợi ở nghiệp vụ:
Dữ liệu/sự kiện được tạo và điều không được tạo:
Bằng chứng cần thu, kết quả thực tế nếu đã chạy:
Câu hỏi hoặc giới hạn còn lại:
```

Đề và đáp án nên tách khi dùng ca trong khảo sát, để không đọc trước kết quả rồi coi người tham gia đã tự hiểu quy tắc. Trong nghiệm thu, kết quả mong đợi cần được thống nhất trước chạy; không sửa đáp án theo kết quả phần mềm chỉ để báo đạt.

Nếu chỉ đang rà soát tiêu chí trên giấy, ghi ca là phân tích, chưa ghi “đã kiểm thử đạt”. Khi chạy thật, lưu môi trường, phiên bản và phạm vi theo cơ chế kiểm chứng phù hợp.

### 7.1. Số ca không tự chứng minh bao phủ

Mười ca cùng 10 triệu đồng, đủ chứng từ có thể không phát hiện được lỗi đúng mốc hoặc thiếu điều kiện. Cần nói những lớp, biên và tổ hợp nào được kiểm tra, những phần nào chưa.

Cũng không cần thử mọi số nguyên. Chọn ca theo hành vi và rủi ro, rồi mở rộng khi có phát hiện hoặc điều kiện chưa được kiểm tra. Không tuyên bố “bao phủ 100% nghiệp vụ” chỉ vì bảng có nhiều dòng.

## 8. Bài thực hành: dùng một bộ ca tìm lỗi tiêu chí

### 8.1. Tiêu chí nháp cần phản biện

Toàn bộ dữ kiện sau là giả lập để học, không phải lỗi đã quan sát trong hệ thống thật. Dùng quy tắc mục 5.

| Mã | Cách diễn đạt hoặc hành vi nháp |
|---|---|
| K1 | Nếu số tiền lớn hơn 0 thì cho phép chọn cấp, không kiểm tra phần nguyên. |
| K2 | Với phiếu đủ điều kiện: dưới hoặc bằng 20 triệu là trưởng bộ phận; trên 20 triệu là giám đốc. |
| K3 | Nếu số tiền từ 20 triệu thì ghi cấp giám đốc trước, sau đó mới kiểm tra chứng từ và có thể trả lại. |
| K4 | Hệ thống bỏ phần lẻ của số tiền đầu vào rồi dùng số đã đổi để kiểm tra và chọn cấp. |
| K5 | Có thông báo trả lại là đủ chứng minh phiếu thiếu chứng từ chưa được định tuyến. |
| K6 | Chỉ cần thử một phiếu 10 triệu đủ chứng từ vì các phiếu còn lại đều giống nhau. |

Chưa có quyết định cho phép làm tròn, bỏ phần lẻ hoặc đổi thứ tự. K5 là cách chọn bằng chứng cần phản biện, không khẳng định dữ liệu bên dưới thực sự đã sai khi chưa kiểm tra.

### 8.2. Dữ liệu cho người học

| Ca | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| B01 | -1 | Đủ |
| B02 | 0 | Đủ |
| B03 | 1 | Đủ |
| B04 | 2 | Đủ |
| B05 | 1.000.000,5 | Đủ |
| B06 | 19.999.998 | Đủ |
| B07 | 19.999.999 | Đủ |
| B08 | 20.000.000 | Đủ |
| B09 | 20.000.001 | Đủ |
| B10 | 25.000.000 | Thiếu |
| B11 | 19.999.999 | Thiếu |
| B12 | 0 | Thiếu |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị phần thập phân. B05 không nguyên. B03 số tiền 1 đồng nhỏ nhưng đáp ứng điều kiện tiền của bài; chưa có nguồn về mức tối thiểu khác để từ chối nó.

### 8.3. Yêu cầu

1. Xác định kết quả đúng và điều chưa được phát sinh cho B01–B12.
2. Chọn ca hoặc bằng chứng để chỉ ra vấn đề của K1–K6, nói rõ đang phản biện tiêu chí hay đã có lỗi thực tế.
3. Giải thích bộ quanh 0/1 và quanh 20 triệu kiểm tra hai loại ranh giới khác nhau.
4. Viết lại K2–K3 thành tiêu chí đúng, có điều kiện và thứ tự.
5. Đề xuất ba câu hỏi còn mở mà bộ ca chưa tự trả lời.
6. Nêu dữ liệu cần để chuyển từ ca quy tắc sang đo chờ và tỷ lệ sai cấp thật.

## 9. Tự đối chiếu

### 9.1. Kết quả đúng

| Ca | Kết quả bắt buộc | Điều kiện được kiểm tra |
|---|---|---|
| B01 | Không hợp lệ; chưa chọn cấp. | Số âm. |
| B02 | Không hợp lệ; chưa chọn cấp. | 0 không phải số dương. |
| B03 | Chuyển trưởng bộ phận. | Số nguyên dương nhỏ nhất, đủ chứng từ. |
| B04 | Chuyển trưởng bộ phận. | Lân cận trong miền nguyên dương. |
| B05 | Không hợp lệ; chưa chọn cấp. | Có phần lẻ, dù dương và xa ngưỡng. |
| B06 | Chuyển trưởng bộ phận. | Bên trong nhánh dưới, gần ranh giới. |
| B07 | Chuyển trưởng bộ phận. | Số nguyên sát dưới 20 triệu. |
| B08 | Chuyển giám đốc. | Đúng mốc từ 20 triệu. |
| B09 | Chuyển giám đốc. | Sát trên mốc. |
| B10 | Trả lại bổ sung; chưa chọn cấp. | Thiếu chứng từ với tiền trên mốc. |
| B11 | Trả lại bổ sung; chưa chọn cấp. | Thiếu chứng từ với tiền dưới mốc. |
| B12 | Không hợp lệ ở bước tiền; chưa chọn cấp. | Giữ thứ tự khi cả tiền và chứng từ đều chưa đáp ứng. |

Với B01, B02, B05, B12 chưa được đi đến chọn cấp. Với B10–B11, chưa được ghi cấp hoặc tạo lượt vào hàng chờ duyệt. Nội dung phản hồi cụ thể theo kênh và việc hiển thị nhiều lỗi cần được xác nhận, không suy từ bảng này thành thiết kế giao diện duy nhất.

### 9.2. Ca phân biệt các tiêu chí nháp

| Tiêu chí | Ca/bằng chứng phù hợp | Kết luận đúng mức |
|---|---|---|
| K1 | B05. | Điều kiện chỉ lớn hơn 0 sẽ bỏ sót tính nguyên; theo quy tắc B05 không hợp lệ. Chưa chạy hệ thống thì đây là phản biện tiêu chí. |
| K2 | B08. | Đúng 20 triệu phải đến giám đốc, không phải trưởng bộ phận. |
| K3 | B10. | Chưa được chọn giám đốc khi thiếu chứng từ; thứ tự nháp sai dù sau đó trả lại. |
| K4 | B05, kèm kiểm tra giá trị đầu vào và dữ liệu sau xử lý. | Không được bỏ phần lẻ để biến đầu vào không nguyên thành hợp lệ. |
| K5 | Với B10/B11, cần kiểm tra dữ liệu cấp, sự kiện và lượt duyệt ngoài thông báo. | Thông báo chưa đủ chứng minh không có tác động bên dưới; chưa tự kết luận có lỗi nếu chưa quan sát. |
| K6 | B02, B05, B08 và B10 cho kết quả khác ca 10 triệu đủ. | Một lớp thuận không đại diện mọi nhánh; cần nêu bao phủ theo điều kiện và biên. |

B01–B04 kiểm tra biên điều kiện nguyên dương trên miền số nguyên; B05 kiểm tra một lớp không nguyên riêng. B06–B09 kiểm tra thay cấp giữa hai nhánh tiền hợp lệ. B10–B12 nhắc rằng đúng giá trị biên số chưa thay thế tổ hợp điều kiện và thứ tự.

### 9.3. Tiêu chí viết lại tham khảo

**TC-ROUTE:** “Chỉ với phiếu có số tiền là số nguyên dương và chứng từ đủ, chọn trưởng bộ phận nếu số tiền dưới 20.000.000 đồng; chọn giám đốc nếu số tiền từ 20.000.000 đồng.”

**TC-ORDER:** “Khi tiếp nhận, kiểm tra số tiền trước. Nếu không hợp lệ thì chưa chọn cấp. Nếu tiền hợp lệ nhưng chứng từ thiếu, trả lại bổ sung trước chọn cấp; chưa tạo lượt chờ duyệt. Chỉ sau đủ cả hai điều kiện mới áp dụng TC-ROUTE.”

Nên liên kết các tiêu chí với nguồn, yêu cầu, mô hình và ca. Nếu tách thành nhiều mã chi tiết hơn, phải giữ điều kiện và thứ tự chung, tránh mỗi câu con có nghĩa độc lập trái tổng thể.

### 9.4. Những câu hỏi vẫn còn mở

Có thể cần làm rõ danh mục chứng từ và người xác nhận đủ, cách tiếp nhận biểu diễn số trên từng kênh, hành vi với trạng thái chứng từ chưa xác định, cách sửa/gửi lại và quan hệ mã phiếu–lượt. Nếu cần giới hạn số tiền tối đa, phải tìm nguồn thay vì tự thêm.

Bộ ca dùng cờ đủ/thiếu được cung cấp sẵn. Nó chưa chứng minh chức năng tự kiểm tra chứng từ có đủ đầu vào hoặc người dùng được quyền tự đánh dấu đủ. Ca trên giấy cũng chưa kiểm chứng độ tin cậy, hiệu năng hoặc tích hợp vận hành.

## 10. Từ ca quy tắc đến đo chờ và sai cấp

Có thể đề xuất định nghĩa để chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần cấp thực tế lần đầu, đầu vào và tình trạng chứng từ theo thời điểm, mã phiếu/lượt cùng hai mốc phù hợp. Bảng B01–B12 chỉ có đầu vào và kết quả mong đợi nên chưa tính được chỉ số thực tế.

Giờ làm việc hay giờ liên tục, gửi lại, phần còn chờ và dữ liệu thiếu phải được thống nhất. Phiếu chưa đủ điều kiện vẫn bị định tuyến là vi phạm tiếp nhận cần theo dõi riêng. Nếu mẫu số bằng 0, không có tập để tính, không tự là sai cấp 0%. Thiếu mốc bắt đầu xử lý thì chưa tính chờ theo nghĩa trên; thời điểm quyết định cuối không tự thay được nó.

Tỷ lệ ca thử đạt là chỉ số của hoạt động kiểm chứng theo tập đã chọn, khác tỷ lệ phiếu vận hành sai cấp. Không lấy mười hai ca mong đợi đúng để báo vận hành 0% lỗi hoặc cam kết mức giảm chờ chưa có đường cơ sở.

## 11. Dùng phản ví dụ ở các tình huống độc lập khác

### Hoàn tiền và yêu cầu gửi trùng

Đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Mệnh đề “mỗi lần nhận là một lần hoàn mới” bị phân biệt bằng bản gửi lại của cùng yêu cầu thứ hai. Cần định danh để phân biệt với hai yêu cầu độc lập tình cờ có cùng số tiền.

Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn là 500.000 đồng, còn 400.000 đồng. Không tự xử lý bản trùng như lần hoàn 200.000 đồng thứ ba, cũng không coi mọi thông điệp cùng số tiền là cùng yêu cầu. Cần quan sát giao dịch chứ không chỉ số lần nhận.

### Fit–Gap và nhà cung cấp

Với hai CRM, một ca thuận chưa chứng minh “đáp ứng đầy đủ”. Dùng ngoại lệ hoặc trường hợp ranh giới của nhu cầu để kiểm tra điều kiện cấu hình, tích hợp và phần thiếu. Phần chưa trình diễn cần ghi đúng mức bằng chứng.

Bài lựa chọn nhà cung cấp có ba hồ sơ độc lập với Fit–Gap. Một hồ sơ có điểm cao nhưng chưa chứng minh điều kiện bắt buộc là ca làm rõ vì sao không thể chấm mọi bên rồi dùng tổng điểm thay cổng điều kiện. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Không đưa hồ sơ của một bài vào bài kia để tạo ca.

### API giao hàng

Sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Một chuỗi cùng vận đơn có sự kiện xảy ra trước nhưng nhận sau làm phân biệt “nhận cuối” với “trạng thái nghiệp vụ mới nhất”. Bản gửi lại cùng mã sự kiện giúp kiểm tra tác động trùng.

Muốn kết luận thất lạc cần nguồn kỳ vọng và điều kiện chờ. Nếu có thời hạn đã được thống nhất, có thể kiểm tra trước, đúng và sau mốc đó theo độ chính xác thời gian của nguồn; chưa có thì phải đặt câu hỏi, không tự tạo một thời hạn để có giá trị biên. Quy tắc chuyển trạng thái và trách nhiệm khôi phục cần đúng người xác nhận.

## 12. Lưu điều học được vào đặc tả

Sau khi dùng phản ví dụ hoặc biên để làm rõ, cập nhật câu tiêu chí, định nghĩa dữ liệu, bảng quyết định, luồng và ca liên quan. Ghi nguồn, phiên bản, người xác nhận cùng phần chưa rõ. Nếu ca chỉ ra sai lệch trong phần mềm, giữ kết quả thực tế tách với mong đợi và đánh giá tác động trước sửa.

Trong hồ sơ năng lực BA, có thể lưu một tiêu chí ban đầu, ca phân biệt và bản được làm rõ bằng dữ liệu giả lập. Giá trị nằm ở khả năng chỉ ra chính xác điều kiện hoặc ranh giới còn thiếu và chuyển nó thành bằng chứng kiểm chứng được, không chỉ tạo thêm nhiều dòng ca thử.