# Gắn mã, nguồn và người xác nhận vào một yêu cầu có thể truy vết

Một yêu cầu có thể xuất hiện trong đặc tả, bảng quyết định, phiếu công việc và ca kiểm thử. Nếu mỗi nơi gọi nó bằng một tên khác hoặc chỉ ghi “theo cuộc họp”, nhóm khó biết các bên đang nói về cùng nội dung hay không. Khi câu yêu cầu được sửa, một lời xác nhận cũ có thể bị áp sang nghĩa mới mà không ai nhận ra.

Bài học thuộc chương **Viết và đặc tả yêu cầu** của module **BUSINESS_ANALYSIS**. Mã, nguồn, phiên bản và người xác nhận giúp nối nhu cầu với BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá sau thay đổi. Truy vết còn hỗ trợ xem tác động khi so CRM, chọn nhà cung cấp hoặc đổi trách nhiệm API.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Gán mã ổn định và phân biệt mã yêu cầu với phiên bản nội dung.
- Ghi nguồn đủ cụ thể để kiểm tra từng mệnh đề quan trọng.
- Ghi người xác nhận, vai trò, quyền, phạm vi và điều kiện của kết quả.
- Tạo liên kết hai chiều từ nguồn đến yêu cầu và bằng chứng kiểm chứng.
- Xử lý tách/gộp, thay phiên bản, hủy hoặc thay thế mà không mất lịch sử.

## 2. Có mã chưa đủ để truy vết

Mã cho phép tham chiếu chính xác một đối tượng. Truy vết cần thêm quan hệ có nghĩa: yêu cầu bắt nguồn từ đâu, hỗ trợ nhu cầu nào, được diễn đạt trong mô hình nào và kiểm chứng bằng gì.

NASA Software Engineering Handbook cũng đề cập dùng mã định danh duy nhất trong dự án để hỗ trợ truy vết giữa yêu cầu và các kiểm chứng liên quan. Bài dùng các quy ước thực hành riêng dưới đây, không yêu cầu áp nguyên một hệ thống mã của NASA. [Nguồn: NASA – Software Requirements](https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695421/SWE-050%2B-%2BSoftware%2BRequirements).

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Mã | Đang nói về đối tượng nào? | REQ-APP-003. |
| Phiên bản | Nội dung nào của đối tượng đang được dùng? | v1.0, cùng thời điểm/trạng thái áp dụng. |
| Nguồn | Vì sao và từ đâu có yêu cầu này? | SRC-RULE-01, điều BR03, phiên bản đã chốt. |
| Xác nhận | Ai đã kiểm tra nội dung gì trong phạm vi nào? | CNF-007 xác nhận REQ-APP-003 v1.0 về logic chọn cấp. |
| Liên kết | Yêu cầu quan hệ thế nào với nhu cầu, mô hình và bằng chứng? | Ràng buộc bởi BR03, thực hiện tại PROC03, kiểm chứng bởi TC03. |

Một hàng “REQ-003 – đã duyệt – nghiệp vụ” còn thiếu phiên bản, người/vai trò, nội dung được chấp thuận và bằng chứng. Ngược lại, lưu đầy đủ email nhưng không biết email đó xác nhận mục nào cũng chưa giúp nhóm dùng thông tin đúng.

## 3. Thiết kế mã ổn định, vừa đủ nghĩa

Có thể thống nhất tiền tố theo loại đối tượng:

| Loại | Mã minh họa |
|---|---|
| Yêu cầu | REQ-APP-001. |
| Nguồn | SRC-RULE-01, SRC-INT-01. |
| Quy tắc | BR-APP-01. |
| Bước quy trình | PROC-APP-01. |
| Câu hỏi/giả định | Q-APP-01, ASM-APP-01. |
| Bản ghi xác nhận/quyết định | CNF-APP-01, DEC-APP-01. |
| Ca kiểm chứng | TC-APP-01. |

