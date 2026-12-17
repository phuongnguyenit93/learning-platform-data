# Khoản treo qua nhiều ngày và người chịu trách nhiệm giải quyết

Khoản treo là số tiền hoặc chênh lệch đã phát sinh nhưng chưa thể phân bổ, quyết toán hoặc giải thích đầy đủ theo chứng từ và trạng thái giao dịch. Khoản treo có thể nằm trong tài khoản clearing, suspense, phải thu/phải trả hoặc danh sách break đối soát. Một khoản tồn qua nhiều ngày cần được theo dõi xuyên suốt bằng mã hồ sơ, tuổi tồn, nguyên nhân, bằng chứng, hành động tiếp theo và một người chịu trách nhiệm đến khi đóng.

Không phải mọi giao dịch chưa hoàn tất đều là khoản treo kế toán. Một lệnh chờ phê duyệt có thể chưa phát sinh bút toán; một khoản hold làm giảm số dư khả dụng nhưng chưa làm thay đổi sổ cái; một khoản đã ghi Nợ khách hàng nhưng chưa được clearing xác nhận có thể tạo số dư phải trả thanh toán; một khoản tiền đến chưa rõ người nhận có thể tạo nghĩa vụ chưa phân bổ. Phân loại sai sẽ dẫn đến ghi nhận sai tài sản/nợ phải trả, ghi Nợ hoặc Có trùng, hoàn tiền không có căn cứ và mất dấu trách nhiệm.

Bài học tập trung vào việc quản lý khoản treo nhiều ngày trong nghiệp vụ ngân hàng: phân loại theo bản chất, tính tuổi tồn, giao owner, chuyển cấp, thu thập bằng chứng, xử lý bút toán và đóng hồ sơ. Các ví dụ dùng tên tài khoản nghiệp vụ; định khoản thực tế phải tuân theo hệ thống tài khoản và chính sách kế toán của ngân hàng.

## 1. Phân biệt khoản treo, pending và break đối soát

Ba khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ | Tác động |
|---|---|---|---|
| Pending transaction | Giao dịch đang ở một bước xử lý, chưa có kết quả cuối | Lệnh chuyển đã ghi Nợ nhưng clearing chưa phản hồi | Có thể đã phát sinh bút toán hoặc khoản giữ; phải theo dõi trạng thái |
| Suspense/clearing balance | Số dư kế toán tạm theo dõi khoản chưa phân loại hoặc nghĩa vụ thanh toán chưa hoàn tất | Tiền đến chưa xác định người nhận; khoản phải trả clearing | Có số dư Nợ/Có theo bản chất, phải có căn cứ và đối soát |
| Reconciliation break | Chênh lệch giữa hai nguồn/sổ cần giải thích | Subledger 500 triệu, GL 498 triệu | Bản thân break chưa phải một bút toán; cần tìm nguyên nhân trước khi điều chỉnh |

Một giao dịch pending có thể tạo số dư clearing và đồng thời xuất hiện trong danh sách break nếu đối tác hoặc sổ cái chưa khớp. Một break cũng có thể không liên quan đến khoản treo tiền, ví dụ sai mapping tài khoản hoặc lệch ngày chốt.

### 1.1. Không dùng “treo” như một trạng thái chung

Mỗi khoản phải được mô tả cụ thể:

- Tiền đã thực sự vào/ra khỏi ngân hàng chưa?
- Tài khoản khách hàng đã ghi Nợ/Có chưa?
- Tài khoản clearing/nostro đã ghi nhận chưa?
- Ngân hàng đối tác đã xác nhận chưa?
- Sổ chi tiết và GL đã ghi nhận ở cả hai lớp chưa?
- Số dư khả dụng có bị ảnh hưởng không?
- Khoản tiền thuộc nghĩa vụ phải trả, quyền phải thu hay chỉ là chênh lệch dữ liệu?

Nếu chưa trả lời được, hồ sơ phải ghi rõ dữ kiện còn thiếu và trạng thái nào đang được xác minh. Không tự chọn một tài khoản suspense chỉ để đưa giao dịch ra khỏi hàng đợi.

## 2. Các nhóm khoản treo thường gặp

### 2.1. Đã ghi Nợ khách hàng, chưa quyết toán ra ngoài

Ngân hàng đã giảm nghĩa vụ tiền gửi khách hàng và ghi nhận khoản phải trả thanh toán, nhưng tiền chưa được quyết toán qua clearing.

Ví dụ lệnh chuyển 50 triệu VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 50.000.000 |

Khoản phải trả 50 triệu tiếp tục tồn tại cho đến khi thanh toán hoặc có kết quả thất bại/hoàn hợp lệ. Mở ngày mới không tạo thêm bút toán ghi Nợ khách hàng.

### 2.2. Tiền đã nhận, chưa xác định người thụ hưởng

Ngân hàng nhận tiền vào tài khoản dự trữ/nostro nhưng thông tin người nhận, tài khoản hoặc tham chiếu không khớp. Theo chính sách, ngân hàng có thể ghi nhận tài sản tiền và một khoản phải trả chưa phân bổ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/dự trữ tại ngân hàng trung ương | 25.000.000 | |
| Phải trả tiền nhận chưa xác định | | 25.000.000 |

Chỉ khi xác minh đúng người nhận mới phân bổ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả tiền nhận chưa xác định | 25.000.000 | |
| Tiền gửi khách hàng được xác định | | 25.000.000 |

Không ghi Có tài khoản khách hàng chỉ vì tên gần giống hoặc số tiền trùng với hóa đơn.

### 2.3. Đã ghi Nợ/ghi Có ở một lớp sổ nhưng thiếu lớp còn lại

Ví dụ sổ chi tiết khách hàng đã giảm 10 triệu nhưng batch GL bị từ chối; hoặc GL đã ghi bút toán nhưng sổ chi tiết chưa cập nhật. Đây là break giữa các lớp sổ. Cần xác định batch, mã giao dịch, trạng thái ghi sổ và nguồn phát sinh trước khi chạy lại hoặc điều chỉnh.

Không dùng bút toán thủ công vào tài khoản kiểm soát để che chênh lệch mà không xử lý sổ chi tiết hoặc nguyên nhân batch.

### 2.4. Chênh lệch sao kê ngân hàng đối tác

Sao kê nostro/clearing có một dòng Nợ/Có không ghép được với giao dịch nội bộ, hoặc giao dịch nội bộ chưa xuất hiện trên sao kê. Có thể do:

