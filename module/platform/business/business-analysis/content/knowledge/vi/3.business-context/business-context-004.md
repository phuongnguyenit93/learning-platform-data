# Phân tích mô hình kinh doanh và cách tổ chức tạo ra giá trị

Khi một đơn vị đề nghị “mua CRM” hoặc “tự động hóa phê duyệt”, BA cần hiểu thay đổi đó phục vụ cách tổ chức tạo ra giá trị như thế nào. Chức năng mới có thể giảm thao tác cho một nhóm nhưng tăng công việc cho nhóm khác; doanh thu có thể tăng trong khi chi phí phục vụ tăng nhanh hơn; một quy trình hỗ trợ có thể tạo giá trị qua kiểm soát và độ tin cậy dù không trực tiếp bán hàng.

Trong chương **Bối cảnh kinh doanh** của module **BUSINESS_ANALYSIS**, phân tích mô hình kinh doanh giúp nối nhu cầu với khách hàng, hoạt động, nguồn lực, đối tác và cơ chế duy trì hoạt động. Đây là nền tảng để khảo sát đúng người, xác định phạm vi, so sánh phương án CRM, mô hình hóa quy trình và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt mô hình kinh doanh với cơ cấu tổ chức, quy trình và danh sách hệ thống.
- Giải thích tổ chức tạo giá trị cho ai, thông qua hoạt động nào và duy trì hoạt động bằng nguồn nào.
- Lập bản mô tả có liên kết giữa nhu cầu, đề xuất giá trị, cách cung cấp và chi phí.
- Phân biệt dữ kiện đã có bằng chứng với giả định cần kiểm chứng.
- Liên kết một thay đổi quy trình nội bộ với kết quả và chỉ số có thể quan sát.

## 2. Mô hình kinh doanh trả lời những câu hỏi nào?

Trong bài học này, mô hình kinh doanh là cách mô tả logic tổ chức phục vụ một nhóm đối tượng, tạo và chuyển giao giá trị, đồng thời có nguồn lực để duy trì hoạt động. Với doanh nghiệp, phải hiểu ai trả tiền, trả cho điều gì và các khoản thu có quan hệ thế nào với chi phí phục vụ. Với đơn vị được cấp ngân sách, cần làm rõ người thụ hưởng, kết quả nhiệm vụ và nguồn tài trợ; không tự gán doanh thu bán hàng cho một dịch vụ nội bộ.

Một bản phân tích nên trả lời được các câu hỏi nối tiếp:

```text
Ai có nhu cầu và ai trả tiền hoặc tài trợ?
                    ↓
Tổ chức cam kết giúp họ đạt kết quả gì?
                    ↓
Họ tiếp cận và nhận kết quả qua đâu?
                    ↓
Hoạt động, con người, dữ liệu và đối tác nào làm điều đó khả thi?
                    ↓
Khoản thu hoặc nguồn tài trợ và chi phí hình thành ra sao?
                    ↓
Bằng chứng nào cho thấy mô hình đang hoạt động như mô tả?
```

Không nhất thiết người sử dụng là người trả tiền. Trong một phần mềm doanh nghiệp, nhân viên có thể sử dụng, trưởng bộ phận xác nhận nhu cầu và công ty chi trả. BA cần tách vai trò của các bên để tránh thu phản hồi sử dụng rồi coi đó là bằng chứng người mua sẵn sàng thanh toán.

### 2.1. Những mô hình khác nhau mô tả những góc khác nhau

| Góc nhìn | Câu hỏi chính | Ví dụ |
|---|---|---|
| Mô hình kinh doanh | Tổ chức tạo, cung cấp và duy trì giá trị như thế nào? | Cửa hàng cung cấp hàng hóa cùng dịch vụ giao và hỗ trợ, thu tiền theo giao dịch. |
| Cơ cấu tổ chức | Đơn vị và vai trò được phân công thế nào? | Bán hàng, kho, tài chính, hỗ trợ khách hàng. |
| Mô hình quy trình | Công việc đi qua các bước và trách nhiệm nào? | Nhận đơn, kiểm tra, giao hàng, xử lý yêu cầu sau bán. |
| Mô hình hệ thống | Những hệ thống nào tham gia và trao đổi gì? | CRM, quản lý đơn hàng, kế toán và đối tác giao hàng. |
| Mô hình dữ liệu | Đối tượng và quan hệ dữ liệu nào cần lưu? | Khách hàng, đơn hàng, phiếu hoàn, vận đơn và sự kiện. |