Đây là ví dụ, không phải tiêu chuẩn bắt buộc. Dùng mã do công cụ cấp cũng phù hợp nếu duy nhất trong phạm vi và giữ được khi chuyển tài liệu. Không cần nhúng mọi thuộc tính vào mã; trạng thái, độ ưu tiên, người sở hữu và vị trí tài liệu có thể thay đổi.

### 3.1. Các quy ước nên thống nhất

- Một mã chỉ nhận diện một đối tượng trong phạm vi quản lý đã chọn.
- Mã không đổi chỉ vì yêu cầu chuyển chương, người phụ trách hoặc mức ưu tiên.
- Không dùng lại mã đã hủy cho một nội dung khác không liên quan.
- Tên ngắn có thể sửa để dễ hiểu; mã vẫn là điểm tham chiếu ổn định.
- Phiên bản và trạng thái phải được quản lý riêng, không suy từ tên file “final”.
- Khi nguồn ngoài dự án có mã riêng, giữ mã ngoài cùng liên kết với mã nội bộ nếu cần.

Một số thứ tự dòng trong bảng không đủ ổn định nếu sắp xếp lại làm thay mọi tham chiếu. Có thể hiển thị số dòng cho dễ đọc, nhưng cần mã riêng khi các mô hình, quyết định hoặc ca đã liên kết đến đối tượng.

### 3.2. Mã khác phiên bản và hiệu lực

REQ-APP-003 v1.0 và v1.1 là hai phiên bản của cùng đối tượng được quản lý. Nhãn v1.1 tự nó chưa chứng minh bản đó được chấp thuận hoặc có hiệu lực. Có thể đang là bản đề nghị trong lúc v1.0 vẫn là bản được dùng.

Cần phân biệt ngày sửa, ngày xác nhận và thời điểm áp dụng. Một chính sách đổi theo thời gian còn có thể yêu cầu giữ quy tắc áp dụng cho giao dịch lịch sử. Không dùng bản mới nhất trên màn hình để tính lại mọi giao dịch cũ mà chưa có căn cứ.

## 4. Gắn nguồn đến đúng phần nội dung

### 4.1. Nguồn cần đủ cụ thể

Ghi tên/mã, người hoặc chủ quản lý, phiên bản, mục liên quan, thời điểm và phạm vi. Với phỏng vấn, ghi vai trò và mã phiên; với dữ liệu, ghi đơn vị dòng, nguồn và giới hạn; với quy tắc, ghi điều kiện cùng hiệu lực.

| Cách ghi còn yếu | Cách ghi đủ dùng hơn |
|---|---|
| Theo nghiệp vụ. | SRC-INT-01, người gửi, mục nhu cầu nhận biết khi cần bổ sung; phạm vi trải nghiệm cá nhân. |
| Theo tài liệu quy trình. | SRC-PROC-01 v0.3, bước kiểm tra chứng từ; bản nháp, quyền xác nhận còn mở. |
| Theo số liệu. | SRC-DATA-01, mẫu nguồn đã xem, các trường và khoảng dữ liệu được chỉ rõ; chưa có lịch sử cấp đầu. |
| Theo quy tắc mới nhất. | SRC-RULE-01 v1.0, BR03; chỉ rõ bản áp dụng cho yêu cầu và điều kiện cập nhật. |

Nếu chỉ có đường dẫn đến cả tài liệu dài, người đọc có thể không biết đoạn nào hỗ trợ yêu cầu. Mã mục hoặc vị trí cùng diễn giải ngắn giúp kiểm tra quan hệ nguồn–nội dung.

### 4.2. Một yêu cầu có thể có nhiều nguồn

Một quan sát cho thấy người dùng không hiểu trạng thái; phỏng vấn giải thích bối cảnh; quy tắc xác định điều được phép; chủ quy trình xác nhận hành vi cần có. Các nguồn bổ sung cho nhau nhưng giữ loại khác nhau.