- Khác ngày giá trị/ngày hạch toán.
- Phí bị trừ riêng hoặc gộp.
- Mã tham chiếu bị thay đổi/cắt ngắn.
- Giao dịch bị từ chối, hoàn hoặc sửa đổi.
- Đối tác ghi nhận theo lô hoặc thời điểm khác.
- Bút toán nội bộ bị thiếu/trùng.

Chênh lệch phải được tra cứu với đối tác theo mã tham chiếu và bằng chứng; không tự điều chỉnh theo số tiền tổng hợp.

### 2.5. Khoản thu phí, lãi hoặc ngoại tệ chưa phân bổ

Phí nhận được, khoản lãi điều chỉnh hoặc chênh lệch FX có thể chưa xác định đúng sản phẩm, khách hàng hoặc kỳ. Cần tách nguyên tệ, số quy đổi, tỷ giá, ngày đánh giá và bản chất khoản thu/chi. Không chuyển toàn bộ số dư treo thành thu nhập chỉ vì chưa xác định được đối tượng.

### 2.6. Giao dịch bị hoàn/đảo nhưng chưa khép đủ hai chân

Một lệnh có thể đã ghi Nợ khách hàng, sau đó bị ngân hàng nhận từ chối và hoàn tiền. Nếu tiền hoàn chưa về, khoản phải thu/clearing còn tồn. Nếu tiền đã về nhưng chưa ghi Có lại khách hàng, cần theo dõi khoản phải trả hoàn tiền. Chỉ đóng hồ sơ khi chân tiền và số dư khách hàng đã được xử lý khớp.

## 3. Hồ sơ quản lý một khoản treo

Mỗi khoản treo cần một hồ sơ (case) duy nhất để các bộ phận có thể tiếp tục xử lý mà không mất lịch sử. Hồ sơ tối thiểu gồm:

| Nhóm dữ liệu | Trường cần lưu |
|---|---|
| Nhận diện | Mã case, mã giao dịch gốc, mã yêu cầu/idempotency, mã batch, mã clearing |
| Phạm vi | Pháp nhân, đơn vị, sản phẩm, kênh, đồng tiền |
| Đối tượng | Tài khoản nguồn/đích, khách hàng, đối tác/ngân hàng nhận |
| Số tiền | Nguyên tệ, số tiền, phí, tỷ giá và số quy đổi nếu có |
| Thời gian | Thời điểm phát sinh, ngày nghiệp vụ, ngày hạch toán, ngày giá trị, thời điểm phát hiện |
| Trạng thái | Trạng thái giao dịch, trạng thái sổ chi tiết, GL, clearing và đối tác |
| Kế toán | Tài khoản Nợ/Có đã ghi, số dư suspense/clearing, bút toán liên quan |
| Phân loại | Loại break, nguyên nhân sơ bộ, mức độ ảnh hưởng, tuổi tồn |
| Trách nhiệm | Owner hiện tại, đơn vị phối hợp, người phê duyệt xử lý |
| Hành động | Việc cần làm, bên cần liên hệ, thời hạn, lần cập nhật tiếp theo |
| Bằng chứng | Sao kê, phản hồi đối tác, log giao dịch, chứng từ và kết quả xác minh |
| Kết quả | Nguyên nhân gốc, bút toán điều chỉnh/hoàn, xác nhận khách hàng/đối tác, người đóng |

Không dùng số tài khoản hoặc dữ liệu cá nhân đầy đủ trong báo cáo phổ biến nếu không cần thiết. Báo cáo vận hành có thể hiển thị mã định danh đã che theo chính sách bảo vệ dữ liệu.

### 3.1. Một mã giao dịch, một hồ sơ xuyên suốt

Nếu cùng một giao dịch được chuyển từ nhóm thanh toán sang nhóm đối soát rồi sang kế toán, cần giữ nguyên mã case và mã giao dịch gốc. Không tạo hồ sơ mới mỗi lần đổi bộ phận vì sẽ:

- Làm tuổi tồn bị reset.
- Chia nhỏ bằng chứng và lịch sử liên hệ.
- Có thể khiến hai nhóm cùng xử lý một giao dịch.
- Khó xác định ai chịu trách nhiệm cuối cùng.
- Tăng rủi ro ghi bút toán/hoàn tiền trùng.

Có thể tạo nhiệm vụ con cho từng bộ phận, nhưng case cha phải giữ trạng thái tổng, owner chịu trách nhiệm và mốc thời gian gốc.

### 3.2. Tách số tiền gốc và phần chênh lệch

Nếu giao dịch 100 triệu nhưng đối tác chỉ ghi nhận 99,9 triệu do phí 100.000 đồng, hồ sơ cần tách:

- Số tiền chỉ thị: 100.000.000 VND.
- Số tiền ghi Nợ tài khoản nguồn: theo sao kê thực tế.
- Số tiền người nhận nhận: 99.900.000 VND nếu xác nhận.
- Phí: 100.000 VND.
- Bên chịu phí và căn cứ biểu phí.

Không gộp phí vào khoản treo 100 triệu nếu phí đã được xác định và hạch toán đúng. Nếu chưa rõ phí bị trừ riêng hay số tiền bị thiếu, giữ break mở đến khi có bằng chứng.

## 4. Phân loại mức độ ưu tiên

Mức độ ưu tiên cần dựa trên rủi ro tài chính, tác động khách hàng, nghĩa vụ thanh toán và tuổi tồn, không chỉ dựa trên số tiền.

| Mức | Ví dụ | Cách quản lý |
|---|---|---|
| P1 – Khẩn cấp | Ghi Nợ trùng, nghi ngờ thất thoát, sai người nhận, số dư khách hàng sai diện rộng, giao dịch bị chặn có nguy cơ vi phạm nghĩa vụ | Owner nhận ngay, báo cấp quản lý và đơn vị liên quan, cập nhật liên tục đến khi kiểm soát được tác động |
| P2 – Cao | Giao dịch lớn chưa quyết toán, clearing vượt SLA, chênh lệch ảnh hưởng báo cáo/ngày đóng sổ | Ưu tiên trong ngày, có kế hoạch xử lý và mốc cập nhật cụ thể |
| P3 – Thông thường | Tiền đến chưa phân bổ, sai tham chiếu, lệch phí cần xác minh | Xử lý theo SLA chuẩn và theo dõi tuổi tồn |
| P4 – Thấp | Sai khác thông tin không ảnh hưởng số dư/quyết toán, chờ chứng từ bổ sung | Xử lý theo lịch, vẫn phải có owner và hạn đóng |

