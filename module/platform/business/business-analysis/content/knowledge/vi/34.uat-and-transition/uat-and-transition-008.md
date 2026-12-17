# Lập biên bản UAT và xử lý lỗi tồn đọng khi chấp nhận có điều kiện

## 1. Mục tiêu của bài học

Cuối UAT, nhóm có thể đã kiểm chứng phần lớn hành trình nhưng vẫn còn lỗi giao diện, một báo cáo tự động chưa chạy hoặc một phụ thuộc chưa được thử thật. Viết “nghiệm thu có điều kiện, nhà cung cấp sửa sau” không đủ để biết phần nào đã được chấp nhận, ai đang chịu rủi ro và điều gì xảy ra nếu việc sửa không hoàn tất.

Biên bản UAT cần nối **phạm vi và phiên bản → tiêu chí → lần chạy/bằng chứng → lỗi tồn → quyết định có giới hạn → điều kiện và người nhận xử lý**. Nó không biến ca chưa chạy thành đạt, không tự cấp quyền triển khai và không làm lỗi nghiệp vụ bắt buộc thành chấp nhận được chỉ nhờ có chữ ký.

Sau bài này, người học có thể:

- Lập biên bản mô tả đúng kết quả UAT, giới hạn bằng chứng và quyền quyết định.
- Phân biệt lỗi còn mở, rủi ro được xem xét, điều kiện trước sử dụng và cam kết xử lý sau.
- Đánh giá phần tồn đọng theo tác động/phạm vi/khả năng kiểm soát, thay vì chỉ nhìn nhãn mức độ hoặc tỷ lệ PASS.
- Viết điều kiện có chủ thể, mốc, tiêu chí, bằng chứng, người xác nhận và cách xử lý nếu không đạt.
- Theo dõi sửa lỗi, thử lại, đóng điều kiện và chuyển tiếp hồ sơ đang mở mà vẫn giữ lịch sử.
- Vận dụng ca phiếu, phép đo và các ca độc lập trong module đúng nguồn.

Tất cả tên dự án, mã, phiên bản, số liệu, vai trò và mốc bổ sung trong bài là **giả lập hoặc đề xuất**. Chúng không là kết quả UAT thật hoặc chính sách nghiệm thu có sẵn của một tổ chức. Không gửi biên bản, thông báo, triển khai hoặc giao dịch thật trong bài.

## 2. Chấp nhận có điều kiện phải là một quyết định có giới hạn

### 2.1. Phân biệt những trạng thái dễ bị gộp

| Nội dung | Điều nó xác nhận | Chưa tự xác nhận |
|---|---|---|
| Ca kiểm thử đạt | actual khớp expected đúng nguồn trên bản/phạm vi đã thử | mọi ca khác hoặc sản xuất cũng đạt |
| Đã sửa lỗi | đội thực hiện báo có thay đổi | ca lỗi đã chạy lại đạt, tác động cũ đã khắc phục |
| Chấp nhận UAT | người có trách nhiệm chấp nhận kết quả/phạm vi theo cơ chế | mọi điều kiện triển khai/dữ liệu/vận hành đã đạt |
| Chấp nhận có điều kiện | một phạm vi được chấp nhận kèm điều kiện/ràng buộc cụ thể | lỗi được xóa, ca chưa rõ trở thành đạt hoặc mở toàn bộ |
| Cho áp dụng | hành động sử dụng/triển khai trong phạm vi và quyền đã giao | kết quả ngoài phạm vi hoặc mọi hồ sơ cũ được đổi tự động |
| Đóng điều kiện | tiêu chí điều kiện có bằng chứng và người xác nhận phù hợp | issue khác hoặc mọi tác động lịch sử cũng đã giải quyết |

Tổ chức có thể dùng tên trạng thái khác; biên bản cần ghi nghĩa, phạm vi và mốc hiệu lực. Nếu chấp nhận UAT và cho sử dụng nằm trong cùng một quyết định đã được giao, ghi rõ nội dung đó; không tự tạo hai cổng xin phép. Nếu quyền triển khai chưa nằm trong phạm vi, không suy từ chữ ký UAT rằng đã có quyền đó.

Chấp nhận một rủi ro không đồng nghĩa đóng lỗi kỹ thuật. Có thể lỗi vẫn Open, biện pháp tạm đang Active và quyết định cho một phạm vi có hiệu lực tới mốc cụ thể. Ngược lại, issue Closed do đổi loại hoặc chuyển backlog không tự là bằng chứng tiêu chí UAT đạt.

### 2.2. Điều kiện trước và việc phải hoàn thành sau khác nhau

| Loại | Ví dụ giả lập | Cách ghi rõ |
|---|---|---|
| Điều kiện trước dùng | chạy lại ca ngưỡng đúng trên bản được chọn | chưa dùng phần bị ảnh hưởng khi chưa có bằng chứng đạt |
| Giới hạn phạm vi | chỉ áp cho nhóm/kênh đã có bằng chứng và kiểm soát | cách nhận diện/chặn phần ngoài phạm vi, nơi xử lý thay thế |
| Biện pháp tạm | báo cáo được cung cấp qua cách thủ công đã kiểm chứng | ai làm, nguồn, nhịp, người nhận, khả năng thay thế và kiểm tra |
| Cam kết xử lý sau | sửa tự động hóa của báo cáo trước mốc D+5 đề xuất | tiêu chí đóng, người sửa/xác nhận và xử lý quá hạn |
| Điểm xem lại | cuối phạm vi thử hoặc khi biện pháp tạm lỗi | người quyết định, dữ kiện phải có và hành động trong quyền |

Mốc D+5 trong bài chỉ là mốc học tập được đề xuất, không là SLA của nguồn. “Sửa sớm”, “theo dõi thêm” và “người dùng lưu ý” chưa đủ làm điều kiện. Nếu chưa có khả năng kiểm soát hoặc không biết rủi ro, cần ghi thiếu bằng chứng/không sẵn sàng ở phần tương ứng thay vì viết một cam kết mơ hồ.

### 2.3. Ai quyết định điều gì?

BA tổng hợp nguồn, phạm vi, bằng chứng và phương án; QA/người thử cung cấp kết quả; đội kỹ thuật xác nhận bản sửa/phụ thuộc; vận hành nhận biện pháp tạm; chủ nghiệp vụ hoặc người được giao quyền quyết định phần chấp nhận. Cách phân vai này là **đề xuất**, cần khớp cơ chế thật.