Không gộp chúng thành “đã được mọi bên đồng ý” nếu chưa có quyết định như vậy. Cũng không đếm cùng một thông tin được chép qua ba tài liệu như ba nguồn độc lập. Nếu tài liệu tổng hợp dẫn lại phỏng vấn, cần biết nguồn gốc và giới hạn ban đầu.

### 4.3. Phân biệt nêu trực tiếp, chuẩn hóa và dẫn xuất

- **Nêu trực tiếp:** nguồn quy định số tiền phải là số nguyên dương.
- **Chuẩn hóa:** BA diễn đạt lại câu nói, giữ nghĩa và phạm vi.
- **Dẫn xuất:** từ nhu cầu/quy tắc, BA suy ra yêu cầu hoặc điều kiện cần có.

Phần dẫn xuất phải có lý do và được xem xét phù hợp. Ví dụ, cần đo chờ dẫn đến yêu cầu có sự kiện đủ nghĩa; nó chưa tự quyết một tên bảng hoặc công nghệ lưu. Không gán lời nguyên văn cho người dùng khi họ chưa từng nói chi tiết đó.

## 5. Ghi người xác nhận mà không mở rộng quyền

Có ít nhất ba loại kết quả cần giữ riêng:

| Loại xác nhận/quyết định | Ai phù hợp? | Phạm vi |
|---|---|---|
| Ghi nhận đúng | Người cung cấp thông tin. | Bản ghi phản ánh đúng phát biểu hoặc thao tác trong phạm vi họ biết. |
| Nội dung phù hợp chuyên môn | Chủ quy tắc, người thực hiện, dữ liệu hoặc kỹ thuật theo nội dung. | Tính đúng nghiệp vụ, nghĩa dữ liệu hoặc khả năng đã kiểm tra. |
| Phê duyệt chuyển bước | Người được giao quyền tương ứng. | Chấp nhận yêu cầu/phạm vi, cho xây, nghiệm thu hoặc hành động cụ thể. |

Một người có thể giữ nhiều vai trò, nhưng bản ghi phải nêu họ đang xác nhận điều gì. Người ký kiểm thử cung cấp bằng chứng, chưa tự có quyền nghiệm thu. Người dùng đồng ý một bản ghi phỏng vấn chưa chấp thuận một chức năng cho mọi đơn vị.

### 5.1. Bản ghi xác nhận tối thiểu

```text
Mã xác nhận/quyết định:
Đối tượng và phiên bản:
Người, vai trò và căn cứ phạm vi quyền:
Loại kết quả: ghi nhận đúng / xác nhận nội dung / phê duyệt
Phần được xem xét:
Kết quả, lý do và bằng chứng:
Điều kiện, ngoại lệ và phần còn mở:
Thời điểm xác nhận, hiệu lực nếu có:
Bước tiếp theo được phép:
Các bên cần biết và nội dung cần cập nhật:
```

Không cần mọi loại xác nhận có hình thức giống nhau. Cần hình thức được cơ chế dự án chấp nhận và truy lại được nội dung. Một lời “ổn” không rõ đối tượng cần làm rõ; sự im lặng hoặc quá hạn phản hồi chưa tự trở thành chấp thuận.

### 5.2. Xác nhận có điều kiện phải thấy ở yêu cầu

Nếu chỉ chấp thuận logic chọn cấp nhưng tiêu chí chứng từ còn mở, gắn điều kiện vào yêu cầu liên quan và bản bàn giao. Không giấu trong một biên bản trong khi sổ yêu cầu ghi toàn bộ “đã duyệt”.

Khi điều kiện liên quan đến người vắng mặt hoặc quyền chưa xác minh, ghi đầu mối, bằng chứng cần và mốc. Có thể tiếp tục phần độc lập; phần phụ thuộc chưa được tự coi đủ căn cứ.

## 6. Hồ sơ yêu cầu minh họa cho phiếu chi