Mức ưu tiên có thể tăng khi khoản treo vượt tuổi SLA, khách hàng khiếu nại, có dấu hiệu gian lận, sắp đóng kỳ hoặc ảnh hưởng nhiều tài khoản. Một khoản tiền nhỏ nhưng có nguy cơ trả nhầm người có thể cần ưu tiên cao hơn khoản lớn có xác nhận đang chờ đúng lịch quyết toán.

## 5. Tính tuổi tồn qua nhiều ngày

Tuổi tồn là khoảng thời gian từ mốc phát sinh hoặc mốc bắt đầu SLA đến thời điểm hiện tại/chốt báo cáo. Phải quy định rõ dùng ngày lịch hay ngày làm việc và mốc bắt đầu tính.

### 5.1. Mốc bắt đầu tính tuổi

Tùy loại khoản treo:

- Lệnh thanh toán pending: từ thời điểm ngân hàng chấp nhận lệnh hoặc thời điểm bắt đầu SLA của kênh.
- Chênh lệch sao kê: từ thời điểm phát hiện sau lần đối soát đầu tiên có đủ dữ liệu.
- Tiền đến chưa phân bổ: từ ngày/giờ ngân hàng nhận tiền.
- Break subledger-GL: từ lần batch đáng lẽ phải ghi GL nhưng không hoàn tất.
- Khoản hoàn tiền: từ thời điểm có xác nhận hoàn hoặc thời điểm nghĩa vụ hoàn phát sinh theo quy tắc.

Không dùng thời điểm nhân viên tạo case làm mốc duy nhất nếu giao dịch đã tồn từ trước đó. Nếu case được tạo muộn, phải lưu cả thời điểm phát sinh và thời điểm ghi nhận hồ sơ.

### 5.2. Ngày lịch và ngày làm việc

Thanh toán nội địa, quốc tế, thẻ, ngoại tệ và clearing có lịch xử lý khác nhau. SLA phải chỉ rõ:

- Tính theo giờ liên tục hay giờ làm việc.
- Lịch nghỉ của ngân hàng gửi, ngân hàng nhận và hệ thống trung gian.
- Múi giờ dùng để tính ngày.
- Giờ cắt và ngày giá trị.
- Trường hợp dừng/tiếp tục đồng hồ SLA.

Không tự động dừng tuổi tồn chỉ vì đang chờ phản hồi. Nếu chính sách SLA cho phép tạm dừng, phải lưu lý do, thời điểm bắt đầu/kết thúc tạm dừng và bên đang giữ việc.

### 5.3. Không reset tuổi khi chuyển bộ phận hoặc phân loại lại

Ví dụ khoản clearing phát sinh ngày 15/12, ngày 16/12 chuyển từ nhóm thanh toán sang đối soát, ngày 18/12 chuyển sang kế toán. Tuổi tồn vẫn tính từ mốc 15/12 theo quy tắc ban đầu. Việc đổi owner, đổi nhóm hoặc đổi mã phân loại không tạo một khoản mới.

Nếu một giao dịch cũ được xác nhận đã đóng và sau đó phát sinh một giao dịch hoàn/điều chỉnh mới, hồ sơ mới phải liên kết với hồ sơ gốc nhưng có mốc phát sinh riêng. Không dùng cách này để làm mới tuổi cho cùng một khoản chênh lệch chưa xử lý.

### 5.4. Ví dụ tính tuổi tồn

Giả sử một khoản clearing phát sinh 15/12 lúc 10:00. Báo cáo chốt 18/12 lúc 10:00:

- Tuổi theo ngày lịch: 3 ngày.
- Nếu lịch làm việc có một ngày nghỉ xen giữa, tuổi theo ngày làm việc có thể là 2 ngày, tùy quy ước tính ngày đầu/cuối và lịch chính thức.
- Nếu SLA của kênh là 2 ngày làm việc, hồ sơ phải xác định đã đến hạn hay chưa theo đúng lịch và giờ cắt.

Báo cáo phải hiển thị cả thời điểm phát sinh, tuổi lịch, tuổi làm việc và trạng thái SLA để tránh tranh luận về cách tính.

## 6. Người chịu trách nhiệm giải quyết

Mỗi khoản treo phải có một owner chịu trách nhiệm đầu cuối. Nhiều đơn vị có thể tham gia, nhưng không để trạng thái “đang chờ bộ phận khác” mà không có người theo dõi.

### 6.1. Owner chính

Owner chính là người/nhóm được giao case và chịu trách nhiệm:

- Xác nhận loại break và mức độ ưu tiên.
- Lập kế hoạch xử lý và thời hạn.
- Thu thập bằng chứng từ hệ thống nội bộ/đối tác.
- Điều phối các bộ phận liên quan.
- Cập nhật khách hàng/đơn vị kinh doanh theo quy trình.
- Kiểm tra tác động số dư và bút toán.
- Đề xuất điều chỉnh/hoàn trả theo thẩm quyền.
- Xác nhận điều kiện đóng case.

Owner không nhất thiết là người có thể tự thực hiện mọi bút toán. Người xử lý và người phê duyệt bút toán có thể khác nhau theo maker-checker.

### 6.2. Vai trò phối hợp

| Vai trò/đơn vị | Trách nhiệm chính |
|---|---|
| Vận hành thanh toán | Tra cứu trạng thái lệnh, clearing, ngân hàng nhận và mã tham chiếu |
| Đối soát | Phát hiện break, ghép giao dịch, phân loại và theo dõi tuổi tồn |
| Kế toán/GL control | Kiểm tra bút toán, tài khoản kiểm soát, batch và điều chỉnh sổ |
| Đơn vị quản lý khách hàng/chi nhánh | Xác minh chứng từ, thông tin khách hàng và trao đổi theo thẩm quyền |
| Bộ phận quản lý khoản vay/tiền gửi | Xác minh hợp đồng, lịch trả nợ, đáo hạn, lãi và phí |
| Quản lý hệ thống/kênh | Kiểm tra log, lỗi batch, trạng thái tiếp nhận và khả năng truy vấn |
| Quản trị đối tác/ngân hàng đại lý | Gửi tra soát và theo dõi phản hồi đối tác |
| Quản lý vận hành | Phân bổ nguồn lực, xử lý quá SLA và quyết định escalation |
| Kiểm soát rủi ro/tuân thủ | Tham gia khi có dấu hiệu gian lận, sai người nhận, hạn chế hoặc yêu cầu kiểm soát |