ISTQB đặt acceptance testing trong sự phối hợp giữa BA/chủ sản phẩm và người kiểm thử, gắn tiêu chí với nhu cầu nghiệp vụ. Xem [ISTQB Acceptance Testing](https://istqb.org/certifications/certified-tester-acceptance-testing/). Điều đó không có nghĩa BA được tự ký thay mọi người hoặc người dùng thử phải tự xác nhận cơ chế kỹ thuật ngoài khả năng quan sát.

Người ký duyệt phiếu từ 20 triệu không tự là người chấp nhận mọi rủi ro sản phẩm. Người sửa issue không mặc nhiên là người chấp nhận tác động nghiệp vụ. Danh sách người dự họp không tự thay quyết định của đúng trách nhiệm; cần ghi ai xác nhận kết quả, ai nhận việc và ai ra quyết định, với phạm vi quyền tương ứng.

## 3. Chuẩn bị hồ sơ để viết biên bản

### 3.1. Chốt đối tượng được chấp nhận

Biên bản cần định danh bản ứng dụng/cấu hình, đặc tả, quy tắc, hợp đồng, ma trận quyền, dữ liệu thử và môi trường. Một tên sản phẩm chung hoặc đường dẫn “latest” chưa đủ để biết đã thử gì.

| Phần | Nội dung cần ghi |
|---|---|
| Mục tiêu/phạm vi | hành trình, đối tượng, đơn vị/kênh và điểm đầu–cuối |
| Ngoài phạm vi | phần chưa được thử/chưa áp dụng, người/luồng nhận thay |
| Chuẩn expected | nguồn quy tắc/tiêu chí và phiên bản có hiệu lực |
| Bản/môi trường | build/cấu hình/phụ thuộc thật hoặc mô phỏng |
| Bộ ca và lần chạy | ca đã thực hiện, run, chủ thể/quyền/dữ kiện đầu |
| Kết quả | đạt, không khớp, chưa chạy, bị chặn, chưa đủ bằng chứng theo nghĩa công cụ |
| Bằng chứng | liên kết tác vụ/giao dịch/trạng thái và giới hạn |
| Lỗi/rủi ro tồn | ID, tác động, phương án/điều kiện và trách nhiệm |
| Quyết định | chấp nhận phần nào, từ khi nào, điều kiện trước/sau và người quyết định |

Một bản sửa sau UAT có thể làm thay đổi phần đã kiểm chứng. Trước khi đưa vào biên bản cuối, xác định ca/bằng chứng cũ còn áp dụng tới đâu và phần nào phải chạy lại trên bản mới. Không đổi nhãn B1 thành B2 cho run cũ hoặc dùng ảnh màn hình bản cũ như actual bản mới.

### 3.2. Tổng số ca không thay bao phủ

Tổng số ca có thể giúp kiểm tra hồ sơ: ca đạt + không khớp + chưa thực hiện phải giải thích được tập trong phạm vi, với cách đếm rõ. Một ca có nhiều lần chạy không tự là nhiều yêu cầu đã bao phủ. Ca bị chặn do thiếu tài khoản/môi trường chưa phải ca từ chối quyền đã đạt.

Báo cả những câu hỏi nghiệp vụ quan trọng: biên 20 triệu, tiền sai, thiếu chứng từ, quyền thực thi, gửi lại và kết quả chưa biết. 99 ca đúng không bù một ca duyệt sai thẩm quyền. Không đổi expected cho khớp actual để tăng tỷ lệ PASS.

Ví dụ tổng **giả lập độc lập**: 10 ca trong phạm vi có 7 đạt, 1 không khớp, 1 chưa chạy và 1 bị chặn. Có thể nói tỷ lệ đạt trên 10 là 70% nếu định nghĩa như vậy; không gọi 7/8 trên các ca đã có kết quả là độ sẵn sàng toàn phạm vi. Hai ca chưa thực hiện vẫn là giới hạn, cần xem tác động/câu hỏi chứ không chỉ một mẫu số.

### 3.3. Expected, actual và quyết định là ba lớp

Expected đến từ nguồn đúng trước khi diễn giải actual. Actual là bằng chứng đã quan sát trên bản/môi trường/lần chạy. Quyết định chấp nhận sử dụng hai lớp đó cùng giới hạn/rủi ro/phương án. Một chữ ký không viết lại actual và một actual lặp lại không tự trở thành chuẩn.

Với ca tiền 20000000/FULL, nguồn đúng là giám đốc. Nếu expected cũ ghi trưởng bộ phận và actual cũng vậy, báo cáo PASS dựa trên chuẩn sai. Giữ run đó, sửa bản ca theo nguồn, xử lý thực thi và chạy lại phần liên quan; không đổi ngưỡng hoặc xóa lịch sử. Biên bản phải thể hiện phần đã được kiểm chứng lại thay vì chỉ nói “đã chỉnh tài liệu”.

## 4. Phân tích lỗi tồn trước khi chọn chấp nhận có điều kiện

### 4.1. Dòng lỗi cần nói được tác động

Mẫu **đề xuất**:

```text
ID, tiêu đề và trạng thái issue:
Yêu cầu/tiêu chí/case/run và bản liên quan:
Expected có nguồn, actual và bằng chứng:
Điều kiện xảy ra, đối tượng/kênh và tác động đã biết:
Phần ảnh hưởng chưa xác định:
Mức độ ảnh hưởng và ưu tiên theo cơ chế được xác nhận:
Phương án: sửa trước / giới hạn / biện pháp tạm / hoãn / chưa đủ căn cứ:
Người sửa, người nhận biện pháp tạm, người xác nhận và người quyết định:
Mốc/tiêu chí đóng/điểm xem lại:
```

Mức độ ảnh hưởng khác thứ tự ưu tiên. Một lỗi chưa sửa ngay không tự ít nghiêm trọng; một yêu cầu gấp không tự nghiêm trọng về nghiệp vụ. Dùng nhãn của tổ chức nếu có nhưng luôn mô tả tác động/phạm vi; tránh chỉ viết P1/P2/P3 không có nghĩa đi kèm.

### 4.2. Các câu hỏi trước khi đề xuất để lại lỗi

- Lỗi làm sai điều kiện bắt buộc, quyền, số tiền, định danh hay trạng thái không? Có tác động đã tạo không?
- Phạm vi thực sự được chứng minh là gì; còn ranh giới/kênh chưa biết nào?
- Có thể chặn phần lỗi một cách kiểm chứng được, hay chỉ yêu cầu người dùng đừng bấm?
- Biện pháp tạm có giữ kết quả đúng, đã chạy qua và có người đủ quyền/năng lực nhận chưa?
- Khối lượng, phụ thuộc, khả năng phát hiện và đối soát có phù hợp không? Nếu biện pháp tạm không làm được thì sao?
- Điều kiện nào phải đạt trước dùng, điều gì được làm sau và ai có quyền chấp nhận phần còn lại?
- Mốc hết hiệu lực/xem lại, tiêu chí đóng và hành động quá hạn có rõ không?

NASA hướng dẫn phân tích quyết định dựa trên tiêu chí, phương án, bằng chứng và giới hạn/bất định; phương án không đáp ứng tiêu chí bắt buộc cần bị loại. Xem [NASA Decision Analysis](https://www.nasa.gov/reference/6-8-decision-analysis/). Bài mượn cách lập luận này cho hồ sơ quyết định; không coi quy trình NASA là quy định UAT của mọi tổ chức.

Nếu thiếu dữ kiện có thể thay đổi quyết định, thu thập đúng phần cần thay vì tự điền “rủi ro thấp”. Chưa thử backend chống trùng không phải bằng chứng chống trùng đạt; thiếu log không phải bằng chứng không có lỗi.

### 4.3. Quy tắc nguồn không được biến thành khoản nợ hợp thức hóa

Đối với ca phiếu, trước tiên tiền phải là số nguyên dương. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước cấp. Với đủ chứng từ/tiền hợp lệ, dưới 20000000 trưởng bộ phận, từ 20000000 giám đốc. Không chấp nhận cho luồng bị lỗi tiếp tục duyệt sai cấp rồi ghi “sẽ sửa ngưỡng sau”.

FULL phải là đã được xác minh đầy đủ cho đúng bộ/bản; tải tệp không tự là FULL. UNKNOWN/lỗi nguồn chưa tự là đủ hoặc thiếu đã xác nhận. Một hướng chờ xác minh cần được xác nhận, không phải dùng chấp nhận có điều kiện để mặc định FULL.

Có thể đề xuất chưa dùng phần lỗi, quay về luồng đã được xác nhận hoặc thu hẹp phạm vi nếu thực sự tách được, có người nhận và kiểm chứng ranh giới. Đó là quyết định phạm vi/kiểm soát, không phải cấp quyền cho lỗi xảy ra. Việc “chỉ dùng dưới 20 triệu” không đủ nếu tiền sai, thiếu chứng từ hoặc replay vẫn tạo tác vụ; phải xét tất cả điều kiện/phụ thuộc liên quan.

## 5. Ví dụ viết biên bản từ một gói kết quả giả lập

### 5.1. Dữ kiện để lập hồ sơ, chưa phải kết quả hệ thống thật

Dự án minh họa P-APP xử lý phiếu tới tác vụ duyệt và báo cáo chờ/sai cấp; chi tiền nằm ngoài phạm vi. Phạm vi dự kiến là nhóm A, kênh nộp đã thử và cấu hình C2. D0 là mốc quyết định giả lập, D+2/D+5 là mốc học tập đề xuất; không phải ngày hoặc SLA được nguồn ấn định.

Gói kết quả **mô phỏng để học cách viết biên bản**:

| ID | Phát hiện ở B1 | Kết quả mô phỏng về sau | Cách ghi trong biên bản |
|---|---|---|---|
| E-01 | 20000000/FULL vào trưởng bộ phận | B2/C2 chạy lại đúng biên/dưới/trên, cấp thực phù hợp nguồn, có run và tác vụ mẫu | ghi đã sửa/kiểm chứng trên B2 theo bằng chứng mô phỏng; giữ run B1 |
| E-02 | tiền hợp lệ/MISSING vẫn tạo tác vụ | B2/C2 ca thiếu, tiền sai kèm thiếu, FULL cho thấy đúng thứ tự và không có tác vụ trái điều kiện trong phạm vi thử | không dùng điều kiện để bỏ lỗi cũ; liên kết bản sửa/run mới |
| E-03 | retry cùng ý định tạo thêm tác vụ | B2/C2 các ca replay/mất phản hồi/đồng thời liên quan cho một tác động theo hợp đồng trong phạm vi thử | ghi đúng phần đã chứng minh, không suy mọi kênh chưa thử |
| E-04 | lịch tự gửi báo cáo không chuyển được tới nơi nhận | dữ liệu báo cáo và xuất theo thao tác được giao đã so khớp; tự gửi còn lỗi | còn Open; xem xét biện pháp cung cấp tạm và điều kiện, không ghi báo cáo tự động đạt |

Những kết quả này là dữ kiện giả lập của ví dụ, không phải công cụ đã thực hiện UAT. Ký hiệu bằng chứng đề xuất có thể là RUN-B2-EDGE, RUN-B2-DOC, RUN-B2-REPLAY, MAP-REPORT; khi dùng thật phải thay bằng run/nguồn có thể mở và kiểm tra lại. Không để ID mẫu trông như liên kết evidence thật.

Ca quyền phù hợp ma trận đã xác nhận, trạng thái/hợp đồng và phụ thuộc trong phạm vi cũng phải có kết quả tương ứng. Nếu chưa có, ghi chưa kiểm chứng và không dùng bảng trên để tự kết luận toàn bộ UAT đã đạt. Trong ví dụ, quyết định chỉ có thể dựa vào gói bằng chứng mô phỏng được nêu, cùng các điều kiện còn mở dưới đây.

### 5.2. Phân tích E-04 trước khi chọn biện pháp tạm

Lỗi E-04 là lỗi chuyển báo cáo theo lịch, không được gọi là dữ liệu đúng nếu chưa so nguồn. Ví dụ giả định MAP-REPORT đã so mốc, khóa, tiền/cấp/trạng thái và phần log thiếu; view và bản xuất thao tác có cùng định nghĩa. Nếu dữ liệu nguồn/báo cáo sai hoặc chưa biết, một thao tác xuất thủ công không tự giải quyết được.

Biện pháp tạm **đề xuất**: người vận hành được giao tạo và chuyển bản báo cáo theo cách đã kiểm chứng tới đúng người nhận, theo lịch/khối lượng được thống nhất cho nhóm A. Ghi mốc cắt, thời điểm trích, nguồn/bản và phần chưa biết; người nhận xác nhận đủ khả năng dùng để theo dõi. Chưa có một vòng diễn tập đầy đủ tới người nhận thì đó vẫn là điều kiện trước dùng, chưa phải biện pháp đã sẵn sàng.

Cần kiểm tra quyền xem/xuất/chuyển, nơi lưu bản, trách nhiệm người chính/người thay thế và cách phát hiện bỏ lịch. Không đưa chi tiết SQL hoặc cấu hình vào luồng người dùng cuối nếu họ chỉ cần bản báo cáo. Không dùng “người dùng tự nhắc nhau” làm kiểm soát thay thế mà chưa có người nhận trách nhiệm và bằng chứng khả thi.

Điều này chưa chứng minh giảm chờ hoặc giảm sai cấp thật. Nó chỉ giúp duy trì khả năng quan sát theo định nghĩa trong phạm vi đã chọn. Nếu khối lượng vượt khả năng thủ công hoặc không còn người nhận, phải xem lại hiệu lực quyết định chứ không tự mở rộng.

### 5.3. Bản ghi điều kiện đề xuất

| Mã | Loại/điểm áp dụng | Việc phải đạt | Chủ thể/tiêu chí và bằng chứng | Nếu chưa đạt |
|---|---|---|---|---|
| C-01 | trước dùng nhóm A | diễn tập trọn vòng cung cấp báo cáo tạm | vận hành chính/người thay thế và người nhận được giao; bản đúng mốc/định nghĩa, phần thiếu hiển thị rõ, chuyển tới đúng nơi; log diễn tập/đối soát/xác nhận | chưa bắt đầu phần sử dụng dựa vào kiểm soát này; giải quyết hoặc chọn phương án khác trong quyền |
| C-02 | giới hạn trước và trong dùng | phạm vi nhóm A/kênh/cấu hình đã được chứng minh, phần ngoài có nơi xử lý | chủ hệ thống/vận hành; danh sách/phân định ranh giới và ca chứng minh không đi nhầm vào phần chưa được chấp nhận | chưa mở phạm vi không kiểm soát được; xem lại quyết định nếu ranh giới không giữ |
| C-03 | xử lý sau, trước D+5 đề xuất | sửa tự gửi báo cáo và kiểm chứng đường tự động | đội sửa + người thử/nhận báo cáo; bản định danh, cùng dữ liệu/định nghĩa/đúng nơi nhận, không gửi trùng/trái quyền theo hợp đồng, evidence run mới | ghi quá hạn, người quyết định xem xét phương án/hiệu lực; không tự gia hạn im lặng |
| C-04 | trong thời gian tạm | thực hiện/đối soát từng kỳ và báo khi thất bại | vận hành/người thay thế; bản báo cáo, mốc, người nhận, issue nếu thiếu; cách giám sát theo cơ chế đã chốt | kích hoạt hành động đã giao, giữ phần chưa biết; không gán kiểm soát đạt nếu kỳ đó không thực hiện |
| C-05 | điểm xem lại D+2 đề xuất hoặc khi có sự cố liên quan | đánh giá biện pháp tạm và phạm vi còn phù hợp | người có quyền quyết định; bằng chứng các kỳ, khối lượng, lỗi/giới hạn và việc còn mở | có quyết định tiếp/thu hẹp/tạm dừng phù hợp, bản mới và lý do |

Người/vai trò trong bảng phải được điền cụ thể khi áp dụng; “team xử lý” không đủ phân trách nhiệm. Mốc D+2/D+5 phải được các bên thống nhất theo khả năng và tác động trước khi ghi thành cam kết thật. Điều kiện cần bằng chứng độc lập với lời “đã xong” của người sửa.

Không bắt mọi quyết định đều cần cả năm điều kiện. Đây là mẫu để học; dùng những điều kiện cần cho phạm vi/tác động thật, không tạo công việc hoặc cổng phê duyệt không có mục đích. Một điều kiện đã được xác nhận trong quyền cho phép thì tiếp tục theo quyết định, không xin lại chỉ vì mã trạng thái chuyển từ Pending sang Met.

## 6. Mẫu biên bản UAT có thể kiểm tra lại

Mẫu dưới đây là **bản dự thảo học tập**, không là biên bản đã được ký hoặc chấp nhận thật. Có thể dùng hệ thống quản lý công việc/tài liệu khác, miễn giữ cùng thông tin.

### 6.1. Thông tin chung và căn cứ

```text
Mã/bản biên bản:
Trạng thái: Dự thảo / đã có quyết định theo cơ chế của tổ chức
Mục tiêu UAT và quyết định cần đưa ra:
Phạm vi, nhóm/kênh/đối tượng, điểm đầu–cuối:
Ngoài phạm vi và nơi nhận phần đó:
Bản ứng dụng/cấu hình; đặc tả/quy tắc/hợp đồng/quyền có phiên bản:
Môi trường, phụ thuộc thật/mô phỏng và giới hạn:
Bộ ca/run, người thực hiện, dữ liệu và mốc kiểm tra:
Nguồn tiêu chí, điều kiện bắt buộc và cách đánh giá:
```

Ghi rõ đơn vị, múi giờ nếu có mốc; phiên bản dữ liệu/quy tắc cho ca biên và quyền. Nếu thiếu một nguồn quan trọng, đưa vào phần chưa đủ thay vì tạo một nội dung giả để hoàn chỉnh biểu mẫu.

### 6.2. Kết quả và danh sách tồn

```text
Tổng hợp ca theo nghĩa công cụ, không gộp chưa chạy vào đạt:
Các hành trình/quy tắc/quyền đã chứng minh và giới hạn:
Các ca không khớp/chưa chạy/bị chặn/chưa đủ evidence:
Bảng truy vết yêu cầu → ca → run → bằng chứng:
Danh sách issue: ID, tác động/phạm vi, trạng thái, bản và nguồn:
Rủi ro còn lại/bất định, phương án đã xét và lý do lựa chọn:
Biện pháp tạm: khả năng thực hiện, người nhận và kết quả diễn tập:
```

Giữ issue đã sửa/run cũ nếu chúng giải thích vì sao phải thử lại hoặc có tác động cần khắc phục. Không cần chép mọi log vào biên bản; liên kết trực tiếp tới nguồn có phiên bản đủ để kiểm tra, với quyền truy cập phù hợp. Nếu link bị thay bằng “latest”, khả năng diễn giải run cũ có thể mất.

### 6.3. Đoạn quyết định mẫu cho ví dụ P-APP

> **Dự thảo quyết định giả lập tại D0:** Chấp nhận có điều kiện kết quả UAT của bước tiếp nhận/định tuyến và báo cáo theo phạm vi nhóm A, kênh đã thử, B2/C2 nêu trong hồ sơ. Quy tắc tiền → chứng từ → cấp không thay đổi. Ghi nhận E-01/E-02/E-03 đã có bằng chứng mô phỏng kiểm chứng lại trong phạm vi; E-04 còn Open. Điều kiện C-01/C-02 phải có bằng chứng được xác nhận trước khi áp dụng phạm vi phụ thuộc; C-03/C-04/C-05 quản lý phần xử lý sau và hiệu lực trong thời gian tạm. Phần ngoài phạm vi, phụ thuộc/kênh chưa được chứng minh và chi tiền không được suy là đã chấp nhận. Việc cho áp dụng chỉ nằm trong quyết định này nếu người có quyền đã giao rõ; nếu chưa có thì biên bản ghi kết luận UAT và điều kiện, không tự nhận có quyền triển khai.

Đoạn mẫu phải đi cùng trạng thái từng điều kiện tại D0, nơi chứa evidence và người quyết định thật khi áp dụng. Không viết “đã chấp nhận” cho một dự thảo chưa có quyết định. Nếu C-01 còn Pending, không dùng câu chấp nhận có điều kiện để bắt đầu phần việc chưa đủ điều kiện trước.

Một lựa chọn khác có thể là chưa chấp nhận/phải thử bổ sung, hoặc chấp nhận phần thật sự tách được. Biên bản nên ghi lý do phương án được chọn và phần bị loại. Không có nghĩa vụ luôn phải tìm cách chấp nhận có điều kiện nếu dữ kiện không ủng hộ.

### 6.4. Xác nhận, hiệu lực và việc tiếp theo

```text
Người xác nhận kết quả thử/phạm vi và nguồn quyền:
Người nhận sửa lỗi, biện pháp tạm và người thay thế:
Người có quyền ra quyết định, quyết định/phạm vi cụ thể:
Thời điểm hiệu lực nghiệp vụ và điều kiện trước:
Bảng điều kiện: owner, mốc, tiêu chí, evidence, người xác nhận, trạng thái:
Hành động khi quá hạn/kiểm soát tạm lỗi hoặc phát hiện mới:
Phần tồn cần bàn giao, hồ sơ đang mở và lịch sử phải giữ:
Quan hệ với quyền triển khai/sử dụng đã có:
Lịch sử cập nhật/phụ lục, bản trước và lý do thay đổi:
```

Không mô tả chữ ký như bảo đảm mọi lỗi sẽ biến mất hoặc như quy định pháp lý phổ quát. Hình thức xác nhận theo cơ chế tổ chức/hợp đồng được áp dụng, không phải một hình thức bắt buộc duy nhất do bài đặt ra. Điều quan trọng cho học tập là người quyết định đúng trách nhiệm và hiểu phạm vi/bằng chứng/điều kiện.

## 7. Theo dõi lỗi và đóng điều kiện sau chấp nhận

### 7.1. Issue, điều kiện và biện pháp tạm có vòng đời riêng

Ví dụ đề xuất: E-04 vẫn Open khi biện pháp tạm đã được xác nhận hoạt động; C-01 có thể Met, C-03 Pending và C-04 Active. Khi sửa xong mã, E-04 chờ kiểm chứng; chưa tự Closed. C-03 chỉ Met khi đủ tiêu chí/bằng chứng và xác nhận theo cơ chế giao.

Sau khi đường tự động đạt, vẫn cần biết kỳ báo cáo đang mở và thời điểm bàn giao để không bỏ hoặc gửi hai bản ngoài hợp đồng. Không kết thúc biện pháp tạm chỉ vì ticket ghi Resolved. Người nhận phải biết từ kỳ nào dùng cơ chế nào và cách tra các bản/lịch sử.

### 7.2. Kiểm chứng lại theo phần ảnh hưởng

Ghi bản sửa, các cấu hình/phụ thuộc đổi, ca để lọt và nhóm liên quan. Với E-04, kiểm tra không chỉ lịch chạy mà cả đúng nguồn/mốc/định nghĩa, đúng người nhận, quyền và trạng thái kết quả; không lấy “đã gọi API” thay bằng chứng bản được cung cấp theo hợp đồng.

Với E-01, chạy đúng biên 20000000/FULL cùng phần dưới/trên và điều kiện trước bị ảnh hưởng. Với E-03, phải quan sát tác vụ thực theo ý định khi retry/mất phản hồi hoặc đồng thời liên quan. Sửa nút hoặc response chưa đủ. Chọn độ rộng theo thay đổi/lỗi/bất định còn lại, không lặp mọi kiểm tra không liên quan chỉ để tăng số run.

Nếu expected từng sai, sửa theo nguồn và giữ run cũ. Nếu hành vi thật thay đổi theo nhu cầu mới, cần nguồn/quyết định/phân tích ảnh hưởng, không ghi mọi thay đổi là bug fix để né kiểm tra. Nếu chưa chạy được do môi trường, điều kiện chưa được chứng minh dù người sửa đã báo xong.

### 7.3. Quá hạn hoặc phát hiện mới

Đến mốc mà chưa đạt, ghi sự thật và lý do/ảnh hưởng hiện biết, tình trạng biện pháp tạm, phương án và người nhận. Không tự gia hạn bằng cách đổi ngày hoặc đóng issue chuyển backlog mà không ghi quyết định. Mức hạn chế/tạm dừng/tiếp tục phải theo quyền và tiêu chí đã chốt, không mặc định một hành động duy nhất cho mọi tổ chức.

Nếu E-04 còn lỗi nhưng biện pháp tạm vẫn hoạt động, có thể cần người có quyền xem lại phạm vi/mốc với bằng chứng. Nếu biện pháp tạm thất bại và mất khả năng quan sát được coi điều kiện bắt buộc, quyết định cũ không tự còn đủ cơ sở cho phần phụ thuộc. Nêu rõ hành động kích hoạt và xử lý hồ sơ đang mở, không đẩy người dùng vào tình trạng không có ai nhận.

Phát hiện mới sai cấp, sai quyền hoặc tác động trùng phải được xử lý theo mức ảnh hưởng/phạm vi, không che bằng biên bản đã ký. Giữ quyết định cũ, thêm issue/bằng chứng và bản quyết định/phụ lục mới nếu cần. Sửa phần mềm không tự khắc phục mọi dữ liệu, tác vụ, tiền hoặc thông báo đã tạo; đối soát và hành động trong quyền cần kết quả riêng.

## 8. Báo phép đo và dữ liệu thiếu trong biên bản

### 8.1. Chờ, cấp lần đầu và kết quả chưa biết

Nguồn bài yêu cầu đo chờ/sai cấp nhưng chưa chốt mọi mốc/mẫu số. Các định nghĩa sau là **đề xuất cần xác nhận**:

```text
Chờ tại cấp đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi mở = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
Sai cấp lần đầu = phiếu đủ điều kiện định tuyến sai ngay lần đầu
                 / phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền/chứng từ đạt và tác vụ được ghi; bắt đầu xử lý khác duyệt xong. Chờ tiếp nhận/xác minh/bổ sung có thể cần chỉ số riêng. API trả nhanh hoặc người dùng thấy thành công chưa tự là mốc hàng đợi hoặc bằng chứng chờ giảm.

Bộ thời gian **giả lập độc lập với gói P-APP**: W1 vào 08:00, bắt đầu 08:30 → chờ đã kết thúc 30 phút. W2 vào 08:10, xác nhận còn chờ lúc 11:00 → tuổi mở 170 phút, chưa có chờ đã kết thúc. W3 thiếu mốc bắt đầu và chưa rõ trạng thái → chưa biết, không tự là mở hoặc 0.

Không trộn tuổi mở với chờ đã kết thúc trong cùng trung bình. Nếu chỉ có W1 đủ để tính trung bình chờ đã kết thúc, phải nói 30 phút trên một ca, W2 mở/W3 chưa biết, không gọi trung bình của cả ba. Nguồn mốc, khóa tác vụ/lần, đơn vị và múi giờ phải đủ nhất quán để tính.

Tập **giả lập độc lập khác** có 20 phiếu đủ điều kiện, 18 đủ log cấp lần đầu gồm 17 đúng/1 sai; 2 chưa xác nhận cấp thực. Tỷ lệ sai quan sát 1/18 ≈ 5.56%, bao phủ 18/20 = 90%, tỷ lệ toàn 20 chưa xác định. Không dùng 1/20 như hai ca thiếu log đều đúng; 90% không phải ngưỡng chấp nhận đã cho. Mẫu số 0 không tự là 0% lỗi.

Sửa cấp sau không xóa sai đầu. Đổi dữ kiện hợp lệ cần giữ bản/lịch sử để phân biệt với lỗi. Phiếu tiền sai/MISSING vẫn tạo cấp là vi phạm điều kiện tiếp nhận riêng dù ngoài mẫu số đủ điều kiện của định nghĩa đề xuất; không để ngoài mẫu số rồi bỏ qua.

### 8.2. Chấp nhận báo cáo phải nói đúng phần biết

Có thể xác nhận phép tính đúng trên tập quan sát và cơ chế báo phần thiếu, nhưng chưa được viết toàn tập đã đạt hoặc đã giảm chờ nếu chưa có dữ liệu. Thiếu dữ liệu lịch sử có thể dẫn tới giới hạn so sánh, không tự được lấp bằng mốc/cấp mong muốn.

Nếu báo cáo cũ đo gửi tới duyệt xong còn báo cáo mới đo hàng đợi tới bắt đầu, lưu phiên bản định nghĩa. Tính lại lịch sử từ nguồn đáng tin khi có thể; nếu không thì nêu giới hạn, không so như cùng chỉ số. Muốn kết luận giá trị sau thay đổi cần dữ liệu/cách so sánh phù hợp, cùng định nghĩa và xem cơ cấu/lưu lượng/người xử lý cùng điều kiện vận hành.

Trong biên bản, phân biệt “chưa có dữ liệu để đánh giá hiệu quả dài hạn” với “chưa biết hệ thống có tuân thủ điều kiện bắt buộc không”. Trường hợp sau có thể là khoảng trống trước dùng cần giải quyết, không chỉ một việc theo dõi giá trị sau. Phần thiếu bằng chứng ảnh hưởng quyết định phải được nêu rõ cho người có trách nhiệm.

## 9. Cách ghi nhận trong các ca độc lập của module

### 9.1. Hoàn tiền: không chấp nhận tác động lặp bằng một cam kết sửa sau

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng 500000, còn 400000; replay không tạo khoản thứ ba.

Nếu actual thử có thêm khoản 200000, không viết “chấp nhận có điều kiện vì chỉ một ca lỗi”. Phần hoàn có replay tạo tác động sai chưa đạt chuẩn; cần sửa/kiểm chứng hoặc chưa dùng phần đó theo phương án kiểm soát thực sự có căn cứ. Một hướng dẫn người dùng đừng gửi lại không kiểm soát mọi retry/tới muộn và chưa chứng minh không hoàn trùng.

Biên bản phải nối ý định, nội dung/lần gọi, giao dịch nguồn/trạng thái và số dư; ba receipts có thể chỉ hai ý định/tác động. Cùng tiền không tự là trùng và cùng mã khác nội dung cần hợp đồng. Nếu nguồn đã hoàn mà cục bộ thiếu kết quả, giữ chưa biết/tra theo định danh, không mặc định chưa hoàn để tạo mã mới. Màn hình hoặc response giống nhau chưa đủ chứng minh tác động tiền. Bài không hoàn tiền thật.

### 9.2. Fit-Gap: hai CRM và giới hạn bằng chứng

Ca Fit-Gap so sánh **hai phương án CRM**, tên giả lập CRM-A/CRM-B. Một thử nghiệm một phần hoặc prototype do nhóm dựng chưa là nghiệm thu toàn sản phẩm. Ghi đúng yêu cầu/tiêu chí, phiên bản/cấu hình, phần fit/gap/chưa chứng minh và dữ kiện cần thêm cho cả hai theo cùng chuẩn.

Không đổi nhu cầu để phù hợp phương án ưa thích rồi dùng biên bản “chấp nhận có điều kiện” che khoảng trống. Nếu yêu cầu/phạm vi thay đổi thật, cần nguồn/quyết định và tác động tới cả hai phương án. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. Quyết định lựa chọn khác kết quả UAT một bản giải pháp sau này.

### 9.3. Nhà cung cấp: ba hồ sơ riêng, điều kiện trước chấm

Có **ba hồ sơ độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Không cho NCC-2 vào chấm rồi gọi là chấp nhận có điều kiện vì cam kết bổ sung; giá/điểm không bù điều kiện chưa chứng minh. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Nếu cơ chế cho phép bổ sung/xét lại, giữ bằng chứng/kết luận/phiên bản từng lần; không sửa quá khứ thành đã đủ từ đầu hoặc nói NCC-2 không thể đáp ứng mãi mãi. Không mang điểm/hồ sơ CRM sang ca này.

### 9.4. API giao hàng: phân biệt nhận, xử lý và tác động

Đối soát theo mã vận đơn và mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự E1→E2→E3 cho WB001; đích nhận E1,E3,E3,E2. Có bốn receipts, ba cặp khóa duy nhất; E3 trùng, E2 muộn. Cuối chuỗi E2 đã có. Không suy thứ tự chỉ từ tên mã hoặc mạng nhận.

Biên bản cần kết quả giữ lịch sử, chống tác động lặp và xử lý trạng thái theo hợp đồng. Không để E2 cũ làm lùi chỉ vì tới sau E3. Đã thấy khóa chưa tự là đã xử lý xong; bản trùng phải nối trạng thái cùng sự kiện để tra/tiếp tục khi cần. Cùng khóa khác nội dung cần giải quyết xung đột theo nguồn.

Chưa thấy ngay sau E3 chưa đủ gọi E2 thất lạc: cần tập kỳ vọng, thời hạn và đối soát hai bên. eventId rỗng trong một bản nhận là lỗi định danh riêng. API 2xx không thay bằng chứng nghiệp vụ; nếu một phần tác động/thông báo thuộc hợp đồng còn chưa rõ, ghi giới hạn/điều kiện phù hợp thay vì tuyên bố toàn giao dịch xong. Bài không tự thêm quy tắc thông báo cụ thể khi nguồn hiện tại chưa cho.

## 10. Bài tập thực hành

Các bài dùng dữ liệu giả lập. Chỉ soạn hồ sơ/đề xuất, không ký, gửi biên bản, triển khai hoặc thực hiện giao dịch thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Từ kết quả ca tới kết luận UAT

Một gói có 10 ca: 7 đạt, 1 không khớp, 1 chưa chạy và 1 bị chặn. Ca không khớp là 20000000/FULL vào trưởng bộ phận. Ca bị chặn chưa có tài khoản thử quyền từ chối. Người soạn muốn ghi “đạt 87.5%, chấp nhận toàn bộ và sửa các lỗi nhỏ sau”.

Hãy sửa đoạn tổng hợp: nêu tập đếm, phạm vi chưa có bằng chứng, tác động của ca sai ngưỡng và dữ kiện cần trước quyết định. Có thể lấy tỷ lệ 7/8 trên ca đã có kết quả để gọi toàn bộ sẵn sàng không? Ca bị chặn có bằng ca quyền từ chối đã đạt không?

### Bài 2. Viết biên bản cụ thể

Dùng ví dụ P-APP ở phần 5: dữ kiện mô phỏng B2/C2 đã kiểm chứng lại các nhóm E-01/E-02/E-03 trong phạm vi; E-04 tự gửi báo cáo vẫn lỗi, view/xuất thao tác đã so dữ liệu; chưa diễn tập trọn vòng cung cấp tạm tới người nhận.

Soạn bản dự thảo gồm phạm vi/ngoài phạm vi, bản/nguồn, kết quả và giới hạn, issue, đề xuất quyết định, điều kiện trước/sau và trách nhiệm. Ghi rõ chưa phải biên bản đã ký. Không tự thêm quyền triển khai. Với C-01 còn Pending, phạm vi phụ thuộc vào báo cáo tạm đã được bắt đầu chưa?

### Bài 3. Viết điều kiện đóng được

Một câu đang ghi: “Đội dự án sửa báo cáo sớm; người dùng theo dõi thủ công; sau đó đóng lỗi”.

Viết lại thành các điều kiện có điểm áp dụng, chủ thể cụ thể/nguồn quyền, mốc đề xuất, tiêu chí và bằng chứng, người xác nhận, hiệu lực và hành động nếu không đạt. Tách lỗi Open, biện pháp tạm Active và điều kiện Met/Pending. Nêu cách kiểm chứng dữ liệu/mốc/người nhận chứ không chỉ lịch chạy.

### Bài 4. Quá hạn và bản sửa

Biến thể giả lập: tới D+5, E-04 chưa sửa xong; một kỳ báo cáo tạm không được cung cấp vì người chính vắng và người thay thế chưa nhận việc. Đội sửa báo code đã xong trên B3 nhưng chưa có run. Một người muốn đóng C-03 và đổi mốc C-04 để hồ sơ không quá hạn.

Nêu điều phải ghi, điều chưa thể kết luận và phương án cần người đúng trách nhiệm xem xét. Biên bản D0 có bị xóa không? Khi B3 sẵn sàng, cần kiểm chứng gì trước đóng và kết thúc cách làm tạm? Có cần hỏi lại cho mọi việc đã được giao nếu điều kiện xác nhận trong quyền đã đủ không?

### Bài 5. Phép đo và bằng chứng thiếu

W1 vào hàng đợi 08:00, bắt đầu 08:30; W2 vào 08:10, xác nhận chờ lúc 11:00; W3 thiếu mốc bắt đầu và chưa rõ trạng thái. Tập riêng có 20 phiếu đủ điều kiện, 18 đủ log cấp đầu gồm 17 đúng/1 sai; hai phiếu chưa biết cấp thực.

Tính được đại lượng nào, tỷ lệ nào và giới hạn toàn tập? Biên bản có được ghi chờ cả ba bằng trung bình 30 phút, sai cấp 1/20 hoặc đã chứng minh giảm chờ không? Nếu cấp sau sửa, có xóa sai đầu không? Phân biệt thiếu dữ liệu đánh giá giá trị dài hạn với thiếu bằng chứng tuân thủ điều kiện bắt buộc trước dùng.

### Bài 6. Bốn ca độc lập

**a. Phiếu/hoàn tiền.** Với phiếu, tiền 0/MISSING; tiền hợp lệ/MISSING; 19999999/FULL; 20000000/FULL có expected gì? Với đơn hàng 900000, hai ý định hoàn 300000/200000, yêu cầu thứ hai trùng, tổng/còn lại đúng là gì? Có để luồng hoàn trùng tiếp tục bằng cam kết sửa sau không?

**b. Fit-Gap.** Hai CRM-A/CRM-B, mới thử một phần bằng prototype/mock, chưa đủ dữ liệu đáp ứng/chi phí. Có được chấp nhận toàn bộ hoặc chọn thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM: NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh điều kiện bắt buộc. Có cho NCC-2 vào chấm “có điều kiện” không? Chưa có điểm/trọng số có xếp hạng hai bên còn lại không?

**d. API.** Nguồn xác nhận E1→E2→E3 cho WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất và phân loại trùng/muộn/thiếu cuối. Nêu bằng chứng trước khi gọi thất lạc và vì sao 2xx không tự hoàn tất nghiệp vụ.

## 11. Gợi ý tự đối chiếu

Các gợi ý là expected của bài giả lập, không là actual hoặc quyết định thật. Bản soạn khác vẫn phù hợp nếu giữ nguồn, quyền, phạm vi và điều kiện có thể kiểm tra.

### 11.1. Đối chiếu Bài 1

Báo 7 đạt/1 không khớp/1 chưa chạy/1 bị chặn trên 10. 7/8 là tỷ lệ trên các ca đã có kết quả nếu định nghĩa như vậy; không thay độ bao phủ toàn phạm vi. Ca quyền bị chặn chưa chứng minh từ chối đúng. Ca 20 triệu/FULL vào trưởng bộ phận vi phạm nguồn giám đốc, không gọi nhỏ chỉ vì số ca ít.

Cần sửa/kiểm chứng đúng phần ngưỡng và liên quan, giải quyết ca chưa thử/quyền theo tác động, biết nguồn/bản/phạm vi và phương án. Chưa có căn cứ chấp nhận toàn bộ. Có thể đề xuất chưa chấp nhận phần bị ảnh hưởng hoặc phân phạm vi thật sự tách được với kiểm soát/bằng chứng; không dùng tỷ lệ PASS để cho phép duyệt sai.

### 11.2. Đối chiếu Bài 2

Bản dự thảo cần ghi P-APP, nhóm A/kênh đã thử/B2/C2, bước tiếp nhận/định tuyến và báo cáo; chi tiền/kênh/phụ thuộc chưa chứng minh ở ngoài phạm vi. Liên kết nguồn/ca/run/evidence mô phỏng, E-01/E-02/E-03 đã kiểm chứng lại đúng giới hạn, E-04 còn Open. Không biến ID mẫu thành evidence thật hoặc ghi đã ký.

Có thể đề xuất chấp nhận có điều kiện như phần 6 nếu người có trách nhiệm/quyền và bằng chứng hỗ trợ. C-01/C-02 trước dùng phải Met theo tiêu chí; C-03/C-04/C-05 quản lý việc sau/hiệu lực. Khi C-01 chưa có vòng diễn tập tới người nhận, phạm vi phụ thuộc vào cách cung cấp tạm chưa đủ điều kiện bắt đầu. Không tự suy chữ ký UAT là quyền triển khai nếu chưa được giao, cũng không xin lại bước đã có quyền và đủ điều kiện xác nhận.

### 11.3. Đối chiếu Bài 3

Tách ít nhất: xác nhận khả năng cung cấp tạm trước dùng; thực hiện theo từng kỳ trong thời gian tạm; sửa/tái kiểm chứng tự gửi trước mốc đề xuất; xem lại khi quá hạn/biện pháp tạm lỗi. Mỗi điều kiện có owner chính/người thay thế, người nhận/xác nhận, mốc và evidence.

Tiêu chí cần dữ liệu đúng nguồn/định nghĩa/mốc, phần thiếu báo rõ, quyền/phạm vi và nơi nhận, không chỉ “job chạy”. Lỗi E-04 có thể vẫn Open trong khi C-01 Met và biện pháp tạm Active; sửa code chưa tự làm C-03 Met. D+5 là đề xuất cần thống nhất, không tự là SLA sẵn có.

Nếu không tìm được chủ thể nhận hoặc không kiểm chứng khả năng tạm, ghi chưa sẵn sàng ở phần tương ứng. Một kế hoạch chưa được thực hiện không phải bằng chứng kiểm soát đã hoạt động.

### 11.4. Đối chiếu Bài 4

Ghi quá hạn và kỳ báo cáo thiếu, trạng thái người thay thế chưa nhận, phạm vi tác động/giới hạn và việc tiếp theo. Không đóng C-03 chỉ vì B3 code đã xong, không đổi mốc để xóa dấu vết. Giữ D0 và bổ sung issue/bản quyết định hoặc phụ lục theo cơ chế.

Người có quyền cần xem lại hiệu lực/phạm vi với bằng chứng: tiếp tục chỉ khi có căn cứ/điều kiện cho phép, khôi phục kiểm soát, thu hẹp/tạm dừng phần phụ thuộc hoặc phương án phù hợp. Không tự quy định một đáp án vận hành duy nhất khi chưa có cơ chế tổ chức; không bỏ qua kiểm soát bắt buộc đã thất bại.

B3 cần định danh và run tự gửi đúng dữ liệu/mốc/định nghĩa/người nhận/quyền, phần ảnh hưởng và ca lỗi cũ. Khi đạt, chuyển kỳ/cơ chế rõ để không bỏ hoặc cung cấp trùng trái hợp đồng; giữ lịch sử. Việc đã được giao, đủ điều kiện và có xác nhận theo quyền thì tiếp tục, không tạo cổng xin lại cho mọi cập nhật trạng thái.

### 11.5. Đối chiếu Bài 5

W1 chờ đã kết thúc 30 phút; W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc; W3 chưa biết, không gán mở/0. Nếu trung bình phần đủ mốc chỉ có W1 thì báo 30 phút trên một ca, không trên cả ba.

Sai cấp quan sát 1/18 × 100% ≈ 5.56%; bao phủ 18/20 = 90%; toàn 20 chưa biết. Không gán ca thiếu log theo expected. Sửa sau không xóa sai đầu; dữ kiện đổi hợp lệ cần lịch sử. Những số này không là ngưỡng chấp nhận hay chứng minh hiệu quả đã đạt.

Thiếu dữ liệu dài hạn có thể giới hạn đánh giá giá trị nhưng không nhất thiết là lỗi thực thi. Thiếu bằng chứng rằng tiền/chứng từ/cấp/quyền hoặc tác động không lặp đã đúng lại có thể ảnh hưởng điều kiện trước dùng. Biên bản phải tách hai câu hỏi, không gộp vào “theo dõi sau”.

### 11.6. Đối chiếu Bài 6

**a.** Phiếu tiền 0/MISSING xử lý tiền sai trước, chưa cấp; tiền hợp lệ/MISSING trả bổ sung trước cấp; 19999999/FULL trưởng bộ phận; 20000000/FULL giám đốc. Hoàn tiền đúng 500000/còn 400000 khi hai khoản đã xác nhận; replay không thêm khoản thứ ba. Không để phần replay hoàn trùng tiếp tục chỉ vì có cam kết sửa; cần sửa/kiểm chứng hoặc chưa dùng phần lỗi theo phương án có căn cứ. Màn hình/response chưa thay tác động nguồn, không hoàn thật trong bài.

**b.** Hai CRM vẫn là hai phương án độc lập với nhà cung cấp. Prototype/mock và phần đã thử chỉ hỗ trợ đúng phạm vi, chưa chấp nhận toàn sản phẩm hoặc chọn thắng khi thiếu đáp ứng/chi phí. Giữ gap/chưa rõ và cùng chuẩn cho hai bên, không đổi nhu cầu theo bên ưa thích.

**c.** NCC-2 chưa chứng minh đủ phải loại trước chấm ở lần xét này, không đưa vào chấm “có điều kiện” hoặc lấy giá/điểm bù. Chỉ NCC-1/NCC-3 vào chấm; chưa điểm/trọng số thì chưa xếp hạng. Bổ sung/xét lại nếu được phép là lần có nguồn/phiên bản/lịch sử, không sửa quá khứ.

**d.** Bốn receipts, ba cặp khóa duy nhất, E3 trùng/E2 muộn; cuối chuỗi E2 đã có. Chưa thấy ngay sau E3 chưa đủ gọi mất, cần tập kỳ vọng, hạn và đối soát hai bên. 2xx chỉ nói mức phản hồi theo hợp đồng, chưa tự chứng minh chuỗi/trạng thái/tác động xong. Không suy thứ tự từ mạng/mã, không làm lùi bởi E2 cũ hoặc bỏ xử lý chưa xong chỉ vì đã thấy khóa.

## 12. Những lỗi thường gặp khi ghi chấp nhận có điều kiện

| Lỗi | Cách sửa trong hồ sơ |
|---|---|
| “Sửa sau” không owner/mốc/tiêu chí | ghi điều kiện đóng được, bằng chứng/người xác nhận và hành động quá hạn |
| Đã sửa code là đã kiểm chứng | liên kết run trên bản phù hợp và actual đúng nguồn |
| UAT ký là quyền triển khai toàn bộ | ghi rõ quyết định/quyền/phạm vi và điều kiện sử dụng đã có |
| Pending điều kiện trước nhưng bắt đầu phần phụ thuộc | giải quyết/ xác nhận điều kiện hoặc chọn phương án đúng quyền trước bước đó |
| Tỷ lệ PASS cao bù lỗi sai cấp/hoàn trùng | giữ tiêu chí bắt buộc, sửa/thử lại hoặc chưa dùng phần lỗi có căn cứ |
| Đổi expected cho hợp actual | quay về nguồn, giữ run cũ, sửa chuẩn và thực thi liên quan |
| Biện pháp tạm chỉ là nhắc người dùng | kiểm chứng khả năng, người nhận/người thay thế, nguồn và kết quả |
| Lỗi Open bị xóa khi rủi ro được chấp nhận | giữ trạng thái issue, quyết định và biện pháp tạm riêng |
| Chuyển backlog/đổi ngày để xóa quá hạn | giữ lịch sử và quyết định xem lại theo quyền |
| Dữ liệu thiếu điền 0/đúng theo expected | báo phần quan sát/bao phủ/chưa biết, không bịa actual |
| API/đã gọi thông báo là giao dịch xong | kiểm chứng nơi tạo tác động và mức kết quả hợp đồng |
| Bản mới nhất thay toàn bộ bằng chứng cũ | giữ phiên bản/run/effectivity và phần cần thử lại |
| Kết thúc cách làm tạm ngay khi ticket Resolved | kiểm chứng đường mới và bàn giao theo kỳ/trách nhiệm rõ |
| Biên bản đã ký che phát hiện mới | thêm issue/evidence, xem lại phạm vi/điều kiện, giữ quyết định cũ |
| Rollback mã được coi thu hồi mọi tác động | đối soát/khắc phục trong quyền theo trạng thái thật |

Một biên bản có thể dùng để ra quyết định phải cho thấy điều gì đã được chứng minh, điều gì còn mở, ai nhận từng việc và quyết định có hiệu lực trong giới hạn nào. Điều kiện rõ giúp giữ việc xử lý liên tục; nó không thay thế bằng chứng hoặc làm mất các quy tắc bắt buộc của nghiệp vụ.