### 6.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Số tiền hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** dưới 20.000.000 đồng; **giám đốc** từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Quy tắc đã có trong dữ kiện, chưa bao gồm tiêu chí chứng từ chi tiết, thẩm quyền sửa chính sách hoặc mọi điều kiện duyệt chi. Việc người duyệt nhận một phiếu không tự xác định họ là chủ sở hữu mọi yêu cầu phần mềm.

### 6.2. Một hồ sơ có thể truy lại

```text
Mã: REQ-APP-002
Phiên bản: v1.0
Nội dung: Với số tiền nguyên dương, nếu chứng từ thiếu,
trả lại bổ sung trước khi chọn cấp duyệt; chưa tạo lượt chờ duyệt.

Nguồn:
- SRC-RULE-01 v1.0, điều BR02 của tình huống giả lập.
- Quan hệ với BR01: điều kiện tiền đã được kiểm tra trước.
Cách hình thành:
- Diễn đạt quy tắc, kèm hệ quả cần đối chiếu về việc chưa có lượt duyệt.
Lý do:
- Giữ hồ sơ chưa đủ điều kiện ở bước bổ sung, không đưa vào hàng chờ duyệt.
Chủ nội dung:
- Vai trò sở hữu quy tắc tiếp nhận; người cụ thể/quyền phải được xác minh khi áp dụng.
Đầu mối phân tích:
- BA phối hợp nghiệp vụ, kỹ thuật và kiểm thử.
Trạng thái:
- Dự thảo theo quy tắc đã giao; chưa gắn một phê duyệt thực tế không có dữ kiện.
Câu hỏi:
- Q-APP-01: tiêu chí đủ, quyền xác nhận, nguồn và luồng gửi lại.
Kiểm chứng:
- TC-APP-02: 25 triệu đồng, thiếu chứng từ → trả lại, chưa chọn cấp/lượt duyệt.
```

SRC-RULE-01 v1.0 và các mã ở đây là nhãn giả lập nội bộ bài học, không yêu cầu đọc thêm một file. Hồ sơ không tự chứng minh dữ liệu hoặc giao diện đã được chốt; nó chỉ giữ rõ phần có nguồn và phần còn hỏi.

### 6.3. Liên kết có loại quan hệ

| Từ | Quan hệ | Đến |
|---|---|---|
| SRC-RULE-01/BR02 | Là căn cứ cho | REQ-APP-002 v1.0. |
| REQ-APP-002 | Áp dụng tại | Bước kiểm tra chứng từ sau số tiền. |
| REQ-APP-002 | Phụ thuộc làm rõ chi tiết | Q-APP-01. |
| TC-APP-02 | Kiểm chứng | REQ-APP-002 v1.0. |
| CNF tương ứng nếu có | Xác nhận phần và phiên bản cụ thể | REQ-APP-002 v1.0. |

Truy vết hai chiều nghĩa là từ ca có thể tìm đúng yêu cầu/nguồn, từ nguồn có thể tìm những yêu cầu và ca bị ảnh hưởng. Không bắt buộc lưu hai bản sao của mọi đường nối nếu công cụ có thể tra cả hai phía.

Một đường nối không ghi nghĩa như “liên quan đến” có thể chưa đủ để đánh giá tác động. Cần biết ca kiểm chứng, nguồn cung cấp hay điều kiện phụ thuộc để xử lý đúng khi một nút đổi.

## 7. Duy trì mã khi tách, gộp, thay thế hoặc hủy

### 7.1. Sửa trong cùng đối tượng

Nếu sửa cách diễn đạt mà giữ cùng ý nghĩa, có thể giữ mã và cập nhật phiên bản/lịch sử theo quy ước nhóm. Vẫn cần xem sửa đó có thật chỉ là hình thức không: “trên” thành “từ” thay nghĩa ở đúng mốc, không phải thay chữ vô hại.

Nếu hành vi thay đổi, giữ vết của nội dung cũ, lý do, nguồn, trạng thái và quyết định bản mới. Xác nhận v1.0 không tự áp cho v1.1. Cách đánh số chi tiết do nhóm thống nhất; số phiên bản chưa tự là bằng chứng đã phê duyệt.