Vai trò cụ thể tùy cơ cấu ngân hàng. Điều bắt buộc là hồ sơ chỉ rõ ai chịu trách nhiệm cuối cùng, ai đang thực hiện bước tiếp theo và ai có quyền phê duyệt quyết định tài chính.

### 6.3. Bàn giao owner

Khi chuyển case:

1. Owner hiện tại ghi rõ nguyên nhân chuyển, việc đã làm và bằng chứng.
2. Chỉ định owner tiếp theo và thời hạn nhận.
3. Owner mới xác nhận tiếp nhận.
4. Case giữ nguyên mã, thời điểm phát sinh và tuổi tồn.
5. Nếu quá thời hạn nhận, tự động báo quản lý owner hiện tại.

Không coi việc gửi email/chat cho bộ phận khác là đã bàn giao. Trách nhiệm chỉ chuyển khi có xác nhận tiếp nhận theo quy trình.

## 7. Quy trình xử lý khoản treo nhiều ngày

### Bước 1: Phát hiện và tạo case

Nguồn phát hiện có thể là đối chiếu subledger-GL, sao kê clearing/nostro, hệ thống thanh toán, báo cáo suspense, cảnh báo timeout hoặc khiếu nại khách hàng. Tạo một case cho giao dịch/chênh lệch gốc, liên kết mọi mã tham chiếu liên quan.

### Bước 2: Xác định bản chất và tác động

Trả lời:

- Tiền đã ghi Nợ/Có khách hàng chưa?
- Tiền đã vào/ra tài khoản thanh toán của ngân hàng chưa?
- Bút toán nào đã ghi ở sổ chi tiết và GL?
- Khoản nào đang nằm ở clearing/suspense?
- Có ảnh hưởng số dư khả dụng hoặc hạn mức không?
- Có nguy cơ trừ tiền hai lần, trả nhầm hoặc ghi nhận sai doanh thu/chi phí không?

### Bước 3: Xếp mức ưu tiên và gán owner

Đánh giá số tiền, khách hàng bị ảnh hưởng, khả năng thất thoát, thời hạn quyết toán, tuổi tồn và tác động đóng sổ. Gán owner cụ thể và hạn cập nhật tiếp theo.

### Bước 4: Thu thập bằng chứng

Lấy lệnh gốc, xác nhận khách hàng, log xử lý, sao kê tài khoản nguồn/đích, clearing, phản hồi đối tác, bút toán và lịch sử retry. Mỗi kết luận cần trỏ về bằng chứng có thể kiểm tra.

### Bước 5: Tra soát bên liên quan

Gửi tra soát với mã tham chiếu gốc, số tiền, đồng tiền, ngày giá trị và câu hỏi cụ thể. Lưu thời điểm gửi, kênh, người nhận, thời hạn phản hồi và từng lần nhắc.

### Bước 6: Xác định phương án xử lý

Các phương án có thể gồm:

- Chờ quyết toán nếu giao dịch đang đi đúng luồng và còn trong SLA.
- Bổ sung dữ liệu để phân bổ tiền đến.
- Gửi lại batch cùng mã nếu xác nhận batch chưa được ghi nhận.
- Đảo bút toán trùng/sai sau khi xác định đúng giao dịch.
- Ghi nhận hoàn tiền khi tiền đã thực sự về hoặc có căn cứ hủy trước quyết toán.
- Điều chỉnh GL/subledger bằng bút toán được phê duyệt.
- Yêu cầu khách hàng/đối tác cung cấp chứng từ.

Không chọn phương án chỉ dựa trên việc làm cho số dư hai sổ bằng nhau.

### Bước 7: Thực hiện và kiểm tra hậu quả

Sau khi thực hiện, kiểm tra:

- Số dư khách hàng và số dư khả dụng.
- Dư nợ/lãi/phí nếu liên quan.
- Số dư tài khoản clearing/suspense.
- Bút toán Nợ/Có và mã tham chiếu.
- Hạn mức đã dùng/được giải phóng.
- Trạng thái cuối từ ngân hàng nhận/đối tác.

### Bước 8: Đóng case

Chỉ đóng khi có kết quả cuối, bút toán khớp, số dư đúng, không còn hành động phụ thuộc và bằng chứng đầy đủ. Nếu chỉ nhận được phản hồi “đã tiếp nhận tra soát”, case vẫn mở.

### 7.1. Trạng thái hồ sơ

Trạng thái case cần thể hiện rõ ai đang giữ việc và điều kiện để chuyển bước:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Mới phát hiện | Có tín hiệu mismatch/pending cần xác minh | Đã nhận diện giao dịch và tạo mã case |
| Đã phân loại | Xác định nhóm khoản treo, tác động và mức ưu tiên | Có owner và thời hạn xử lý |
| Đang xử lý nội bộ | Owner đang thu thập bằng chứng hoặc kiểm tra sổ | Đã có kết quả nội bộ hoặc cần hỏi bên ngoài |
| Chờ đối tác/khách hàng | Đã gửi yêu cầu có mã tham chiếu và thời hạn phản hồi | Nhận đủ bằng chứng hoặc đến mốc nhắc/escalation |
| Chờ phê duyệt xử lý | Đã xác định phương án điều chỉnh/hoàn nhưng cần người có thẩm quyền | Có phê duyệt hoặc bị từ chối |
| Chờ xác minh sau xử lý | Đã thực hiện bút toán/thao tác nhưng chưa đối chiếu kết quả cuối | Số dư, clearing và sổ liên quan khớp |
| Đã giải quyết | Nguyên nhân và kết quả tài chính đã rõ, không còn số tiền cần xử lý | Hoàn tất kiểm tra đóng và ghi người đóng |
| Đã đóng | Hồ sơ hoàn tất, bằng chứng và phê duyệt được lưu | Chỉ mở lại khi có bằng chứng mới hoặc phát hiện sai |
| Mở lại | Kết quả trước đó không còn đúng hoặc phát sinh thông tin mới | Gán lại owner, giữ lịch sử đóng/mở và tuổi của vấn đề gốc |

Không dùng trạng thái “đã giải quyết” khi chỉ mới gửi yêu cầu tra soát. “Chờ đối tác” vẫn phải có owner nội bộ theo dõi; trạng thái chờ không chuyển trách nhiệm sang đối tác.