Một sơ đồ có nhiều phòng ban chưa giải thích vì sao khách hàng lựa chọn dịch vụ. Một danh sách tính năng CRM chưa cho biết hoạt động nào đang tạo giá trị hoặc chi phí nào cần được kiểm soát.

## 3. Dùng chín khối để kiểm tra tính đầy đủ

Business Model Canvas là một cách mô tả mô hình kinh doanh bằng chín khối: phân khúc khách hàng, đề xuất giá trị, kênh, quan hệ khách hàng, dòng doanh thu, nguồn lực chính, hoạt động chính, đối tác chính và cơ cấu chi phí. Tên khối tham chiếu công cụ của Strategyzer; bảng tiếp theo là ví dụ giả lập riêng của bài. [Nguồn: Strategyzer – What Is a Business Model?](https://www.strategyzer.com/library/what-is-a-business-model).

Bảng dùng một cửa hàng trực tuyến giả lập để minh họa. Đây chưa phải kết luận về một doanh nghiệp thực tế, chưa có dữ liệu chứng minh quy mô hoặc mức lợi ích.

| Khối | Câu hỏi BA cần khảo sát trong ví dụ | Mô tả khởi đầu để xác minh |
|---|---|---|
| Phân khúc khách hàng | Ai mua, ai dùng và nhu cầu nào khác nhau? | Người mua hàng qua kênh trực tuyến; cần tách những nhóm có nhu cầu khác nhau bằng bằng chứng. |
| Đề xuất giá trị | Khách hàng muốn đạt điều gì và vì sao chọn cửa hàng? | Nhận đúng hàng, có thông tin giao đáng tin cậy và được hỗ trợ khi cần. |
| Kênh | Khách tìm hiểu, đặt và nhận kết quả qua đâu? | Trang bán hàng, thông báo trạng thái, đơn vị giao hàng và kênh hỗ trợ. |
| Quan hệ khách hàng | Tổ chức hỗ trợ và duy trì tương tác thế nào? | Tự tra cứu trạng thái, gửi yêu cầu và được hỗ trợ với tình huống ngoại lệ. |
| Dòng doanh thu | Ai trả tiền cho giá trị nào, theo giao dịch hay kỳ? | Giả định bán hàng theo giao dịch; khoản phí khác phải được xác minh riêng. |
| Nguồn lực chính | Thiếu nguồn lực nào thì không thực hiện được cam kết? | Hàng hóa, con người, dữ liệu đơn và khả năng phối hợp vận hành. |
| Hoạt động chính | Cần thực hiện tốt việc gì? | Xử lý đơn, chuẩn bị hàng, theo dõi giao, hỗ trợ và đối soát. |
| Đối tác chính | Ai cung cấp năng lực bên ngoài và chịu trách nhiệm đến đâu? | Nhà cung cấp hàng hoặc đơn vị giao; ranh giới cần có thỏa thuận. |
| Cơ cấu chi phí | Khoản nào phát sinh và biến đổi theo hoạt động? | Giá vốn, xử lý đơn, giao hàng, hỗ trợ, hệ thống và công việc sửa sai. |

Chín khối chỉ giúp đặt câu hỏi và nhìn các mối liên hệ. Điền đủ ô chưa chứng minh khách có nhu cầu, đối tác thực hiện được hay khoản thu đủ bù chi phí. Strategyzer cũng khuyến khích xem mô hình như một tập tuyên bố cần cập nhật theo bằng chứng. [Nguồn: Strategyzer – Business Model Canvas](https://www.strategyzer.com/library/the-business-model-canvas).

## 4. Phân tích mối liên kết thay vì liệt kê từng ô

Một bản mô tả có thể đầy đủ tên khối nhưng vẫn thiếu logic. Hãy chọn một đề xuất giá trị và đi theo chuỗi điều kiện để nó thành hiện thực.

Ví dụ, “khách biết được tiến độ giao hàng đáng tin cậy” đòi hỏi:

1. Có dữ liệu vận đơn gắn đúng với đơn hàng.
2. Đối tác phát các sự kiện có ý nghĩa được thống nhất.
3. Hệ thống nhận phân biệt sự kiện mới với bản gửi lại.
4. Quy tắc trạng thái xử lý được sự kiện đến muộn hoặc sai thứ tự.
5. Có cách phát hiện thiếu dữ liệu và phối hợp khôi phục.
6. Thông tin hiển thị cho khách phản ánh đúng trạng thái đã xác nhận.

Nếu thiếu một mắt xích, giao diện tra cứu đẹp vẫn có thể cung cấp thông tin sai. Phân tích mô hình kinh doanh đưa BA từ lời hứa với khách đến năng lực, dữ liệu và trách nhiệm cần có để giữ lời hứa.

### 4.1. Xác định bên tạo giá trị, bên nhận và bên chịu chi phí

| Thay đổi đề xuất | Bên có thể hưởng lợi | Bên có thể tăng công việc hoặc chi phí | Điều cần xác minh |
|---|---|---|---|
| Cho khách tự tra cứu vận đơn | Khách, nhóm hỗ trợ. | Kỹ thuật, vận hành dữ liệu, đối tác. | Khách có dùng không, dữ liệu đúng không, hỗ trợ giảm ở loại yêu cầu nào? |
| Thông báo rõ chứng từ cần bổ sung | Người gửi phiếu, kiểm soát, người duyệt. | Nhóm xây dựng và người duy trì hướng dẫn. | Có giảm gửi lại nhiều lần mà vẫn giữ kiểm soát không? |
| Ghi nhận hoàn tiền tránh trùng | Khách, tài chính, vận hành. | Nhóm tích hợp và đối soát. | Bản gửi lại có bị nhận diện đúng và có thể truy vết không? |
| Chuẩn hóa dữ liệu CRM | Bán hàng, hỗ trợ và quản lý. | Nhân viên nhập liệu, nhóm dữ liệu. | Trường dữ liệu có phục vụ công việc và chi phí cập nhật có hợp lý không? |

Giá trị có thể được phân bố không đều. BA cần đưa tác động ra trao đổi với người có thẩm quyền, tránh chỉ tối ưu thời gian của một bộ phận bằng cách chuyển việc sang bộ phận khác.

### 4.2. Phân biệt lợi ích trực tiếp và chuỗi giả thuyết

Giảm thao tác chuyển phiếu là kết quả có thể quan sát ở quy trình. Từ đó suy ra tăng doanh thu cần thêm các mắt xích: thời gian được giải phóng có dùng cho công việc tạo doanh thu không, nhu cầu có tồn tại không và có ràng buộc khác không?

BA nên ghi rõ đâu là kết quả gần, đâu là lợi ích kỳ vọng và bằng chứng nào còn thiếu. Không tự quy toàn bộ thời gian tiết kiệm thành tiền tiết kiệm nếu tổ chức chưa thực sự thay đổi nguồn lực hoặc cách sử dụng thời gian.

## 5. Cách BA khảo sát mô hình kinh doanh

### Bước 1: Chọn một phạm vi đủ cụ thể

Xác định sản phẩm, dịch vụ, phân khúc hoặc đơn vị cần phân tích; thời điểm mô tả là hiện tại hay tương lai. Một tổ chức có thể vận hành nhiều mô hình khác nhau. Gộp tất cả khách hàng, kênh và cách thu vào một bảng dễ che mất khác biệt quan trọng.

Ví dụ: “dịch vụ bán hàng trực tuyến cho người mua lẻ” cụ thể hơn “toàn bộ công ty”. Chưa có dữ kiện thì không tự kết luận mọi người mua lẻ đều có cùng nhu cầu.

### Bước 2: Phỏng vấn theo vai trò và kiểm tra bằng dữ liệu

- Người mua, người dùng: nhu cầu, điều gây khó và cách đánh giá kết quả.
- Bán hàng, hỗ trợ: cách khách tiếp cận, câu hỏi thường gặp và điểm mất liên hệ.
- Vận hành: công việc thực tế, ngoại lệ và phụ thuộc.
- Tài chính hoặc người phụ trách số liệu: khoản thu, chi phí và cách ghi nhận trong phạm vi phân tích.
- Chủ hệ thống và đối tác: khả năng cung cấp dữ liệu, giới hạn và trách nhiệm.
- Người quyết định: mục tiêu, ưu tiên và đánh đổi được chấp nhận.

Phát biểu “khách hàng quan tâm nhất đến tốc độ” là thông tin đầu vào. Cần xem nguồn và tình huống, có thể kiểm tra bằng phỏng vấn, quan sát hành vi, phản hồi hoặc dữ liệu giao dịch phù hợp. Không biến ý kiến nội bộ thành sự thật về toàn bộ khách hàng.

### Bước 3: Đánh dấu tình trạng bằng chứng

| Loại | Cách ghi |
|---|---|
| Dữ kiện đã kiểm tra | Nêu nguồn, phạm vi mẫu, thời điểm và điều được xác nhận. |
| Giả định | Viết nội dung cùng lý do tạm dùng và cách dự định kiểm chứng. |
| Câu hỏi mở | Chỉ rõ quyết định bị ảnh hưởng, người cần trả lời và mốc cần kết quả. |
| Mâu thuẫn | Ghi các nguồn khác nhau và ví dụ tạo kết quả khác nhau. |
| Đề xuất tương lai | Phân biệt với cách tổ chức hiện đang vận hành. |

### Bước 4: Rà soát chuỗi liên kết

Chọn một nhóm đối tượng và lần từ nhu cầu đến giá trị, kênh, hoạt động, nguồn lực, đối tác, khoản thu và chi phí. Mỗi liên kết cần có nghĩa cụ thể. “Có CRM nên bán tốt hơn” còn thiếu giải thích về hành vi nào sẽ thay đổi và dữ liệu nào xác nhận.

### Bước 5: Chuyển phát hiện thành câu hỏi thay đổi

Kết quả có thể dẫn đến nhu cầu làm rõ một quy trình BPMN, quy tắc DMN, yêu cầu dữ liệu, cách đối soát SQL hoặc phương án CRM. Mô hình kinh doanh chỉ ra nơi cần phân tích sâu; nó không thay thế những mô hình chi tiết đó.

## 6. Tình huống: phiếu chi là năng lực hỗ trợ tạo giá trị

Phiếu chi là hoạt động nội bộ, chưa phải một mô hình kinh doanh riêng trong dữ kiện được giao. BA cần đặt nó vào bối cảnh: tổ chức cần chi đúng việc, đúng trách nhiệm và có bằng chứng để hoạt động được duy trì. Chưa có dữ kiện cho phép khẳng định một phiếu được duyệt nhanh hơn sẽ trực tiếp làm doanh thu tăng bao nhiêu.

Quy tắc giả lập bắt buộc:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

### 6.1. Chuỗi đóng góp có thể kiểm chứng

```text
Kiểm tra đầu vào và chọn đúng cấp
                 ↓
Giảm phiếu phải chuyển lại giữa các cấp
                 ↓
Giảm một phần thời gian chờ và công việc sửa sai
                 ↓
Hỗ trợ hoạt động chi có kiểm soát
                 ↓
Đóng góp vào khả năng tổ chức thực hiện công việc
```

Chuỗi này là giả thuyết về cơ chế tác động cần kiểm tra. Ngay cả khi chọn cấp đúng, thời gian chờ vẫn có thể cao do người duyệt chưa xử lý hoặc chưa có cơ chế thay thế. BA cần đo và phân tích nguyên nhân thay vì mặc định mỗi mắt xích chắc chắn xảy ra.

### 6.2. Chọn chỉ số đúng mức

Có thể đề xuất:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần xác định giờ làm việc hay giờ liên tục, phạm vi lượt gửi lại và cách báo cáo phiếu còn chờ. Phiếu số tiền không hợp lệ hoặc thiếu chứng từ vẫn vào hàng chờ là vi phạm điều kiện tiếp nhận, cần theo dõi riêng. Nếu thiếu sự kiện bắt đầu xử lý, chưa tính được thời gian chờ theo định nghĩa này.

Thời gian chờ giảm là một kết quả vận hành. Muốn kết luận giá trị ròng, còn cần xem công sức xây dựng, vận hành, duy trì dữ liệu và các tác động khác. Không tự đặt mục tiêu giảm theo một tỷ lệ khi chưa có đường cơ sở.

## 7. Phân biệt doanh thu, dòng tiền và giá trị khách nhận trong ví dụ hoàn tiền

Tình huống độc lập: đơn hàng **900.000 đồng**, có hai lần hoàn hợp lệ **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng. Cần nhận diện bản gửi lại để không tạo lần hoàn mới.

Nếu cả hai lần hoàn hợp lệ đã hoàn tất và bản trùng không tạo giao dịch mới:

```text
Tổng hoàn hợp lệ = 300.000 + 200.000 = 500.000 đồng
Số tiền còn lại của đơn = 900.000 − 500.000 = 400.000 đồng
```

400.000 đồng là số tiền còn lại theo các dữ kiện giao dịch này. Chưa có giá vốn, phí, chi phí xử lý hoặc quy tắc ghi nhận nên không được gọi đó là lợi nhuận. Cũng chưa có bằng chứng việc hoàn tiền đã giữ được khách hàng; đó là kết quả khác cần khảo sát và theo dõi.

Từ góc nhìn mô hình kinh doanh, xử lý hoàn đúng hỗ trợ lời hứa sau bán và bảo vệ dữ liệu giao dịch. Từ góc nhìn yêu cầu, cần làm rõ định danh, trạng thái hoàn và hành vi khi nhận trùng. Từ góc nhìn đối soát, cần kiểm tra dữ liệu thực tế chỉ ghi nhận đúng các lần hoàn hợp lệ. Các góc nhìn kết nối nhau nhưng không thay thế nhau.

## 8. Tránh chọn giải pháp trước khi hiểu mô hình

Một yêu cầu “mua CRM” nên được phân tích qua những câu hỏi:

- Nhóm khách hàng nào cần được phục vụ tốt hơn?
- Điểm đứt trong quan hệ khách hàng đang ở đâu?
- Dữ liệu, công việc và trách nhiệm nào cần thay đổi?
- Tính năng nào đáp ứng nhu cầu, tính năng nào chỉ thêm công sức nhập liệu?
- Chi phí mới và giới hạn của mỗi phương án là gì?
- Bằng chứng nào cho biết phương án được dùng và tạo kết quả?

Trong bài Fit–Gap, dữ liệu so sánh **hai phương án CRM** phải đi từ nhu cầu đến phần đáp ứng và phần thiếu. Không tự chọn phương án có nhiều tính năng hơn.

Bài lựa chọn nhà cung cấp sử dụng **ba hồ sơ độc lập**, không lấy kết quả hai CRM làm kết quả của ba nhà cung cấp. Bên chưa chứng minh đủ điều kiện bị loại trước khi chấm điểm. Mối liên hệ với mô hình kinh doanh là đánh giá năng lực đối tác có giúp thực hiện cam kết với khách và vận hành được hay không; điểm số không thay thế điều kiện bắt buộc.

## 9. Bài thực hành: nối thay đổi nội bộ với giá trị

### 9.1. Đề bài

Giả sử một doanh nghiệp bán hàng trực tuyến muốn cung cấp thông tin giao hàng đáng tin cậy và hỗ trợ sau bán rõ ràng. Các dữ kiện bổ sung này chỉ phục vụ bài tập:

- Doanh nghiệp thu tiền theo đơn bán hàng; chưa có dữ liệu giá vốn, phí và tổng chi phí phục vụ.
- Có một đối tác giao hàng phát sự kiện qua API. Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; cần đối soát theo mã vận đơn và mã sự kiện.
- Các đơn vị nội bộ dùng phiếu chi với đúng quy tắc mục 6.
- Chưa có đường cơ sở về thời gian chờ hoặc tỷ lệ sai cấp.
- Chưa có bằng chứng cho thấy khách sẽ mua thêm nếu trạng thái giao hàng chính xác hơn.

Bốn phiếu giả lập:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| V01 | 0 | Đủ |
| V02 | 25.000.000 | Thiếu |
| V03 | 19.999.999 | Đủ |
| V04 | 20.000.000 | Đủ |

Thực hiện trước khi xem phần tự đối chiếu:

1. Viết bản mô tả mô hình kinh doanh trong năm đến bảy câu, phân biệt điều đã biết với giả định.
2. Lập một chuỗi từ lời hứa thông tin giao hàng đến hoạt động, dữ liệu và trách nhiệm cần có.
3. Giải thích phiếu chi đóng góp ở đâu; không tự biến quy trình này thành doanh thu riêng.
4. Chọn một kết quả vận hành và một lợi ích kỳ vọng; nêu bằng chứng cần có cho từng loại.
5. Xác định kết quả bốn phiếu và hai câu hỏi phải khảo sát trước khi tự động hóa đầy đủ.
6. Với ví dụ hoàn tiền mục 7, giải thích vì sao 400.000 đồng chưa phải lợi nhuận.

### 9.2. Tự đối chiếu

Bản mô tả có thể nêu doanh nghiệp bán theo đơn qua kênh trực tuyến và muốn cung cấp thông tin giao hàng đáng tin cậy cùng hỗ trợ sau bán. Giá trị kỳ vọng cần được kiểm chứng với người mua; chưa có căn cứ rằng đây là yếu tố quyết định mua thêm. Hoạt động cần thiết gồm xử lý đơn, trao đổi trạng thái với đối tác, hỗ trợ và đối soát. Dữ liệu đơn, vận đơn và sự kiện là nguồn lực thông tin quan trọng. Đối tác giao hàng là một bên cung cấp năng lực, cần phân định trách nhiệm phát, nhận và khôi phục sự kiện. Chi phí phục vụ và khả năng duy trì mô hình chưa kết luận được vì dữ liệu còn thiếu.

Chuỗi giao hàng cần gắn đơn với mã vận đơn, gắn từng sự kiện với mã sự kiện, thống nhất nghĩa trạng thái và cách xử lý đến muộn hoặc bản gửi lại. Đối soát cần nguồn kỳ vọng và điều kiện chờ để phát hiện thiếu; chưa nhìn thấy một sự kiện tại một thời điểm chưa đủ để khẳng định thất lạc. Cần người xác nhận nghiệp vụ, chủ hệ thống hai bên và đầu mối vận hành khôi phục.

Phiếu chi hỗ trợ việc sử dụng nguồn lực có kiểm soát. Kết quả gần có thể là giảm chuyển lại do sai cấp; lợi ích rộng hơn có thể là giảm công sức sửa sai hoặc hỗ trợ hoạt động kịp thời. Muốn kết luận cần dữ liệu luồng, dấu thời gian, cấp thực tế và cách đo trước–sau. Muốn kết luận tăng mua lại cần dữ liệu và phân tích riêng, không suy trực tiếp từ chỉ số nội bộ.

| Phiếu | Kết quả đúng |
|---|---|
| V01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| V02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| V03 | Chuyển trưởng bộ phận. |
| V04 | Chuyển giám đốc. |

Hai câu hỏi quan trọng có thể là: tiêu chí “đủ chứng từ” do ai xác nhận và dựa vào đâu; dữ liệu nào lưu thời điểm vào hàng chờ, bắt đầu xử lý và cấp thực tế. Ngoài ra cần xác định cách xử lý gửi lại, người có quyền xác nhận quy tắc và phạm vi thay đổi.

Trong hoàn tiền, 400.000 đồng là kết quả lấy tiền đơn trừ tổng hoàn hợp lệ. Chưa trừ giá vốn, phí và các chi phí khác, chưa xác định cách ghi nhận, nên không có căn cứ gọi đó là lợi nhuận.

## 10. Những lỗi làm bản phân tích thiếu giá trị

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Ghi mọi người đều là khách hàng. | Không rõ nhu cầu khác nhau và ai trả tiền. | Tách vai trò, phân khúc và kiểm tra bằng chứng. |
| Viết đề xuất giá trị bằng tên tính năng. | Chưa giải thích kết quả người nhận cần. | Mô tả việc người dùng muốn hoàn thành và điều được cải thiện. |
| Chỉ liệt kê đối tác. | Không rõ phụ thuộc và trách nhiệm. | Gắn đối tác với năng lực, dữ liệu và điều kiện thực hiện. |
| Đồng nhất số tiền còn lại với lợi nhuận. | Kết luận sai khi thiếu dữ liệu chi phí và ghi nhận. | Gọi đúng chỉ tiêu tính được và ghi giới hạn. |
| Đưa mô hình tương lai vào bản hiện trạng. | Khó biết điều gì đang xảy ra và điều gì chỉ là đề xuất. | Ghi thời điểm, phiên bản và tình trạng bằng chứng. |
| Quy mọi cải thiện nội bộ thành tăng doanh thu. | Đường liên kết nhân quả thiếu căn cứ. | Tách kết quả gần, giả thuyết lợi ích và cách kiểm chứng. |
| Chọn công cụ trước khi phân tích nhu cầu. | Tối ưu tính năng thay vì giá trị. | Dùng mô hình để xác định vấn đề và tiêu chí trước so sánh. |

## 11. Sản phẩm đầu ra đủ để tiếp tục phân tích

Một bản phân tích hữu ích có thể gồm một trang mô tả mô hình, một sơ đồ liên kết giá trị, danh sách bằng chứng và các câu hỏi ưu tiên. Người đọc cần biết phạm vi, thời điểm, ai nhận giá trị, ai trả tiền hoặc tài trợ, cách tổ chức thực hiện và những giả định chưa được kiểm chứng.

Từ đó BA chọn những phần cần đi sâu bằng khảo sát, BPMN, DMN, Fit–Gap, đặc tả hoặc SQL. Trong hồ sơ năng lực, nên thể hiện một ví dụ bạn đã phát hiện liên kết thiếu, kiểm chứng giả định và chuyển nó thành quyết định hoặc yêu cầu có căn cứ. Mục tiêu là giải thích được cơ chế tạo giá trị, không chỉ điền đầy một biểu mẫu.