### 7.2. Tách yêu cầu ghép

Giả sử REQ-APP-020 gộp gửi thông báo và tính báo cáo, cần tách thành hai đối tượng. Có thể đánh dấu bản cũ được thay thế và tạo hai mã mới cùng quan hệ “được tách từ”. Hoặc giữ nó là yêu cầu tổng nếu vẫn có nghĩa rõ, với các yêu cầu con mới và quan hệ phân rã.

Chọn một cách và ghi nhất quán. Không dùng cùng mã REQ-APP-020 cho hai nội dung độc lập trong hai công cụ. Cần phân bổ lại nguồn, xác nhận và ca theo phần phù hợp, không sao mọi liên kết cũ sang cả hai mà chưa xem xét.

### 7.3. Gộp hoặc hủy

Khi gộp, ghi những mã được thay thế, mã hiện hành và lý do. Các ca hoặc quyết định lịch sử vẫn phải tìm được nội dung cũ đã dùng. Khi hủy, giữ trạng thái và căn cứ; không tái sử dụng mã cho yêu cầu không liên quan.

Mức giữ lịch sử và quyền truy cập theo cơ chế quản lý thông tin đã xác nhận. Bài không tự đặt thời hạn lưu; cần đủ để phục vụ những nghĩa vụ và nhu cầu truy vết trong bối cảnh thực tế.

## 8. Bài thực hành: kiểm tra một sổ yêu cầu và xác nhận

### 8.1. Nguồn và phân công giả lập

Dùng quy tắc mục 6. Các nội dung sau chỉ phục vụ bài học:

| Mã nguồn | Nội dung và giới hạn |
|---|---|
| SRC-RULE-01 v1.0 | Toàn bộ quy tắc số tiền–chứng từ–cấp của mục 6.1. |
| SRC-INT-01 | Mai nói ít mở ứng dụng và muốn email khi cần bổ sung; chỉ cung cấp trải nghiệm của mình. |
| SRC-DATA-01 | Mẫu có mã phiếu, cấp hiện tại, lúc tạo và quyết định cuối; nguồn lịch sử khác chưa kiểm tra. |
| SRC-GOV-01 | Chủ quy trình được giao xác nhận quy tắc hiện hành và yêu cầu tiếp nhận–định tuyến; chưa có quyền thay chính sách hạn mức trong phân công này. Kỹ thuật xác nhận nguồn dữ liệu và phương án kỹ thuật theo trách nhiệm riêng. |

Sổ nội dung:

| Đối tượng/phiên bản | Nội dung | Tình trạng đang được nhóm ghi |
|---|---|---|
| REQ-APP-001 v1.0 | Kiểm tra số tiền nguyên dương trước bước chứng từ/chọn cấp; không hợp lệ thì chưa chọn cấp. | Đã xác nhận. |
| REQ-APP-002 v1.0 | Tiền hợp lệ nhưng thiếu chứng từ thì trả lại, chưa chọn cấp. | Đã xác nhận. |
| REQ-APP-003 v1.0 | Phiếu đủ điều kiện: dưới 20 triệu đến trưởng bộ phận, từ 20 triệu đến giám đốc. | Đã xác nhận theo CNF-01. |
| REQ-APP-003 v1.1 | Phiếu đủ điều kiện: dưới 20 triệu đến trưởng bộ phận, trên 20 triệu đến giám đốc. | Gắn cùng CNF-01 vì người sửa coi chỉ đổi câu chữ; chỉ mục hiển thị đây là bản mới nhất. |
| REQ-APP-004 v1.0 | Gửi email cho mọi người với mọi thay đổi trạng thái. | Nguồn SRC-INT-01; ghi đã duyệt theo CNF-02. |
| REQ-APP-005 v1.0 | Báo cáo chờ bằng quyết định cuối trừ tạo; dùng cấp hiện tại làm cấp lần đầu. | Nguồn SRC-DATA-01; ghi đã xác nhận theo CNF-03. |