## 8. Bằng chứng cần thu thập

Tùy loại khoản treo, bộ bằng chứng có thể gồm:

| Nhóm | Bằng chứng |
|---|---|
| Chỉ thị | Mã lệnh, mã yêu cầu gốc, nội dung đã xác nhận, người lập/duyệt |
| Khách hàng | Tài khoản nguồn/đích đã che, thông tin người nhận, chứng từ thanh toán |
| Sổ chi tiết | Dòng ghi Nợ/Có, số dư trước/sau, ngày hạch toán/giá trị |
| GL | Mã bút toán, tài khoản Nợ/Có, batch ID, trạng thái ghi sổ |
| Thanh toán | Mã clearing/settlement, trạng thái hệ thống, phản hồi ngân hàng nhận |
| Sao kê | Dòng Nợ/Có tài khoản nostro/dự trữ, phí và ngày giá trị |
| Kỹ thuật vận hành | Log tiếp nhận, timeout, retry, mã lỗi và thời điểm |
| Tra soát | Nội dung yêu cầu, thời điểm gửi, phản hồi và xác nhận đối tác |
| Quyết định | Phê duyệt hoàn/đảo/điều chỉnh, người duyệt và lý do |

Ảnh chụp màn hình không nên là bằng chứng duy nhất nếu có thể lấy dữ liệu giao dịch/sao kê có mã tham chiếu. Không lưu dữ liệu nhạy cảm vượt quá mục đích tra soát.

## 9. Bút toán và số dư khi xử lý khoản treo

### 9.1. Đã ghi Nợ khách hàng, clearing chưa quyết toán

Lệnh chuyển 50 triệu VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 50.000.000 |

Khi tiền được quyết toán qua tài khoản dự trữ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 50.000.000 | |
| Tiền gửi/dự trữ tại ngân hàng trung ương | | 50.000.000 |

Khi khoản phải trả clearing được tất toán, số dư treo về 0. Không ghi Nợ khách hàng lần nữa.

### 9.2. Bị từ chối trước khi tiền ra khỏi clearing

Nếu ngân hàng nhận từ chối và tiền chưa rời tài khoản thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 50.000.000 | |
| Tiền gửi khách hàng | | 50.000.000 |

Đây là hoàn nghĩa vụ tiền gửi khi khoản phải trả thanh toán bị hủy. Phải có trạng thái từ chối cuối và xác nhận tiền chưa quyết toán ra ngoài.

### 9.3. Đã quyết toán rồi mới nhận tiền hoàn

Nếu tiền đã chuyển ra ngoài rồi sau đó ngân hàng nhận tiền hoàn:

Khi tiền hoàn về tài khoản dự trữ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/dự trữ tại ngân hàng trung ương | 50.000.000 | |
| Phải trả hoàn tiền cho khách hàng | | 50.000.000 |

Khi ghi Có lại khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hoàn tiền cho khách hàng | 50.000.000 | |
| Tiền gửi khách hàng | | 50.000.000 |

Nếu tiền hoàn chưa về, không ghi Có lại khách hàng chỉ dựa trên yêu cầu tra soát đã gửi.

### 9.4. Tiền đến chưa xác định người nhận

Khi nhận 25 triệu VND chưa xác định người nhận, có thể ghi nhận tài sản tiền và khoản phải trả chưa phân bổ theo chính sách:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/dự trữ tại ngân hàng trung ương | 25.000.000 | |
| Phải trả tiền nhận chưa xác định | | 25.000.000 |

Khi xác định đúng khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả tiền nhận chưa xác định | 25.000.000 | |
| Tiền gửi khách hàng | | 25.000.000 |

Không ghi nhận thu nhập hoặc phân bổ khách hàng khi chưa đủ căn cứ.

### 9.5. Chênh lệch subledger-GL

Nếu sổ chi tiết tiền gửi là 500 triệu nhưng GL control là 498 triệu do batch 2 triệu bị từ chối, trước hết xác nhận:

- Giao dịch 2 triệu đã được ghi ở sổ chi tiết chưa.
- Batch có bị GL nhận một phần không.
- Mã batch đã được retry chưa.
- Có bút toán GL trực tiếp nào liên quan không.

Nếu GL chưa nhận batch, xử lý lại cùng batch ID theo quy trình để tránh ghi trùng. Nếu GL đã ghi nhưng phản hồi timeout, tra mã bút toán và không gửi batch mới. Nếu mapping sai, điều chỉnh theo quy trình và sửa mapping. Không ghi một bút toán cân bằng không có nguồn.

## 10. Retry và hai giao dịch hợp lệ cùng tác động một tài khoản

Khoản treo qua nhiều ngày thường phát sinh câu hỏi liệu một giao dịch đã được gửi lại hay khách hàng thực sự tạo lệnh thứ hai.

**Retry cùng lệnh:** cùng mã yêu cầu gốc/idempotency key, cùng tài khoản nguồn/đích, số tiền, đồng tiền, nội dung và chỉ thị đã xác nhận. Lần gửi lại phải nối về giao dịch gốc, không tạo thêm lần ghi Nợ/Có, hold, phí hoặc clearing.

**Hai lệnh hợp lệ:** hai chỉ thị riêng, mỗi lệnh có mã riêng và xác nhận độc lập. Cùng tài khoản nguồn có thể bị ghi Nợ hai lần nếu cả hai lệnh đều hợp lệ, số dư khả dụng và hạn mức đủ. Hai lệnh cần hai hồ sơ giao dịch riêng, dù có thể cùng liên quan một khách hàng/đối tác.

| Dấu hiệu | Retry cùng lệnh | Hai giao dịch hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại | Hai chỉ thị xác nhận độc lập |
| Số lần ghi Nợ | Một lần | Mỗi lệnh một lần |
| Bút toán clearing | Một luồng của lệnh gốc | Mỗi lệnh một luồng |
| Hồ sơ xử lý | Một case gốc, liên kết các lần gửi | Hai giao dịch/case riêng nếu đều phát sinh break |
| Đối soát | Mọi lần gửi nối về mã gốc | Đối chiếu từng mã riêng |

Ví dụ khách hàng A có 100 triệu VND. Lệnh T1 chuyển 40 triệu đã ghi Nợ nhưng timeout. Khách hàng gửi lại T1 cùng mã: không được ghi Nợ thêm. Sau đó khách hàng chủ động lập T2 chuyển thêm 40 triệu với mã mới và xác nhận riêng; nếu đủ số dư/hạn mức thì T2 được thực hiện độc lập. Nếu cả T1 và T2 hợp lệ, tổng số tiền ghi Nợ là 80 triệu, còn 20 triệu trước phí và giao dịch khác.

Không gộp hai lệnh riêng chỉ vì cùng người nhận và số tiền. Không tạo case mới hoặc reset tuổi tồn cho cùng một chỉ thị chỉ vì nhận thêm thông điệp retry.

## 11. Bàn giao, escalation và thời hạn xử lý

### 11.1. Mốc cập nhật

Mỗi case phải có:

- Thời hạn phản hồi nội bộ tiếp theo.
- Thời hạn gửi tra soát đối tác.
- Ngày/giờ dự kiến có kết quả.
- Mốc cảnh báo trước khi vượt SLA.
- Mốc escalation khi vượt SLA.
- Tần suất cập nhật cho khách hàng/đơn vị kinh doanh nếu cần.

Không để hồ sơ ở trạng thái “đang chờ” vô thời hạn. Nếu đối tác chưa trả lời, owner vẫn phải cập nhật lần nhắc, bằng chứng đã gửi và ngày escalation tiếp theo.

### 11.2. Ma trận chuyển cấp minh họa

| Tình trạng | Hành động |
|---|---|
| Còn trong SLA, có phản hồi tiến độ | Owner tiếp tục theo dõi và cập nhật case |
| Gần hết SLA, chưa có bằng chứng mới | Nhắc đối tác/đơn vị liên quan, báo quản lý trực tiếp |
| Vượt SLA lần đầu | Chuyển cấp quản lý vận hành, xác định kế hoạch và thời hạn mới |
| Vượt SLA nhiều kỳ hoặc ảnh hưởng đóng sổ | Báo quản lý cấp cao và kế toán kiểm soát; đánh giá dự phòng/ghi nhận phù hợp |
| Có dấu hiệu sai người nhận, gian lận hoặc thất thoát | Kích hoạt đơn vị kiểm soát rủi ro/tuân thủ theo quy trình |
| Có tác động diện rộng hoặc sai số dư khách hàng | Mở sự cố vận hành, khoanh vùng giao dịch và kiểm soát phát sinh mới |

Các mốc thời gian cụ thể phải cấu hình theo loại thanh toán, đối tác, đồng tiền và mức độ ưu tiên. Không lấy một SLA duy nhất áp dụng cho mọi khoản treo.

### 11.3. Quy tắc không bỏ owner

Khi owner nghỉ phép, đổi ca hoặc chuyển đơn vị, phải có người nhận thay thế. Báo cáo tồn cuối ca phải liệt kê case chưa đóng, bước tiếp theo, thời hạn và người nhận. Không để case ở trạng thái không có owner trong thời gian bàn giao.

## 12. Đóng case và xác nhận kết quả

Case chỉ được đóng khi đáp ứng đầy đủ điều kiện tương ứng:

- Đã xác định được nguyên nhân hoặc trạng thái cuối được đối tác xác nhận.
- Tiền đã quyết toán, hoàn, phân bổ hoặc được xử lý theo đúng căn cứ.
- Số dư tài khoản khách hàng và số dư khả dụng đúng.
- Bút toán subledger, GL và clearing khớp.
- Khoản treo về 0 hoặc phần còn lại có case riêng và căn cứ rõ.
- Phí, tỷ giá, ngày giá trị và hạn mức được xử lý đúng.
- Khách hàng/đơn vị kinh doanh được thông báo theo quy trình.
- Bằng chứng và người phê duyệt điều chỉnh được lưu.
- Owner và người đóng được ghi nhận.

Không đóng case chỉ vì đã gửi tra soát, đã gửi email nhắc hoặc đã chuyển case sang bộ phận khác. Không đóng nếu số dư treo vẫn còn nhưng chưa có case kế tiếp, owner và thời hạn.

### 12.1. Đóng một phần

Nếu một file có 100 giao dịch và 98 giao dịch đã khớp, có thể đóng 98 dòng và giữ hai dòng còn lại ở case con, miễn là:

- Mã batch và tổng tiền được tách rõ.
- Phần đã đóng không còn bị xử lý lại.
- Hai dòng chưa khớp có owner, tuổi tồn và SLA riêng.
- Tổng số tiền phần đóng và phần còn treo đối chiếu được với file gốc.

Không đóng toàn bộ batch nếu còn giao dịch chưa có kết quả cuối mà báo cáo vẫn hiển thị batch hoàn tất.

## 13. Phân tích nguyên nhân gốc và ngăn tái diễn

Sau khi xử lý, cần phân biệt nguyên nhân trực tiếp và nguyên nhân gốc:

| Nhóm nguyên nhân | Ví dụ | Hành động phòng ngừa |
|---|---|---|
| Dữ liệu | Sai số tài khoản, mã tham chiếu thiếu | Kiểm tra dữ liệu đầu vào và chuẩn hóa tham chiếu |
| Quy trình | Không có owner, bàn giao không xác nhận | Bắt buộc owner và xác nhận nhận case |
| Đối tác | Phản hồi clearing chậm hoặc thiếu trường | Chuẩn hóa nội dung tra soát và theo dõi SLA đối tác |
| Hệ thống | Timeout sau ghi Nợ, batch retry tạo bản ghi mới | Tra cứu trạng thái gốc trước retry, bảo đảm mã idempotency |
| Hạch toán | Mapping sai, bút toán một chân | Kiểm soát mapping và xác nhận bút toán cân |
| Vận hành | Không theo dõi tuổi tồn, case bị reset | Báo cáo aging và cảnh báo tự động |
| Kiểm soát | Điều chỉnh không có phê duyệt độc lập | Maker-checker và lưu bằng chứng |

Nếu cùng một nguyên nhân tạo nhiều khoản treo, cần mở vấn đề gốc ở cấp sự cố/đơn vị và liên kết các case liên quan. Không chỉ đóng từng giao dịch mà bỏ qua lỗi lặp lại.

## 14. Báo cáo khoản treo nhiều ngày

Báo cáo cần giúp quản lý biết số tiền đang ở đâu, vì sao chưa xử lý, ai chịu trách nhiệm và khi nào cần chuyển cấp.