Các bản ghi xác nhận:

| Mã | Nội dung thực sự được xác nhận |
|---|---|
| CNF-01 | Chủ quy trình theo SRC-GOV-01 xác nhận REQ-APP-001 v1.0, REQ-APP-002 v1.0 và REQ-APP-003 v1.0 về thứ tự/ngưỡng. Tiêu chí chứng từ chi tiết vẫn cần làm rõ trước tự kiểm tra đầy đủ. |
| CNF-02 | Mai xác nhận bản ghi SRC-INT-01 phản ánh đúng trải nghiệm và mong muốn của mình. Chưa được giao quyền phê duyệt chức năng cho mọi người. |
| CNF-03 | Kỹ thuật xác nhận những trường đã thấy trong mẫu SRC-DATA-01. Chưa xác nhận nghĩa phép đo, dữ liệu lịch sử hoặc yêu cầu báo cáo. |

Hai ca dự thảo, chưa chạy thực tế:

| Ca | Đầu vào | Mong đợi đang ghi | Liên kết |
|---|---|---|---|
| TC-03 | 20.000.000 đồng, đủ chứng từ. | Trưởng bộ phận. | REQ-APP-003 v1.1. |
| TC-04 | 19.999.999 đồng, đủ chứng từ. | Trưởng bộ phận. | REQ-APP-003 v1.0. |

Ngoài ra, một dòng cũ REQ-APP-009 về xuất dữ liệu đã bị hủy. Nhóm định dùng lại mã này cho một yêu cầu gửi thông báo mới không liên quan; chưa có nguồn hoặc quyết định cho việc đó.

### 8.2. Yêu cầu

1. Chỉ ra những liên kết nguồn/xác nhận không hỗ trợ nội dung hiện đang ghi.
2. Sửa tình trạng từng yêu cầu mà không tự gán quyền hoặc quyết định chưa có.
3. Lập một hồ sơ REQ-APP-003 hiện hành theo quy tắc, giữ lịch sử v1.1 và ghi việc cần làm.
4. Sửa mong đợi TC-03, nêu các liên kết và phiên bản cần kiểm tra lại.
5. Giải thích vì sao TC-04 có đáp án đúng chưa chứng minh mọi yêu cầu chọn cấp đúng.
6. Đề xuất cách xử lý mã REQ-APP-009 và cách ghi khi yêu cầu mới được tách từ nội dung cũ.
7. Ghi ba câu hỏi mở với đầu mối và mốc trước quyết định phụ thuộc.

## 9. Tự đối chiếu

### 9.1. Xác nhận phải khớp nội dung và phiên bản

| Mục | Kết luận | Cách cập nhật |
|---|---|---|
| REQ-APP-001/002 v1.0 | CNF-01 hỗ trợ phần thứ tự được nêu, có giới hạn chứng từ. | Giữ nguồn và điều kiện, không ghi toàn bộ tiêu chí tự kiểm tra đã chốt. |
| REQ-APP-003 v1.0 | CNF-01 xác nhận đúng phần ngưỡng trong phạm vi quyền được giao. | Có thể giữ là bản đã xác nhận về phần này theo dữ kiện bài, cùng nguồn/quyền. |
| REQ-APP-003 v1.1 | CNF-01 không áp dụng; “trên” thay nghĩa và bỏ mốc. | Ghi bản đề nghị/ghi sửa sai chưa được chấp thuận, không dùng như bản có hiệu lực; đối chiếu và xử lý theo cơ chế. |
| REQ-APP-004 | Nguồn bị suy rộng; CNF-02 chỉ xác nhận lời kể của Mai. | Ghi phương án/dự thảo; làm rõ nhu cầu, người nhận, sự kiện, kênh và người có quyền. |
| REQ-APP-005 | Mẫu dữ liệu chưa chứng minh phép đo; CNF-03 bị mở rộng. | Giữ câu hỏi về định nghĩa và nguồn; chưa coi yêu cầu báo cáo được xác nhận. |