### 14.1. Trường báo cáo tối thiểu

- Mã case và mã giao dịch gốc.
- Loại khoản treo/break.
- Ngày giờ phát sinh và tuổi lịch/tuổi làm việc.
- Số tiền nguyên tệ, đồng tiền và số quy đổi nếu có.
- Trạng thái sổ chi tiết, GL, clearing và đối tác.
- Mức ưu tiên và tác động khách hàng.
- Owner, đơn vị phối hợp và quản lý chịu trách nhiệm.
- Bước tiếp theo, ngày cập nhật và SLA.
- Nguyên nhân sơ bộ/nguyên nhân gốc.
- Số tiền đã xử lý, số tiền còn treo.
- Lần cập nhật cuối và bằng chứng gần nhất.

### 14.2. Chỉ số quản trị

- Tổng số case mở và tổng giá trị theo đồng tiền.
- Số case theo nhóm tuổi tồn.
- Số case vượt SLA và tỷ lệ vượt SLA.
- Giá trị khoản treo theo loại clearing/suspense/break.
- Số case không có owner hoặc quá hạn bàn giao.
- Số case mở lại sau khi đóng.
- Tỷ lệ xử lý đúng hạn theo owner/đơn vị/đối tác.
- Số giao dịch ghi Nợ nhưng chưa quyết toán.
- Số giao dịch chưa phân bổ và tuổi tồn.
- Số bút toán điều chỉnh/hoàn và tỷ lệ phải điều chỉnh lại.

Không chỉ đo số case. Một case lớn có thể gồm nhiều dòng giao dịch; cần theo dõi cả số lượng, giá trị, khách hàng bị ảnh hưởng và tuổi tồn.

## 15. Yêu cầu khi tải cao

Trong ngày cuối tháng, cuối quý, kỳ trả lương hoặc thời điểm clearing tăng tải, số lượng khoản treo và break có thể tăng nhanh. Quy trình phải giữ được quyền sở hữu và trạng thái chính xác:

- **Độ trễ phát hiện:** đo thời gian từ khi phát sinh mismatch đến khi tạo case; theo dõi SLA, p95 và p99.
- **Tính đúng số dư:** không điều chỉnh số dư khách hàng hoặc GL khi chưa có bằng chứng; hold, pending và booked phải được tách rõ.
- **Không ghi trùng:** cùng mã yêu cầu gốc chỉ có một tác động tài chính; retry không tạo thêm bút toán/hold/phí.
- **Hai lệnh độc lập:** hai chỉ thị riêng được theo dõi riêng và kiểm tra số dư/hạn mức tại thời điểm chấp nhận.
- **Owner duy nhất:** mọi case mở phải có owner và bước tiếp theo; việc tăng tải không được làm rơi case khỏi hàng đợi.
- **Tuổi tồn liên tục:** bàn giao, phân loại lại hoặc retry không reset thời điểm phát sinh.
- **Đối soát theo lô:** batch có mã riêng, tổng tiền và danh sách dòng; chỉ retry cùng batch khi xác nhận trạng thái gốc.
- **Ưu tiên theo rủi ro:** case P1/P2 được nhận diện và chuyển cấp trước khi vượt thời hạn xử lý.
- **Tra soát đối tác:** lưu mã tham chiếu, lần gửi, lần nhắc và phản hồi; không gửi nhiều yêu cầu mới gây trùng.
- **Đóng sổ:** báo cáo số dư clearing/suspense, break và case chưa đóng theo nguyên tệ, ngày giá trị và owner.
- **Khả năng truy vết:** mọi thay đổi trạng thái, owner, số tiền và bút toán đều có thời điểm/người thực hiện.

SLA nên tách thời gian phát hiện, phân loại, gán owner, gửi tra soát, nhận phản hồi, thực hiện điều chỉnh và đóng case. Theo dõi p95/p99 cho phát hiện và phân công để biết backlog có đang làm tăng tuổi tồn hay không.

## 16. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Case không có owner | Không ai theo dõi đến cùng | Gán owner trước khi đưa vào hàng đợi mở |
| Chuyển bộ phận tạo case mới | Reset tuổi tồn, trùng xử lý | Giữ mã case cha và lịch sử owner |
| Đã gửi tra soát nhưng coi là đã xử lý | Khoản treo bị đóng giả | Chỉ đóng khi có kết quả cuối và bút toán/số dư khớp |
| Chờ đối tác nhưng không có ngày nhắc | Quá SLA không được phát hiện | Ghi hạn phản hồi và lịch escalation |
| Tiền đến chưa rõ người nhận được ghi Có nhầm | Sai chủ tài khoản | Giữ khoản chưa phân bổ, xác minh bằng chứng |
| Ghi Nợ khách hàng nhưng clearing pending | Ghi Nợ lần hai khi retry | Tra cứu mã gốc, giữ khoản phải trả clearing |
| Tiền hoàn chưa về nhưng đã ghi Có khách hàng | Tăng nghĩa vụ tiền gửi không có tiền đối ứng | Chờ bằng chứng hoàn hoặc căn cứ hủy trước quyết toán |
| Bút toán điều chỉnh để ép khớp | Sai tài sản/nợ phải trả/thu nhập | Yêu cầu chứng từ, phê duyệt và truy nguyên nhân |
| Retry cùng lệnh bị coi là giao dịch mới | Ghi Nợ/phí trùng | Dùng mã yêu cầu gốc và trạng thái idempotent |
| Hai lệnh hợp lệ bị gộp | Bỏ sót nghĩa vụ thanh toán | Xác minh hai chỉ thị độc lập |
| Phí bị nhầm là thiếu tiền | Tạo break giả | Đối chiếu biểu phí, bên chịu phí và số tiền ròng |
| Khác ngày giá trị | Chênh lệch timing bị hiểu là thất lạc | So sánh cùng mốc ngày và lịch hệ thống |
| Suspense bị chuyển thành thu nhập cuối kỳ | Ghi nhận sai doanh thu | Giữ phân loại theo bản chất đến khi có căn cứ |
| Case đóng nhưng số dư treo còn | Mất kiểm soát khoản tồn | Chỉ đóng khi về 0 hoặc có case con được bàn giao |

## 17. Tiêu chí nghiệm thu nghiệp vụ

Chức năng quản lý khoản treo qua nhiều ngày được nghiệm thu khi đáp ứng:

1. **Phân loại đúng:** phân biệt pending, suspense/clearing và reconciliation break.
2. **Giữ mã gốc:** mỗi khoản treo liên kết mã giao dịch, mã yêu cầu, batch và tham chiếu đối tác.
3. **Một case xuyên suốt:** chuyển bộ phận không tạo case mới làm reset tuổi tồn.
4. **Có owner:** mọi case mở có một owner chịu trách nhiệm đầu cuối.
5. **Bàn giao có xác nhận:** owner mới xác nhận tiếp nhận, thời hạn và việc tiếp theo.
6. **Tính tuổi đúng:** lưu thời điểm phát sinh, tuổi lịch, tuổi làm việc và quy tắc SLA.
7. **Không reset tuổi:** retry, phân loại lại hoặc chuyển owner không reset tuổi tồn.
8. **Ưu tiên theo rủi ro:** P1/P2 có cơ chế cảnh báo và escalation tương ứng.
9. **Đủ dữ liệu:** lưu pháp nhân, sản phẩm, đồng tiền, số tiền, tài khoản, ngày hạch toán/giá trị và trạng thái các lớp sổ.
10. **Đủ bằng chứng:** lệnh, sao kê, log, clearing, phản hồi đối tác và phê duyệt điều chỉnh có thể truy xuất.
11. **Đúng bút toán clearing:** đã ghi Nợ khách hàng nhưng chưa quyết toán được theo dõi ở khoản phải trả phù hợp, không ghi Nợ lại.
12. **Tiền chưa phân bổ:** ghi nhận theo bản chất và chỉ phân bổ khách hàng khi có bằng chứng.
13. **Hoàn tiền đúng:** phân biệt từ chối trước quyết toán với hoàn tiền sau khi đã quyết toán.
14. **Không ép khớp:** không tạo bút toán cân bằng không có chứng từ chỉ để đưa break về 0.
15. **Retry an toàn:** cùng mã yêu cầu gốc chỉ có một tác động tài chính và một hồ sơ xử lý gốc.
16. **Hai lệnh độc lập:** hai chỉ thị riêng có thể cùng tác động một tài khoản nếu đủ số dư/hạn mức; mỗi lệnh có mã và kết quả riêng.
17. **Batch đúng:** retry batch chỉ dùng cùng mã khi xác nhận chưa ghi nhận; batch đã ghi không bị gửi lại thành batch mới.
18. **SLA rõ:** thời hạn phát hiện, phân loại, tra soát, phản hồi, điều chỉnh và đóng được cấu hình theo loại giao dịch.
19. **Escalation:** case gần/vượt SLA được chuyển cấp, có người nhận và ngày xử lý tiếp theo.
20. **Đóng case có điều kiện:** có kết quả cuối, số dư/bút toán khớp, bằng chứng và người đóng.
21. **Đóng một phần:** batch có dòng đã khớp và dòng còn treo được tách, tổng tiền vẫn đối chiếu được.
22. **Báo cáo aging:** xem được tuổi tồn, giá trị, đồng tiền, loại break, owner, SLA và nguyên nhân.
23. **Tải cao:** đo p95/p99 cho phát hiện và phân công; không mất case, reset tuổi hoặc ghi trùng.
24. **Lịch sử kiểm toán:** lưu mọi thay đổi trạng thái, owner, số tiền, bút toán, bằng chứng và phê duyệt.

## 18. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Ngày 15/12, khách hàng bị ghi Nợ 50 triệu VND, khoản phải trả clearing được ghi Có nhưng ngân hàng nhận chưa phản hồi đến ngày 18/12. Xác định loại khoản treo, số dư nào đã thay đổi và thông tin owner phải theo dõi.
2. Ngân hàng nhận 25 triệu VND nhưng chưa xác định người nhận. Nêu bút toán minh họa, dữ liệu cần xác minh và điều kiện phân bổ vào tài khoản khách hàng.
3. Một khoản treo phát sinh ngày 15/12, được chuyển từ thanh toán sang đối soát ngày 16/12 rồi kế toán ngày 18/12. Giải thích cách tính tuổi tồn và dữ liệu bàn giao cần giữ.
4. Sổ chi tiết tiền gửi là 500 triệu nhưng GL control là 498 triệu do batch 2 triệu bị timeout. Nêu cách xác định batch chưa ghi hay đã ghi nhưng phản hồi bị mất trước khi retry.
5. Lệnh T1 chuyển 40 triệu đã ghi Nợ nhưng timeout. Khách hàng gửi lại T1 cùng mã rồi chủ động lập T2 chuyển thêm 40 triệu với xác nhận riêng. Nếu số dư ban đầu 100 triệu và đủ hạn mức, xác định số lần ghi Nợ và số dư còn lại trước phí.
6. Một case đã gửi tra soát cho đối tác nhưng chưa có phản hồi cuối. Xác định điều kiện nào còn thiếu để đóng case và thời điểm cần escalation theo SLA.

Khi giải, cần nêu mã giao dịch/case, bản chất khoản treo, số dư sổ cái/khả dụng, bút toán đã ghi, trạng thái clearing, tuổi tồn, owner, bằng chứng còn thiếu, bước tiếp theo và điều kiện đóng. Không cộng dồn dữ kiện giữa các tình huống và không xem việc chuyển owner là kết thúc trách nhiệm.

## 19. Kết luận

Khoản treo nhiều ngày phải được quản lý theo bản chất kế toán và trạng thái thanh toán. Pending, suspense/clearing và break đối soát có thể liên quan nhưng cần phân biệt để biết tiền đang ở đâu, nghĩa vụ nào đã phát sinh và bút toán nào đã được ghi.

Mỗi khoản treo cần một mã hồ sơ xuyên suốt, tuổi tồn không reset, một owner chịu trách nhiệm đầu cuối, các đơn vị phối hợp, bằng chứng, thời hạn và cơ chế chuyển cấp. Điều chỉnh số dư hoặc bút toán chỉ được thực hiện khi xác định đúng nguyên nhân và có phê duyệt cần thiết.

Khi giao dịch timeout hoặc qua nhiều ngày, phải tra cứu mã gốc, sổ chi tiết, GL, clearing và sao kê trước khi retry. Một lệnh gửi lại chỉ tạo một tác động tài chính; hai lệnh hợp lệ riêng được ghi nhận riêng nếu đủ số dư và hạn mức. Case chỉ đóng khi có kết quả cuối, số dư/bút toán khớp và trách nhiệm được ghi nhận đầy đủ.