Nguồn rõ không chữa được suy luận sai; có người ký không chữa được khác phiên bản hoặc phạm vi. Mỗi liên kết cần kiểm tra điều nó thật sự hỗ trợ.

### 9.2. Hồ sơ REQ-APP-003 và ca biên

Theo dữ kiện bài, bản v1.0 có nội dung đúng và xác nhận tương ứng. Cần cập nhật chỉ mục để người dùng biết đó là bản đã xác nhận trong phạm vi; giữ v1.1 như bản có vấn đề cần xử lý, không xóa để làm mất dấu vết.

Hồ sơ nên liên kết SRC-RULE-01 v1.0/BR03, quan hệ với hai điều kiện tiền và chứng từ, CNF-01 cùng SRC-GOV-01, và các ca sát dưới/đúng mốc. Lý do là đưa phiếu đủ điều kiện đến đúng trách nhiệm theo ngưỡng, chưa phải bảo đảm tự động giảm một tỷ lệ chờ.

TC-03 phải kỳ vọng **giám đốc**. Cần sửa liên kết về nội dung đúng hoặc phiên bản sửa được xác nhận theo cơ chế; kiểm tra đặc tả, bảng quyết định, phiếu phát triển và ca nào đã dựa vào v1.1. Một sửa lỗi câu chữ có tác động nghĩa vẫn cần truy vết phần đã sử dụng.

TC-04 đúng cho một đầu vào dưới ngưỡng. Nó chưa kiểm tra đúng 20 triệu, tiền không nguyên/không dương hoặc thiếu chứng từ. Hai ca chưa chạy là đầu vào phân tích, chưa được ghi như bằng chứng phần mềm đã đạt.

### 9.3. Mã bị hủy và tách yêu cầu

Giữ REQ-APP-009 với trạng thái hủy và lý do/nguồn lịch sử. Yêu cầu gửi thông báo mới dùng mã mới, với nguồn và quyết định riêng. Không sửa tên rồi để các ca hoặc quyết định cũ trỏ nhầm sang hành vi mới.

Nếu nội dung mới thật sự được tách từ một yêu cầu cũ, dùng quan hệ tách/phân rã theo quy ước, giữ phiên bản gốc và phân bổ nguồn/ca theo đúng phần. Trong dữ kiện đang có, xuất dữ liệu và gửi thông báo không có quan hệ dẫn xuất được chứng minh; không tự tạo liên kết chỉ vì muốn dùng lại số.

### 9.4. Câu hỏi mở

| Mã | Nội dung | Người tham gia và mốc |
|---|---|---|
| Q-DOC | Tiêu chí đủ, quyền xác nhận và nguồn kết quả chứng từ là gì? | BA phối hợp người kiểm tra/chủ quy tắc; trước chốt phần tự kiểm tra và quyền thao tác. |
| Q-NOTI | Người dùng cần biết sự kiện nào, kênh nào và ai được nhận? | Mai, các bối cảnh người dùng liên quan, chủ quy trình, kỹ thuật; trước phê duyệt hành vi thông báo. |
| Q-METRIC | Đo khoảng nào, nguồn cấp đầu và bắt đầu xử lý ở đâu? | Chủ chỉ số, dữ liệu, vận hành, kỹ thuật; trước chốt báo cáo và đường cơ sở. |

Cần thêm người theo dõi cụ thể theo phân công. Việc gửi hỏi chưa hoàn tất; đóng mục khi có bằng chứng đủ, đúng quyền và những liên kết đã được cập nhật. Phần không thể trả lời trong kỳ phải giữ tác động và mốc quyết định tiếp theo.

## 10. Truy vết yêu cầu đo lường đến dữ liệu đúng nghĩa

Với phiếu chi, có thể đề xuất để chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Nguồn yêu cầu đo chờ/sai cấp là dữ kiện của bài; công thức chi tiết là định nghĩa đề xuất. Cần giữ đúng mức đó trong hồ sơ nguồn và xác nhận, không gán như lời trích của người dùng.

Cần thống nhất giờ liên tục hay giờ làm việc, quan hệ phiếu–lượt, gửi lại, phiếu còn chờ và dữ liệu thiếu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Mẫu số bằng 0 thì không có tập đánh giá, không tự là sai cấp 0%.

Mỗi trường hoặc sự kiện dùng tính chỉ số nên truy lại được nguồn và nghĩa. Cấp hiện tại không tự là cấp lần đầu; quyết định cuối không tự là bắt đầu xử lý. Thiếu nguồn thì chưa tính được theo định nghĩa tương ứng, phải ghi giới hạn hoặc trình cách đo thay thế có tên/ý nghĩa phù hợp.

Một xác nhận về cấu trúc dữ liệu không thay cho xác nhận ý nghĩa chỉ số hoặc kết luận giá trị. Chủ sở hữu nội dung, người kiểm tra nguồn và người quyết định kết quả có thể khác nhau, cần giữ rõ trong các liên kết.

## 11. Dùng cùng cơ chế ở các tình huống khác

### Hoàn tiền

Đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Phải phân biệt mã yêu cầu nghiệp vụ với mã lần nhận, giao dịch và yêu cầu phần mềm trong sổ đặc tả.

REQ trong sổ nói phần mềm cần xử lý bản gửi lại ra sao; mã yêu cầu hoàn trong dữ liệu nói đến đối tượng giao dịch cụ thể. Không dùng cùng một nhãn “request” không giải thích để trộn hai loại. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng; cần nguồn giao dịch để chứng minh, không chỉ ba thông điệp nhận được.

### Fit–Gap và nhà cung cấp

Fit–Gap hai CRM cần mã nhu cầu/yêu cầu, bằng chứng đáp ứng theo từng phương án và người xác nhận đúng nội dung. Tuyên bố của bên trình diễn và kết quả đã kiểm chứng phải có trạng thái khác nhau.

Lựa chọn nhà cung cấp dùng ba hồ sơ độc lập với Fit–Gap. Ghi mã điều kiện, mã hồ sơ, bằng chứng và người đủ quyền xác nhận trước chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại; không để liên kết đến một tài liệu quảng bá được hiểu thành đã đạt điều kiện. Không dùng mã giống nhau để ngụ ý hai bộ bài là cùng đối tượng.

### API giao hàng

Sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Mã yêu cầu phần mềm cần liên kết đến hợp đồng giao diện/quy tắc trạng thái theo phiên bản, còn mã sự kiện là dữ liệu để kiểm chứng ca cụ thể.

Người cung cấp nhật ký xác nhận nguồn đã cung cấp, chưa tự có quyền đổi trạng thái nghiệp vụ hoặc cam kết trách nhiệm bên khác. Muốn kết luận thiếu cần nguồn kỳ vọng cùng điều kiện chờ; trách nhiệm khôi phục phải có căn cứ và xác nhận đúng bên. Một đường dẫn “theo API đối tác” chưa đủ để truy vết nghĩa và quyền.

## 12. Bàn giao một yêu cầu có thể lần theo

Trước bàn giao, thử từ một mã ca đi về đúng yêu cầu/phiên bản, nguồn và xác nhận; rồi từ nguồn đi tới những mô hình, yêu cầu và ca bị ảnh hưởng. Nếu không làm được, cần sửa liên kết, tên, phiên bản hoặc phạm vi trước khi người khác dựa vào nội dung.

Trong hồ sơ năng lực BA, có thể lưu một hồ sơ yêu cầu, bản ghi xác nhận và ví dụ sửa liên kết sai phiên bản bằng dữ liệu giả lập. Sản phẩm này cần cho thấy ai đã xác nhận điều gì và vì sao nội dung được dùng, không chỉ có nhiều mã trong một bảng truy vết.