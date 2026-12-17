# Cập nhật đặc tả khi giải pháp được làm rõ qua thử nghiệm

## 1. Mục tiêu: đưa hiểu biết mới về đúng nơi cần dùng

Nhóm thử một nguyên mẫu và thấy người nộp tưởng “đã tải tệp” nghĩa là phiếu đã đủ chứng từ. Trong một phép thử tích hợp khác, kỹ thuật phát hiện nguồn chỉ trả thông tin có tệp, chưa có kết quả xác minh. Nếu chỉ sửa nhãn trên màn hình, đặc tả API vẫn có thể tiếp tục dùng dữ kiện đó để chọn cấp. Nếu sửa luôn quy tắc thành “có tệp là đủ”, nhóm lại thay yêu cầu theo giới hạn của giải pháp.

Cập nhật đặc tả sau thử nghiệm là đưa hiểu biết có căn cứ vào hành vi, dữ liệu, mô hình, hợp đồng và tiêu chí cần dùng tiếp. Nó cần giữ rõ điều đã quan sát, điều còn là giả thuyết, quyết định đã có và phần chưa được chứng minh. Bài tập trung vào mạch công việc này, không coi mọi kết quả thử là lệnh đổi yêu cầu.

Sau bài này, bạn có thể:

- phân biệt quan sát, diễn giải, quyết định và thay đổi đặc tả;
- chọn kết luận tương xứng với loại thử, phiên bản và phạm vi;
- tách làm rõ đặc tả, sửa lỗi thực thi, đổi thiết kế và đổi nhu cầu/phạm vi;
- viết chênh lệch trước–sau có nguồn và điều kiện;
- cập nhật các mô hình, hợp đồng, ca, số đo và hướng dẫn liên quan;
- giữ phiên bản, expected độc lập và lịch sử bằng chứng;
- kiểm tra lại phần bị ảnh hưởng và theo dõi điều chưa rõ;
- chuẩn bị cách áp dụng cho hồ sơ mới, đang mở và lịch sử.

**Quy ước:** mọi mã, nguyên mẫu, bản dựng, tập thử, quan sát, quyết định và số liệu bổ sung trong bài là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận đã thử hoặc cập nhật một hệ thống thật. Dữ kiện bắt buộc của luồng phiếu được nêu ở mục 4. Các ca hoàn tiền, CRM, nhà cung cấp và API giao hàng độc lập với nhau và với luồng phiếu.

## 2. Thử nghiệm tạo bằng chứng, không tự tạo yêu cầu mới

### 2.1. “Thử” có thể trả lời nhiều loại câu hỏi

Trong bài, thử nghiệm được dùng theo nghĩa rộng của hoạt động thu bằng chứng có câu hỏi và phạm vi rõ. Không phải mọi hoạt động thử đều là thí nghiệm thống kê hoặc A/B test.

| Loại hoạt động | Câu hỏi có thể trả lời | Chưa tự chứng minh |
|---|---|---|
| Thử nhiệm vụ trên nguyên mẫu | người tham gia hiểu trạng thái, tìm hành động và hoàn thành nhiệm vụ ra sao? | backend, quyền, tác vụ, số dư hoặc nguồn dữ liệu thật đã đúng |
| POC/thử kỹ thuật có giới hạn | cơ chế/hợp đồng có thực hiện được trong điều kiện đã thử không? | mọi trường hợp, tải, người dùng và vận hành đều phù hợp |
| Thử tích hợp | dữ kiện qua các thành phần và tác động có khớp hợp đồng/chuẩn không? | nhu cầu, cách sử dụng và giá trị đã được xác nhận toàn bộ |
| Kiểm thử theo ca chuẩn | actual trên bản/phạm vi cụ thể có khớp expected có căn cứ không? | mọi miền/kênh/phiên bản đều đúng hoặc expected tự nó đã đúng |
| Thử vận hành có giới hạn | sử dụng thật trong phạm vi được phép cho kết quả, công sức hỗ trợ và vấn đề gì? | mọi đơn vị hoặc điều kiện khác sẽ có cùng kết quả |
| Phân tích số liệu sau thay đổi | kết quả nào được quan sát theo định nghĩa/tập đã chọn? | thay đổi là nguyên nhân nếu thiếu thiết kế so sánh và dữ liệu phù hợp |

Một nguyên mẫu có thể có logic thử hoặc chỉ gán sẵn trạng thái. Ghi điều đó trước khi diễn giải. Bốn người tự hoàn thành một nhiệm vụ không thành bằng chứng rằng API ngăn tạo việc trùng; một POC trả đúng trường chưa cho biết người dùng hiểu thông báo.

GOV.UK mô tả nguyên mẫu như phương tiện khám phá, thử và sửa ý tưởng, từ phác thảo tới dạng có mã; mã nguyên mẫu không tự đạt điều kiện dùng thật. Bài tham khảo nguyên tắc phân biệt phạm vi học với phạm vi thực thi, không áp các mốc hoặc công cụ riêng của GOV.UK cho tình huống nội bộ. Xem [GOV.UK — Making prototypes](https://www.gov.uk/service-manual/design/making-prototypes).

### 2.2. Bốn lớp thông tin cần giữ riêng

| Lớp | Ví dụ giả lập | Cần tránh |
|---|---|---|
| Quan sát | người tham gia nói “tôi tưởng tải tệp xong là đã đủ” sau khi đọc nhãn | đổi lời nói thành kết luận mọi người dùng đều hiểu như vậy |
| Diễn giải/giả thuyết | nhãn có thể làm người dùng hiểu sai thời điểm đủ điều kiện | coi một lời giải thích là nguyên nhân duy nhất đã chứng minh |
| Quyết định | chọn thử nhãn/trạng thái tách tải tệp và xác minh trong vòng tiếp | ghi như đã chọn thay đổi nguồn, chính sách và mở cho mọi đơn vị |
| Đặc tả cập nhật | tải tệp chỉ cập nhật trạng thái tệp; kết quả đủ do nguồn xác minh được xác nhận cung cấp | tự dùng một trường có tệp như chứng nhận FULL để hợp với giải pháp |

Quan sát có thể đủ để sửa một phần nội dung thử, chưa đủ cho một thay đổi nghiệp vụ lớn. Khi chuẩn đã rõ và actual sai, kết quả thử có thể tạo việc sửa lỗi, không cần đổi yêu cầu đúng. Khi nhu cầu mới xuất hiện, ghi nó như đề nghị cần làm rõ và phân tích, không tự lẫn vào một sửa nhỏ.

### 2.3. Các kết quả hợp lệ khác ngoài sửa đặc tả

Sau thử, nhóm có thể:

- giữ đặc tả và sửa thực thi/nguyên mẫu vì nó trái chuẩn;
- làm rõ đặc tả vì người thực hiện đang phải đoán;
- sửa thiết kế nhưng giữ mục tiêu/quy tắc;
- bổ sung hoặc đổi phạm vi theo quyết định có quyền;
- thử tiếp vì bằng chứng chưa trả lời câu hỏi;
- giữ nguyên với căn cứ và giới hạn;
- bỏ một hướng không phù hợp, giữ kết quả học và trách nhiệm với phần đang dùng.

Không bắt mọi thử nghiệm tạo một tính năng mới. Cũng không đánh giá thử thất bại chỉ vì nó khiến nhóm không xây phương án đã dự định. Giá trị nằm ở quyết định tốt hơn trong phạm vi và điều kiện đã biết.

## 3. Chuẩn bị để kết quả thử có thể truy ngược

### 3.1. Bản ghi hoạt động thử

Mẫu **đề xuất**:

```text
experimentId hoặc testId:
Câu hỏi, giả thuyết và quyết định cần hỗ trợ:
Nhu cầu/requirementId@version, nguồn và chuẩn đã biết:
Đối tượng thử: prototype/contract/build@version:
Phạm vi, người/nhóm, dữ liệu, môi trường và thời kỳ:
Phần thật / mô phỏng / gán sẵn / bị loại trừ:
Phương pháp, nhiệm vụ/ca, expected hoặc tiêu chí quan sát:
Quan sát/actual và bằng chứng liên kết:
Trợ giúp, lỗi công cụ/nguyên mẫu, sai kịch bản và dữ liệu thiếu:
Diễn giải, cách giải thích khác và giới hạn:
Đề xuất hành động, câu hỏi còn mở và người nhận:
```

Không phải mỗi buổi cần biểu mẫu dài. Nhưng nếu không biết người dùng thử bản nào hoặc field nguồn có nghĩa gì trong phiên bản nào, một ghi chú “đã xác nhận” rất khó dùng làm căn cứ cập nhật. Nếu chưa có kết quả thực, giữ trạng thái chưa chạy/chưa thu bằng chứng; không tạo actual để điền đủ bảng.

### 3.2. Giữ expected trước khi xem actual

Với kiểm thử có chuẩn, expected phải từ nguồn hoặc quyết định xác nhận, không lấy actual hiện tại điền lại. Một test xanh có expected sai không chứng minh yêu cầu đạt. Nếu trong lúc thử phát hiện chuẩn chưa đủ nghĩa, ghi câu hỏi và phạm vi chưa thể kết luận; đừng chọn một kết quả bất kỳ cho xong.

Thử khám phá nhu cầu hoặc tương tác không cần dự đoán trước mọi đường người dùng sẽ đi. Cần mục tiêu nhiệm vụ, điều kiện, cách ghi quan sát và câu hỏi. Đừng đánh trượt người dùng chỉ vì họ đi khác đường tác giả nghĩ mà vẫn hoàn tất đúng công việc.

### 3.3. Quyền và trách nhiệm theo phần việc

BA nối bằng chứng với nguồn, hành vi, quyết định và các đối tượng liên quan. Người thiết kế làm rõ thay đổi tương tác; người xây xác nhận hợp đồng/thực thi; QA đối chiếu chuẩn/actual và phạm vi kiểm chứng; nghiệp vụ/bên nguồn xác nhận nghĩa dữ kiện/quy tắc; vận hành/dữ liệu đối soát trạng thái và mốc.

Sửa diễn đạt, liên kết hoặc ca theo chuẩn đã rõ có thể tiến hành trong quyền được giao, rồi kiểm tra phù hợp. Nếu thay nhu cầu, chính sách, phạm vi hoặc cam kết ngoài quyền, cần đúng người quyết định phần đó. Không coi một cuộc thử có người dùng hay một chuyên gia đồng ý là tự có quyền đổi mọi yêu cầu.

## 4. Tình huống phiếu: điều đã biết và gói thử giả lập

### 4.1. Quy tắc bắt buộc được giao

Dùng đúng dữ kiện giả lập:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác chỉ định cá nhân, phê duyệt xong hoặc thanh toán.

Trong bài, FULL nghĩa đã xác minh đủ theo danh mục áp dụng; MISSING nghĩa thiếu. Có tệp chưa tự là FULL. UNKNOWN/rỗng/lỗi nguồn chưa được dữ kiện gốc quy định đầy đủ; bài **đề xuất** giữ để xác minh và chưa chọn cấp. Cách xử lý cụ thể cần nguồn xác nhận khi áp dụng.

### 4.2. Bản trước thử có chỗ chưa rõ

Giả lập `SPEC-P@0.4` cho một loại phiếu tại A, có biểu mẫu và API. Đây là **bản nháp có chủ đích để luyện**, chưa được coi là đủ điều kiện sử dụng:

| Mã/vị trí | Nội dung hoặc tình trạng trước thử |
|---|---|
| R-UPLOAD | “Tải tệp thành công thì hiển thị đủ chứng từ.” |
| R-DOC | thiếu chứng từ phải bổ sung trước chọn cấp; chưa mô tả nguồn đủ/thiếu cụ thể |
| R-LEVEL | giữ dưới/từ 20 triệu như nguồn; ca T-BORDER lại ghi 20000000/FULL → trưởng bộ phận |
| R-SUBMIT | “Gửi thành công tạo một phiếu”; chưa rõ mất phản hồi/gửi lại theo mã nào |
| R-STATUS | nguyên mẫu dùng nhãn “Hoàn tất” ngay sau chọn cấp |
| R-MEASURE | yêu cầu đo chờ/sai cấp có nguồn; chi tiết beginTime, cấp lần đầu và log thiếu còn mở |

Các mã chỉ là đối tượng trong tình huống học. Không có tài liệu nguồn thật nào được ngụ ý đã tồn tại ngoài dữ kiện được giao.

### 4.3. Bằng chứng thử giả lập, không phải hoạt động đã diễn ra

| Mã | Hoạt động giả lập | Quan sát/actual giả lập | Giới hạn |
|---|---|---|---|
| EX-UI | sáu người làm nhiệm vụ trên P-FLOW@1; không có backend | bốn tự tìm đúng đường bổ sung, hai cần gợi ý; một người hiểu nhãn “Hoàn tất” là đã được duyệt | nhóm nhỏ/nhiệm vụ cụ thể; không chứng minh tỷ lệ toàn tập, tác vụ hoặc giảm chờ |
| EX-SOURCE | đối chiếu hợp đồng và mẫu của dịch vụ S@1 | hasAttachment chỉ biểu diễn có tệp; không có trường/kết quả xác minh danh mục được chứng minh | dữ kiện về nguồn/phiên bản đang xét, không tự chứng minh mọi nguồn |
| EX-RETRY | thử tích hợp trên B1 trong môi trường thử với một mã yêu cầu gửi lại sau mất phản hồi | có hai tác vụ được tạo cho cùng ý định thử | bằng chứng lỗi trong phạm vi ca/bản thử; chưa có số hồ sơ thật bị ảnh hưởng |
| EX-BORDER | chạy ca T-BORDER trên B1, expected và actual đều là trưởng bộ phận tại 20000000/FULL; báo cáo ghi PASS | expected trái nguồn dù actual khớp nó | nhãn xanh không chứng minh R-LEVEL đạt; cần sửa ca và xác minh thực thi |
| EX-DATA | đối soát dữ liệu thử để lập phép đo | beginTime chưa rõ nghĩa; không giữ đủ log cấp lần đầu cho một số phiếu | chưa đủ kết luận chỉ số toàn tập hoặc rằng phương án làm chờ tăng/giảm |

Sáu người, B1, S@1 và mọi kết quả trong bảng đều **giả lập**. Không đặt chúng thành bằng chứng thực trong báo cáo dự án. Chúng đủ để luyện lựa chọn hành động: có việc cần sửa nội dung, có việc cần sửa lỗi, có việc còn phải xác nhận nguồn.

### 4.4. Nhiệm vụ trước khi đọc hướng dẫn xử lý

Với mỗi EX, lập bốn cột: điều quan sát được, điều chưa biết, loại hành động và phần đặc tả/liên kết cần xem. Viết một kết luận không vượt bằng chứng. Chỉ ra điều không được đổi dù kết quả thử gây bất tiện. Phần sau là hướng dẫn; bài tập mở rộng và tự đối chiếu được tách tại mục 11–12.
## 5. Phân tích kết quả trước khi sửa yêu cầu

### 5.1. Chọn đúng loại hành động

| Phát hiện | Hành động chính đề xuất | Điều không được làm |
|---|---|---|
| EX-UI: nhãn khiến người tham gia hiểu đã duyệt | sửa/thử tiếp nội dung trạng thái và đường bổ sung; giữ giả thuyết nguyên nhân | coi một người hiểu sai là mọi người đều sai, hoặc đổi quy tắc duyệt để nhãn thành đúng |
| EX-SOURCE: có tệp không chứng minh đủ | sửa giả định/ánh xạ trong R-UPLOAD, làm rõ cơ chế xác minh và nguồn R-DOC | đổi FULL thành “có tệp” chỉ vì dịch vụ hiện thiếu dữ kiện |
| EX-RETRY: hai tác vụ cho cùng ý định thử | đối chiếu định danh/hợp đồng và kỳ vọng tác động, làm rõ đặc tả, sửa thực thi nếu không khớp | cho mỗi lần gửi thành ý định mới hoặc kết luận mọi ca đều trùng từ một ca thử |
| EX-BORDER: PASS dựa trên expected sai | giữ chuẩn R-LEVEL, sửa ca theo nguồn và xác minh/sửa thực thi | sửa R-LEVEL thành trưởng bộ phận cho đúng 20 triệu để giữ test xanh |
| EX-DATA: mốc/lịch sử chưa đủ | xác nhận định nghĩa, bổ sung hợp đồng/log/ca/truy vấn cần cho phép đo | tự điền timestamp hoặc cấp mong đợi thành cấp thực |

Một thay đổi có thể cần nhiều hành động liên kết. EX-SOURCE ảnh hưởng cách biểu đạt, thiết kế và kế hoạch tích hợp; nếu hệ thống thật đã dùng ánh xạ sai, còn cần xử lý thực thi và phần ảnh hưởng. Dữ kiện học tập không cho phép khẳng định tác động thật đã xảy ra.

### 5.2. Đối chiếu cùng đối tượng và cùng điều kiện

Trước khi kết luận có lỗi/mâu thuẫn, xác nhận:

- bản nguyên mẫu/ca/hợp đồng/bản dựng nào được dùng;
- dữ kiện nào có mặt và nghĩa FULL đã được xác nhận ở đâu;
- hai lần gửi có cùng ý định theo hợp đồng hay là hai yêu cầu độc lập;
- hai bản ghi là lịch sử nhận hay hai tác vụ có tác động thực;
- điều đã quan sát thuộc thiết kế, phản hồi, dữ liệu lưu hay hành động ngoài hệ thống;
- trợ giúp, lỗi công cụ hoặc nhánh chưa dựng có làm thay đổi kết quả không.

Với EX-RETRY, hai dòng log nhận có thể là dấu vết hợp lệ của hai lần mạng gửi, không tự là hai tác vụ. Bảng giả lập đã nêu hai tác vụ cho cùng ý định; trước khi sửa sản phẩm thật vẫn cần xác minh loại bản ghi và contract xác định ý định/tác động được phép. Nếu contract đã rõ phải chỉ có một tác vụ, xử lý như lỗi. Nếu còn mơ hồ, có việc làm rõ đặc tả và quyết định thiết kế, chưa lấy actual làm chuẩn.

Với EX-BORDER, chuẩn từ dữ kiện bài đã rõ. Không cần hỏi lại người dùng họ thích cấp nào để sửa expected. Nếu một đề nghị thay chính sách thật sự xuất hiện, ghi riêng nguồn/quyền/hiệu lực và phân tích tác động; dữ kiện bài không cho phép thay ngưỡng.

### 5.3. Đừng chuyển mọi vấn đề thành tính năng mới

Nhóm có thể đề nghị thêm một màn hình kiểm tra nữa để xử lý việc người dùng tưởng đã duyệt. Trước hết xem nhãn hiện tại, thông tin bước tiếp và thời điểm hiển thị đã có giúp hiểu đúng chưa. Một sửa nội dung nhỏ có thể là ứng viên tốt hơn, nhưng phải được kiểm tra theo nhiệm vụ.

Nguồn thiếu trạng thái xác minh có thể cần nguồn khác hoặc bước người xác minh, không chỉ một nhãn màn hình. Một số mốc không được ghi có thể cần thay hợp đồng/sự kiện, không phải thêm biểu đồ. Phân tích nguyên nhân và ranh giới quyết định giúp tránh đặc tả phình to mà vấn đề chính vẫn còn.

Nếu cần thử thêm, nêu câu hỏi cụ thể, cách thu bằng chứng, người nhận và quyết định sau thử. Không kéo dài vô hạn bằng một task “nghiên cứu tiếp”; cũng không chọn thiết kế theo một con số thiếu phạm vi chỉ vì sắp hết sprint.

## 6. Viết chênh lệch trước–sau đủ để người khác thực hiện

### 6.1. Thẻ cập nhật đặc tả

Mẫu **đề xuất**:

```text
changeId / evidenceId liên quan:
requirement/design/contractId@version và vị trí trước:
nguồn/chuẩn, nhu cầu và phạm vi:
điều học được, giới hạn và phần chưa rõ:
loại hành động và lý do:
nội dung sau đề xuất hoặc đã được chọn:
phần giữ nguyên và phần loại trừ:
người xác nhận nội dung/quyết định theo quyền:
đối tượng liên quan phải xem, người cập nhật:
ca/quan sát/bằng chứng để xác nhận bản sửa:
hiệu lực, hồ sơ chuyển tiếp và điều kiện xem lại:
```

Giữ nội dung sau ở trạng thái đề xuất nếu chưa có quyết định/nguồn cần thiết. Có thể ghi một bản yêu cầu đủ rõ cho thiết kế/thử tiếp, chưa phải quyền mở cho hồ sơ thật. Mức chi tiết phụ thuộc mục đích, nhưng không để người nhận tự đoán điều kiện nghiệp vụ quan trọng.

### 6.2. EX-UI: tách trạng thái và lời giải thích

Bản trước giả lập:

> “Sau khi chọn cấp, hiển thị Hoàn tất.”

Nội dung sau **đề xuất cần thử tiếp**:

> “Khi phiếu đủ điều kiện đã được đưa vào hàng đợi của cấp được chọn, hiển thị trạng thái cho biết đang chờ người được phân công bắt đầu xử lý. Phân biệt việc tiếp nhận/chọn cấp với kết quả phê duyệt cuối cùng và thanh toán. Nếu phiếu cần bổ sung, nêu việc cần làm tiếp và đường bổ sung gắn với hồ sơ theo cơ chế định danh được xác nhận.”

Tên nhãn chính xác, cách bố trí và việc có hiện cấp cho vai trò người nộp hay không cần xem nhu cầu/phạm vi quyền. Đừng đưa mọi chi tiết kỹ thuật lên màn hình. Có thể thử nhãn “Đang chờ xử lý tại cấp giám đốc” trong bối cảnh phù hợp thay cho “Hoàn tất”, nhưng chưa khẳng định nhãn đó đã giải quyết vấn đề cho mọi nhóm.

Tiêu chí kiểm tra tương tác **đề xuất**:

- người tham gia nhận ra chưa có kết quả duyệt cuối;
- biết việc nào họ còn phải làm và việc nào đang chờ bên khác;
- tìm được hành động bổ sung cho hồ sơ, không bị thiết kế buộc tạo mới;
- ghi người tự hoàn thành, người cần trợ giúp và lý do chưa rõ.

Tiêu chí sản phẩm riêng: nhãn được hiển thị đúng với trạng thái thật, dữ kiện/hàng đợi/tác vụ đúng theo hợp đồng. Quan sát hiểu trên nguyên mẫu chưa chứng minh các điều đó. Nếu nguyên mẫu chuyển cảnh bằng tay, ghi rõ chuyển cảnh không tạo việc thật.

### 6.3. EX-SOURCE: tách trạng thái tệp và kết quả xác minh

Bản trước giả lập:

> “Tải tệp thành công thì FULL.”

Nội dung sau **đề xuất cho R-UPLOAD/R-DOC**:

> “Tải tệp thành công chỉ ghi nhận trạng thái tệp theo hợp đồng. Kết quả chứng từ đủ/thiếu phải đến từ cơ chế xác minh danh mục đã được xác nhận cho loại phiếu/phạm vi đó. Sau khi tiền đạt, nếu thiếu thì trả bổ sung và chưa chọn cấp/tạo việc duyệt. Chỉ dùng kết quả đã xác minh đủ để đi vào quyết định chọn cấp. Với dữ kiện chưa rõ hoặc nguồn lỗi, chưa chọn cấp theo đề xuất giữ để xác minh; cách xử lý chi tiết phải được xác nhận.”

Phần tiền/chứng từ/cấp có nguồn ở mục 4.1. Cơ chế xác minh, danh mục, trách nhiệm, mã phản hồi và nhánh chưa rõ là chi tiết cần nguồn/quyết định. Không trình bày chúng như đã có trong hợp đồng S@1.

Các lựa chọn **đề xuất để phân tích**:

- nguồn bổ sung một kết quả xác minh đủ nghĩa, có phiên bản, trách nhiệm và hành vi lỗi;
- giữ bước người xác minh có quyền/công suất/ghi vết phù hợp;
- thử thêm hoặc thu hẹp phần tích hợp mới, trong khi luồng ngoài phần mới có người chịu trách nhiệm.

Không mặc định phải xây cả hai cơ chế đầu. Nếu dịch vụ vẫn chỉ có hasAttachment, đổi tên trường thành verified không tạo ra kết quả xác minh thật. Cần ca có tệp nhưng thiếu giấy hoặc chưa được kiểm tra, đối chiếu dữ kiện nguồn và tác vụ không được đi tiếp.

### 6.4. EX-RETRY: đặc tả ý định, lịch sử nhận và tác động

Bản trước “gửi thành công tạo một phiếu” chưa giải thích mất phản hồi và gửi lại. Nội dung **đề xuất cần xác nhận**:

> “Xác định một ý định nộp/gửi lại bằng định danh và phạm vi được thống nhất. Lần gửi lại cùng ý định/nội dung phải trả hoặc cho tra được kết quả phù hợp mà không tạo thêm tác vụ duyệt ngoài ý định. Lưu các lần nhận để đối soát theo thiết kế. Cùng định danh nhưng nội dung khác hoặc kết quả chưa rõ phải có nhánh xử lý và người nhận được xác nhận.”

Đây là yêu cầu thiết kế bổ sung cho ví dụ phiếu, không phải schema/thuật toán khóa được dữ kiện gốc chỉ định. Cần làm rõ các trường nội dung có nghĩa, phạm vi duy nhất, thời gian lưu, trạng thái khi chưa kết luận và trách nhiệm giữa các hệ thống. Không dùng “cùng số tiền” làm bằng chứng cùng ý định.

Khi bổ sung làm thay dữ kiện hợp lệ, cần phân biệt lần gửi của cùng phiên bản với một lần nộp mới có liên kết lịch sử. Không tự chặn mọi thay đổi như trùng hoặc tạo một hồ sơ không liên quan. Nếu chỉ tắt nút trong lúc gửi, có thể giảm bấm lặp nhưng chưa chứng minh xử lý mạng/thiết bị gửi lại hoặc cạnh tranh đồng thời.

Bằng chứng kiểm tra lại gồm định danh/nội dung, kết quả ban đầu, lịch sử nhận, số tác vụ thực và trạng thái ở bản/kênh đã thử. Nếu bất đồng bộ, thống nhất nơi/khóa/điều kiện và thời hạn đối soát theo hợp đồng. Không nhìn ngay rồi kết luận không có tác vụ muộn; bài không tự đặt một số giây chung.

### 6.5. EX-BORDER: sửa ca và sản phẩm, giữ quy tắc đúng

R-LEVEL tiếp tục giữ “dưới 20000000 là trưởng bộ phận; từ 20000000 là giám đốc” cho phiếu đủ điều kiện. T-BORDER cần expected giám đốc ở đúng 20000000/FULL. Không cần thay nội dung quy tắc thành một chính sách mới.

Các việc liên quan **đề xuất**:

1. Ghi phát hiện expected sai và bản/lần chạy dùng nó; giữ lịch sử RUN cũ.
2. Cập nhật ca, nguồn chuẩn và phiên bản theo cách quản lý đang dùng.
3. Đối chiếu bảng quyết định/mã/ánh xạ dữ kiện để xác định actual sai ở đâu trong phạm vi thử.
4. Sửa phần thực thi được giao và kiểm tra lại đúng biên, ngay dưới/trên biên, cùng ca điều kiện tiền/chứng từ.
5. Đánh giá phần ảnh hưởng nếu có bằng chứng hệ thống đã dùng thật, chưa suy ra từ ca giả lập.

Không chỉ đổi nhãn báo cáo từ PASS thành FAIL rồi coi lỗi đã hết. Không chỉnh lại bản actual/lịch sử như thể hệ thống đã trả giám đốc ở lần cũ. Bằng chứng mới phải có ca/chuẩn đúng và bản dựng/lần chạy tương ứng.

### 6.6. EX-DATA: từ câu “đo được” tới một đặc tả kiểm tra lại được

Bổ sung **đề xuất** các thuộc tính: chỉ số phục vụ câu hỏi nào, tập/mẫu số nào, mốc đầu/cuối, đơn vị/múi giờ, trạng thái còn mở/chưa rõ, nguồn sự kiện, khóa nối và cách giữ lịch sử. Nghĩa beginTime phải được xác nhận từ hành động tạo mốc, không chỉ đổi tên trường cho giống đặc tả.

Giữ cấp lần đầu riêng với cấp hiện tại, dữ kiện/bản áp dụng và lý do thay đổi; xác định số log thiếu. Nếu nguồn mốc cũ không khôi phục được từ bằng chứng đáng tin, ghi chưa rõ/không có trong giai đoạn đó. Đừng điền ngày triển khai hoặc cấp mong đợi như dữ kiện lịch sử thật.

Có thể bắt đầu bằng một báo cáo tối thiểu có thể đối soát rồi làm hình thức dashboard sau. Nhưng dữ liệu gốc cần cho mục tiêu phải có trong phạm vi sử dụng; một màn hình đẹp không tạo lại được mốc chưa từng ghi. Mục 9 đưa ví dụ phép tính để làm rõ expected, chưa là báo cáo thực của EX-DATA.

## 7. Cập nhật cả bộ liên quan, với trạng thái từng phần

### 7.1. Từ phát hiện tới danh mục cập nhật

| Phát hiện | Những đối tượng cần xem | Ví dụ bằng chứng hoàn tất phần cập nhật |
|---|---|---|
| Hiểu nhầm Hoàn tất | yêu cầu trạng thái, nội dung, luồng/prototype, hướng dẫn và nhiệm vụ thử | bản sửa có nguồn/giả thuyết, quan sát vòng tiếp và giới hạn |
| Upload bị coi FULL | từ điển, R-UPLOAD/R-DOC, hợp đồng/ánh xạ, BPMN/DMN, ca, log và tập đủ điều kiện | nguồn xác minh/cách giữ chưa rõ được xác nhận, các nơi dùng cùng nghĩa |
| Gửi lại tạo thêm việc | yêu cầu định danh/lịch sử, hợp đồng, dữ liệu, luồng, tác vụ, hỗ trợ và ca | kỳ vọng tác động được xác nhận; bản thiết kế/sản phẩm được kiểm tra đúng phần |
| Ca biên có chuẩn sai | nguồn, R-LEVEL, bảng, ca/dữ liệu, thực thi/báo cáo kiểm thử và bản xuất | expected đúng, lịch sử được giữ, lần kiểm tra mới có actual/evidence phù hợp |
| Đo chưa đủ dữ liệu | định nghĩa chỉ số, hợp đồng sự kiện, log/khóa, truy vấn/ca, hướng dẫn diễn giải | mốc/tập/lịch sử đủ nghĩa, tính lại từ nguồn hoặc giữ giới hạn phần thiếu |

Các đối tượng là ứng viên, không phải mọi cái đều phải đổi chữ. Một bảng ngưỡng có thể giữ giá trị nhưng thêm liên kết/ca cho kênh mới. Ghi “đã xem, giữ nguyên vì …” khi có căn cứ; không coi chưa biết là không ảnh hưởng.

Ma trận truy vết giúp tìm quan hệ nhưng có thể thiếu link. Cùng người hiểu nghiệp vụ, thiết kế, tích hợp, QA và dữ liệu kiểm tra những phụ thuộc chưa được ghi. Một truy vấn không có chữ “chứng từ” vẫn có thể dùng tập FULL và bị ảnh hưởng bởi đổi nguồn.

NASA mô tả quản lý yêu cầu với việc đánh giá tác động, duy trì nguồn/truy vết và tính nhất quán giữa các mô tả khi thay đổi. Bài dùng nguyên tắc cập nhật liên quan và lưu căn cứ, không áp các hội đồng hay giai đoạn riêng của NASA cho nhóm nội bộ. Xem [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/).

### 7.2. Danh mục nhiệm vụ có người nhận

Mẫu **đề xuất** cho mỗi dòng:

```text
updateId → evidence/issue/decisionId:
artifactId@version/vị trí trước:
hành động sửa/thêm/thay thế/giữ/chưa rõ và lý do:
nội dung sau, phần giữ và câu hỏi còn mở:
người thực hiện, người xác nhận/kiểm tra theo vai trò:
phụ thuộc, bản/hiệu lực và phạm vi:
cách kiểm tra hoàn tất, bằng chứng và trạng thái:
```

Không có tên/ngày thực tế trong tình huống, nên ghi vai trò và thông tin cần chốt. “BA cập nhật hết” che việc nguồn/hợp đồng/quyền thuộc người khác; BA có thể điều phối liên kết, chưa tự xác nhận mọi quyết định.

Tách “đã có hướng xử lý”, “đã sửa đặc tả”, “đã kiểm tra nhất quán” và “đã thực thi đạt trong phạm vi”. Một câu trả lời chuyên gia chưa đóng mọi task cập nhật. Một gói đặc tả mới được gửi chưa chứng minh người nhận đã hiểu hoặc sản phẩm đã đổi.

### 7.3. Phiên bản và nội dung đã thử

Giữ phiên bản đã thử và nhật ký quan sát của nó; không thay liên kết EX-UI thành prototype mới nhất khiến người sau không xem lại được chỗ đã gây vấn đề. Mỗi đối tượng có thể có phiên bản khác nhau, miễn tổ hợp dùng cho phạm vi/bản dựng được ghi rõ.

Với yêu cầu vẫn giữ ý định, có thể giữ ID và tăng phiên bản theo quy ước. Tách/gộp yêu cầu cần quan hệ thay thế/nguồn rõ, không tái dùng mã cũ cho nội dung không liên quan. Bản đề xuất, bản được chọn và bản áp dụng không tự là một.

Ghi quyết định, nguồn/quyền, lý do, phần giữ/đổi, bằng chứng dùng và giới hạn. Nếu không chọn một thay đổi, giữ lý do và việc nào còn cần xử lý. Không xóa phát hiện để mọi bản trông đã luôn đúng.
## 8. Kiểm tra lại và áp dụng đúng phạm vi

### 8.1. Hai câu hỏi sau khi sửa đặc tả

**Bản sửa có giải quyết đúng điều học được không?** Đối chiếu nguồn, nghĩa, tính nhất quán và các liên kết. Với EX-SOURCE, không thể đóng chỉ bằng đổi nhãn trường; cần biết kết quả xác minh đến từ đâu. Với EX-UI, không thể gọi một cách viết dài hơn là dễ hiểu hơn nếu chưa có bằng chứng phù hợp.

**Giải pháp đã thực hiện bản sửa đúng chưa?** Chọn ca/phương pháp và actual ở tầng cần kết luận. Với EX-BORDER, ca đúng phải được thực hiện trên bản phù hợp. Với EX-RETRY, cần quan sát số tác vụ thực và trạng thái, không chỉ phản hồi. Không trộn hai câu hỏi thành một trạng thái Done.

Mẫu đối chiếu **đề xuất**:

| Mục | Trước sửa | Chuẩn/nội dung mới | Cách kiểm tra | Kết luận cần ghi |
|---|---|---|---|---|
| Tương tác | nguyên mẫu dùng Hoàn tất | nhãn/trạng thái được chọn để thử | nhiệm vụ trung lập, ghi thao tác/cách hiểu/trợ giúp | người dùng hiểu ra sao trong nhóm/nhiệm vụ/bản đã thử |
| Nguồn | hasAttachment bị dùng như FULL | kết quả xác minh đủ nghĩa hoặc bước người xác minh phù hợp | hợp đồng, dữ liệu phân biệt, walkthrough/trial xuyên luồng | phần đã xác nhận về nguồn và actual; còn giới hạn nào |
| Gửi lại | hai tác vụ cho cùng ý định thử | hợp đồng định danh và tác động được xác nhận | replay/mất phản hồi, khóa nối, log/tác vụ ở nơi đối soát | đạt/không khớp/chưa đủ kết luận cho ca/bản/kênh |
| Ngưỡng | expected và actual sai tại biên | 20000000/FULL → giám đốc | đúng biên, ngay dưới/trên, điều kiện trước cấp | kết quả thật theo chuẩn đúng và phần ảnh hưởng đã xử lý |
| Đo | mốc/lần đầu chưa đủ | định nghĩa, nguồn và cách giữ thiếu dữ liệu | ca số học, đối soát hồ sơ–log–truy vấn–báo cáo | tính được phần nào, số chưa biết, phạm vi kết luận |

Bảng này là kế hoạch kiểm tra, chưa xác nhận bất kỳ dòng nào đã đạt. Nếu một bằng chứng cũ được dùng lại, ghi vì sao phần đổi không làm mất giá trị của nó và nó hỗ trợ kết luận tới đâu. Không đổi nhãn B0 thành B1, không bắt mọi sửa chữ lặp mọi bài thử khi không có ảnh hưởng.

### 8.2. Thử lại theo câu hỏi, không chỉ theo thiết kế được ưa thích

Với nguyên mẫu, sửa rồi thử lại nhiệm vụ liên quan, giữ dữ liệu/điều kiện đủ tương đương để hiểu khác biệt. Nếu dùng lại người cũ, họ có thể đã học đường; nếu nhóm/nhiệm vụ/điều phối đổi, ghi điều đó. Không gọi chênh lệch trong một vòng nhỏ là hiệu quả thống kê khi chưa có thiết kế/dữ liệu phù hợp.

Với sản phẩm, chạy lại đúng ca đã để lọt lỗi và các phần liên quan có lý do. Sửa ánh xạ FULL có thể cần ca thiếu/chưa rõ, tiền sai và tác vụ, không chỉ một ca đủ. Nếu kiểm tra chỉ ở mức hàm, giữ kết luận mức hàm. Với lỗi/ngắt kết nối trong lần chạy, ghi trạng thái thực hiện; chưa tự coi đó là phản hồi nghiệp vụ đúng.

Chỉ mở rộng kiểm tra khi có thay đổi mới, lỗi hoặc bất định liên quan chưa được giải quyết. Không lặp vô hạn những kiểm tra đã đủ cho cùng bản/phạm vi chỉ để tạo thêm số liệu. Phần thiếu nguồn hoặc chuẩn cần được giải quyết đúng loại, không thay bằng nhiều lần chạy cùng một expected mơ hồ.

### 8.3. Kết luận sẵn sàng khác quyền triển khai

Có thể kết luận một bản đặc tả đủ cho phần việc thiết kế/kiểm thử tiếp theo, nhưng còn nguồn/điều kiện trước mở thật. Nếu đã có quyết định đúng quyền cho phép thực hiện trong một phạm vi với điều kiện được xác nhận theo cơ chế giao, tiếp tục khi các điều kiện đó đáp ứng; không tự tạo cổng hỏi lại.

Nếu muốn mở thêm đơn vị, loại phiếu, kênh hoặc đổi chính sách vượt quyền đã có, cần phân tích/đúng người quyết định. Sáu người thử hoặc một POC không tự cấp quyền đó. Giám đốc là cấp duyệt phiếu từ 20 triệu không tự là người quyết định mọi thay đổi sản phẩm.

Một quyết định có điều kiện phải nói điều kiện trước bước nào, ai xác nhận và bằng chứng gì. Không dùng chữ “đã chọn” để bỏ những việc trước dùng như nguồn đủ nghĩa, chống tác động gửi lại hoặc vận hành có người nhận.

### 8.4. Hồ sơ đang mở cần quy tắc chuyển tiếp

Nếu bản sửa áp dụng vào công việc đang có, cần biết:

| Nhóm | Điều phải xác định |
|---|---|
| Phiếu mới | phạm vi và mốc nghiệp vụ nào chọn bản/cơ chế mới? |
| Đang xác minh | người/nguồn nào tiếp tục, danh mục/bản nào, kết quả cũ có còn đủ nghĩa không? |
| Đã trả bổ sung | gửi lại gắn hồ sơ/lần nào, dữ kiện mới được đánh giá theo bản nào? |
| Đủ điều kiện đang chờ | giữ/chuyển cấp/tác vụ theo quyết định nào, ai nhận, mốc gốc giữ thế nào? |
| Đang xử lý | tác vụ còn mở, trách nhiệm và bàn giao ra sao? |
| Đã kết thúc | tra lịch sử/đối soát theo dữ kiện/bản cũ hay có hành động thực thi lại được cho phép? |
| Ngoài phần mới | luồng/người chịu trách nhiệm trong thời gian đó là ai? |

Ngày sửa đặc tả, ngày triển khai kỹ thuật và ngày hiệu lực nghiệp vụ có thể khác. Không mặc định bản mới nhất áp mọi hồ sơ hoặc đổi mốc hàng đợi thành ngày triển khai. Ngưỡng 20 triệu vẫn giữ trong bài, nhưng nguồn xác minh, định danh và người nhận mới cũng cần chuyển tiếp rõ.

Nếu dữ kiện thay đổi hợp lệ khi bổ sung, kiểm tra lại tiền trước rồi chứng từ rồi cấp, giữ lịch sử. Đổi cấp vì dữ kiện mới đúng khác với sửa một cấp sai trên cùng dữ kiện; không xóa cấp lần đầu. Chạy lại để so sánh kết quả không tự là quyền phát lại tác vụ.

### 8.5. Khắc phục tác động đã tạo

Thử trên dữ liệu cô lập khác với hệ thống thật đã tạo tác vụ/tiền/thông báo. Nếu có bằng chứng tác động thật, người có trách nhiệm xác định bản/kênh/thời kỳ/hồ sơ, trạng thái thực và cách xử lý trong quyền. Không tự suy từ một ca giả lập ra tổng tác động thật.

Quay lại mã/cấu hình có thể ngăn lỗi mới nhưng không tự thu hồi tác vụ, tiền hoặc dữ liệu. Đối soát và khắc phục cần biết kết quả ở các bên, giữ lịch sử và tránh tác động lặp. Chỉ kết thúc cơ chế cũ khi hồ sơ còn mở, phần ngoài phạm vi, lịch sử và hỗ trợ có phương án; không xóa dữ liệu để khớp bản mới.

## 9. Làm rõ đặc tả phép đo qua thử dữ liệu

### 9.1. Từ tên trường tới mốc nghiệp vụ

Với EX-DATA, việc cần làm không chỉ đổi beginTime thành một tên rõ hơn. Cần xác nhận hành động nào tạo mốc, ai/hệ thống nào ghi, nó có bị sửa sau không, múi giờ và khóa hồ sơ/lần nhận là gì. Một nhãn đúng trên dashboard không sửa được dữ liệu gốc ghi sai nghĩa.

Định nghĩa **đề xuất**:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt; bắt đầu xử lý khác phê duyệt xong. Nếu cần đo tiếp nhận/xác minh/bổ sung, đặt chỉ số/mốc riêng. Những chi tiết này cần chủ sở hữu xác nhận; nguồn bài mới yêu cầu đo chờ/sai cấp chứ chưa chốt mọi mốc.

Bộ dữ liệu chuẩn **giả lập độc lập**, cùng ngày/múi giờ:

| Ca | Dữ kiện | Expected đề xuất |
|---|---|---|
| W1 | vào hàng đợi 08:00, bắt đầu 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, xác nhận còn chờ lúc 11:00 | tuổi mở 170 phút; chưa có chờ đã kết thúc |
| W3 | thiếu mốc bắt đầu và trạng thái chưa rõ | chưa kết luận, cần xác minh |

Không gán W2 bằng 0 trong trung bình chờ đã kết thúc hoặc trộn 170 với 30 như cùng đại lượng. W3 không tự là còn mở. Đặc tả cần số ca/trạng thái và thời điểm/tập đo đi cùng báo cáo. Thời gian người điều phối chuyển cảnh nguyên mẫu không là mốc vận hành thực.

### 9.2. Cấp lần đầu, mẫu số và log thiếu

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp ngay lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Sửa sau không xóa sai đầu. Đổi dữ kiện hợp lệ cần lịch sử để phân biệt với lỗi. Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng, cần báo nếu có dù ngoài mẫu số đủ điều kiện này. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%.

Tập **hoàn toàn giả lập**, độc lập với EX-UI: 50 phiếu đủ điều kiện, 48 đủ log cấp lần đầu, trong đó 47 đúng và 1 sai; 2 thiếu log chưa xác định cấp thực.

```text
Sai cấp quan sát được = 1/48 × 100% ≈ 2.08%
Bao phủ log cấp lần đầu = 48/50 × 100% = 96%
Tỷ lệ sai cấp toàn 50 = chưa xác định từ dữ liệu này
```

Không dùng 1/50 như hai phiếu thiếu log đều đúng. 96% là kết quả phép tính, không là ngưỡng chấp nhận. Thử dữ liệu này có thể làm rõ việc đặc tả cần báo tập quan sát và phần chưa biết, thay vì viết một tỷ lệ toàn tập không có căn cứ.

Một ca sai cần xác minh nguyên nhân/phần ảnh hưởng và khắc phục; hai log thiếu cần đối soát cấp thực/cách ghi. Không đoán chúng đúng hoặc sai để đủ bảng. Nhiều ca khác đúng không bù điều kiện bắt buộc, tỷ lệ nhỏ không tự cho phép mở rộng hoặc bỏ điều kiện.

### 9.3. Cập nhật định nghĩa không được làm mất khả năng so sánh

Nếu trước đây báo toàn thời gian từ gửi tới duyệt xong, sau đổi thành chờ tại cấp, hai số khác nghĩa. Ghi phiên bản chỉ số và xem có tính lại được lịch sử từ nguồn đáng tin không. Nếu không, báo hai giai đoạn cùng giới hạn; không tự đặt mốc thiếu hoặc gọi chênh lệch là hiệu quả giải pháp.

Muốn kết luận sửa trạng thái/hợp đồng giúp giảm chờ/sai cấp, cần dữ liệu trước/sau hoặc đối chứng phù hợp, cùng định nghĩa và xem lưu lượng, cơ cấu phiếu, người xử lý, hỗ trợ cùng yếu tố khác. Kết quả tương tác/POC hay phép tính đúng trên dữ liệu giả chưa đủ. Đặc tả nên giữ cơ chế giá trị, giả định và cách xem lại khi có dữ liệu thực.

## 10. Cập nhật theo kết quả thử trong các ca độc lập

Các ca dưới đây độc lập với gói phiếu và với nhau. Các phương án thử/nội dung cập nhật là **giả lập hoặc đề xuất**, không phải kết quả trên hệ thống thật.

### 10.1. Hoàn tiền: sửa thiếu sót gửi lại, giữ số dư đúng

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Kết quả mong đợi tổng hoàn `500000`, còn `400000`; gửi lại không tạo lần hoàn thứ ba.

Nếu một ca thử ghi thêm 200000, cần đối chiếu ý định/định danh và nguồn giao dịch. Khi đúng là tác động lặp ngoài ý định, sửa thực thi và đặc tả còn thiếu về kết quả đã ghi, gửi lại/nội dung/trạng thái. Cùng số tiền chưa đủ chứng minh trùng; cùng mã khác nội dung cần cách xử lý được xác nhận.

Không cập nhật quy tắc thành mỗi lần nhận là lần hoàn mới để hợp actual. Màn hình số dư 400000 hay phản hồi giống nhau chưa chứng minh chỉ một lần ghi tiền. Cần bằng chứng giao dịch/kết quả/số dư ở nguồn đối soát; có thể hoãn tra cứu/cảnh báo nâng cao nếu tối thiểu đủ, không mở kênh có replay còn ghi tiền hai lần. Ví dụ không thực hiện hoàn tiền thật.

### 10.2. Fit-Gap: hai CRM, bằng chứng ở đúng phiên bản

So sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Thử một hành trình có thể làm rõ yêu cầu, tiêu chí, cấu hình/mở rộng hoặc gap đã bị hiểu khác. Giữ nguồn nhu cầu và bằng chứng/phạm vi/phiên bản; không sửa tiêu chí theo chức năng của bên đang ưa thích.

Nếu thử chỉ chứng minh một phần, cập nhật nhận định “đáp ứng trong trường hợp đã thử” và phần chưa chứng minh, không tự đánh dấu toàn bộ fit. Nếu nhu cầu thật đổi, ghi nguồn/quyết định và xem lại cả hai phương án tương ứng. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một prototype do nhóm dựng chưa chứng minh sản phẩm CRM thực có khả năng đó.

### 10.3. Nhà cung cấp: bổ sung bằng chứng không ghi đè lần xét

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Một hoạt động thử/đối chiếu hồ sơ có thể phát hiện nội dung bằng chứng chưa đúng phạm vi. Cập nhật nguồn/phiên bản, câu hỏi, kết luận lần xét và tập được chấm theo cơ chế được cho phép. Trong trạng thái giả lập này chỉ NCC-1/NCC-3 vào chấm; điểm/giá không bù điều kiện NCC-2 chưa chứng minh. Chưa có điểm/trọng số nên chưa xếp hai bên còn lại.

Nếu cho phép bổ sung/xét lại, giữ lần xét mới cùng lý do/hiệu lực, không viết đè lịch sử cho mọi bản đều trông đã đủ. Chưa chứng minh một lần không có nghĩa mãi mãi không thể đáp ứng. Người đồng ý một màn hình đủ/chưa đủ chưa thay việc xác nhận bằng chứng thực.

### 10.4. API giao hàng: cập nhật kỳ vọng theo hợp đồng, không theo mạng nhận

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Thử chuỗi có thể làm rõ đặc tả lưu vết nhận, ngữ nghĩa, áp dụng trạng thái, chống tác động lặp và đối soát. Không cập nhật expected thành “bản nhận sau luôn mới hơn”; không tự làm lùi trạng thái vì E2 cũ tới sau E3. Cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng.

Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng và thời hạn chờ/đối soát đã thỏa thuận. Sau chuỗi E2 đã đến; mã rỗng trong bản nhận khác một sự kiện không đến. Có thể giữ bốn lần nhận để điều tra đồng thời một tác động cho cùng sự kiện theo thiết kế được xác nhận.

Cập nhật phải nối hợp đồng, mô hình trạng thái/dữ liệu, ca chuỗi, log và hướng dẫn nguồn–đích. Giữ phiên bản/historic linkage khi đổi nguồn hoặc replay lịch sử để tránh tạo tác động lần hai. Một ca trên một vận đơn chưa chứng minh mọi nguồn/actual đều đúng.
## 11. Bài tập thực hành

Các bài tập dùng dữ liệu giả lập trong bài; đề xuất của người học chưa phải quyết định đã có hiệu lực. Không thực hiện gửi phiếu, hoàn tiền, phát lại sự kiện hoặc triển khai thật. Làm bài trước khi xem phần tự đối chiếu.

### Bài 1. Từ bằng chứng tới loại cập nhật

Dùng năm bản ghi của tình huống phiếu:

- EX-UI: sáu người thử nguyên mẫu; bốn người tự hoàn thành nhiệm vụ bổ sung, hai người cần trợ giúp; có một cách hiểu “Hoàn tất” là đã được duyệt. Chưa nối backend.
- EX-SOURCE: hợp đồng/mẫu nguồn chỉ có hasAttachment; chưa có bằng chứng trường này biểu thị chứng từ đã được xác minh đầy đủ.
- EX-RETRY: trong môi trường thử, gửi lại cùng ý định sau mất phản hồi tạo hai tác vụ thực. Đặc tả hiện tại chưa diễn đạt rõ hợp đồng gửi lại.
- EX-BORDER: với 20000000 đồng và FULL, ca T-BORDER có expected là trưởng bộ phận; B1 thực hiện đúng expected đó và báo PASS.
- EX-DATA: beginTime chưa rõ nghĩa; một phần hồ sơ thiếu log cấp định tuyến lần đầu.

Nguồn nghiệp vụ giữ nguyên: kiểm tra tiền là số nguyên dương trước; tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp; đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Lập bảng năm dòng gồm: điều quan sát được; điều chưa thể kết luận; loại việc cần làm; phần đặc tả/tài liệu liên quan; bằng chứng cần thêm để đóng câu hỏi. Chỉ rõ trường hợp nào cần sửa expected, trường hợp nào phải làm rõ nghĩa/nguồn và trường hợp nào có câu hỏi tương tác cần thử lại. Với EX-RETRY, tách câu hỏi hợp đồng còn thiếu khỏi tác động lặp đã quan sát trong lần thử.

### Bài 2. Viết một delta đặc tả có thể kiểm tra

Bản nháp SPEC-P@0.4 đang có các nội dung sau:

| Mã | Nội dung hiện tại |
|---|---|
| R-UPLOAD | tải tệp thành công được coi là FULL |
| R-STATUS | sau khi chọn cấp, giao diện hiển thị Hoàn tất |
| R-SUBMIT | gửi thành công tạo yêu cầu; chưa nói rõ định danh ý định, gửi lại và kết quả chưa biết |

Viết bản sửa **đề xuất** cho ba mục. Mỗi mục cần có nguồn/bằng chứng, hành vi trước–sau, phần giữ nguyên, phần còn cần xác nhận, tài liệu chịu ảnh hưởng và cách kiểm tra. Phân biệt rõ quy tắc do đề bài cho với lựa chọn thiết kế do bạn đề xuất.

Dùng các ca giả lập sau để kiểm tra tính rõ của bản viết:

| Ca | Dữ kiện |
|---|---|
| D1 | số tiền 0, đồng thời thiếu chứng từ |
| D2 | 12000000 đồng, xác nhận thiếu chứng từ |
| D3 | 12000000 đồng, đã xác minh đầy đủ chứng từ |
| D4 | 20000000 đồng, đã xác minh đầy đủ chứng từ |
| D5 | 12000000 đồng, tải tệp thành công nhưng chưa biết kết quả xác minh |
| D6 | cùng một ý định hợp lệ được gửi lại sau khi phía gửi không nhận được phản hồi; kết quả xử lý bên nhận chưa được tra cứu |

Với D6, nêu bằng chứng cần xem ở bên nhận, cách giữ trạng thái chưa biết và câu hỏi hợp đồng cần chốt. Không dùng số tiền làm mã định danh ý định. Không lấy việc nút gửi bị khóa làm bằng chứng đủ về chống tác động lặp.

### Bài 3. Sửa ca biên mà vẫn giữ lịch sử thử

Báo cáo cũ ghi:

```text
Rule source: dưới 20000000 → trưởng bộ phận; từ 20000000 → giám đốc
Case: T-BORDER@1
Input: 20000000, tiền hợp lệ, FULL đã được xác minh
Expected: trưởng bộ phận
Actual on B1: trưởng bộ phận
Recorded result: PASS
```

Hãy trả lời:

1. Chuẩn đúng cho dữ kiện này là gì? Có cần đổi ngưỡng nghiệp vụ không?
2. Những gì cần giữ trong lịch sử, những gì cần tạo/cập nhật ở bản tiếp theo?
3. Bằng chứng hiện có nói được gì về B1? Bằng chứng nào còn thiếu để kết luận bản thực thi đã sửa?
4. Đề xuất một tập ca liên quan đủ để kiểm tra ngưỡng và điều kiện trước cấp. Các giá trị thêm do bạn chọn là dữ liệu giả lập; giải thích ngắn vì sao từng nhóm có ích.

Không thay actual của lần chạy cũ bằng expected mới. Không gọi việc sửa tệp ca kiểm thử là đã sửa sản phẩm.

### Bài 4. Gói cập nhật, thử lại và chuyển tiếp

Nhóm đang đề xuất SPEC-P@0.5 để làm rõ nguồn xác minh chứng từ và gửi lại. Chưa có bằng chứng nguồn hasAttachment có thể xác nhận FULL; thời điểm áp dụng nghiệp vụ t* chưa được quyết định. Các hồ sơ bên dưới hoàn toàn giả lập:

| Hồ sơ | Trạng thái đang biết |
|---|---|
| P1 | mới tạo, chưa kiểm tra tiền/chứng từ |
| P2 | tiền hợp lệ, đang chờ xác minh chứng từ |
| P3 | đã trả bổ sung, người gửi chuẩn bị gửi lại |
| P4 | đang chờ tại cấp, trước đây chỉ dựa vào tải tệp để coi đủ |
| P5 | đã kết thúc, có log và phiên bản cũ để tra cứu |

Lập gói đề xuất gồm:

1. Một bảng liên kết thay đổi → nguồn/quy tắc → mô hình/hợp đồng/dữ liệu → ca thử → bằng chứng → người tiếp nhận phần việc. Có thể ghi “còn thiếu”, không điền nguồn giả để hoàn tất bảng.
2. Cách kiểm tra lại hai câu hỏi riêng: bản sửa có làm rõ đúng vấn đề không; giải pháp có thực hiện đúng bản sửa không.
3. Cách xử lý chuyển tiếp đề xuất cho ít nhất ba hồ sơ, kèm dữ kiện/quyết định cần xác nhận trước khi áp dụng. Giữ mốc và lịch sử gốc; không mặc định bản mới nhất áp cho tất cả.
4. Điều kiện để đóng từng câu hỏi và điều kiện trước khi dùng thật trong phạm vi đã được giao. Nếu một điều kiện đã được xác nhận theo quyền sẵn có, không thêm bước xin lại chỉ vì đổi phiên bản tài liệu.

Nếu chọn người xác minh trong thời gian nguồn chưa đáp ứng, diễn đạt đó là phương án cần xác nhận trách nhiệm/cách làm, không viết như năng lực có sẵn của nguồn. Không coi việc chạy so sánh kết quả là quyền tạo lại tác vụ cho P4/P5.

### Bài 5. Thử đặc tả phép đo

Các định nghĩa đề xuất là: chờ đã kết thúc từ lúc vào hàng đợi cấp duyệt tới bắt đầu xử lý; tuổi mở từ lúc vào hàng đợi tới mốc báo cáo, với điều kiện xác nhận còn chờ.

Cùng ngày/múi giờ, dữ liệu giả lập có W1 vào 08:00, bắt đầu 08:30; W2 vào 08:10, xác nhận còn chờ lúc báo cáo 11:00; W3 thiếu mốc bắt đầu và chưa rõ trạng thái.

Một tập độc lập có 50 phiếu đủ điều kiện, 48 phiếu đủ log cấp lần đầu, trong đó 47 đúng và 1 sai; hai phiếu còn lại chưa xác định cấp thực. Báo cáo trước đó dùng thời gian từ gửi tới duyệt xong.

Yêu cầu:

1. Tính được đại lượng nào cho từng W1/W2/W3? Nếu báo trung bình chờ đã kết thúc trên phần quan sát này, phải nói rõ tập nào?
2. Tính tỷ lệ sai cấp quan sát được và độ bao phủ log. Có thể báo tỷ lệ sai cấp của toàn 50 phiếu là 1/50 không?
3. Nếu một phiếu thiếu chứng từ vẫn bị chọn cấp, nên xử lý trong đặc tả chỉ số/đối soát thế nào? Nếu sửa cấp sau, có xóa sai cấp lần đầu không?
4. Cần cập nhật những gì để báo cáo mới không tạo cảm giác đã chứng minh giảm chờ? Có thể so sánh trực tiếp với chỉ số trước không?

### Bài 6. Vận dụng trên bốn ca độc lập

Không ghép dữ liệu hoặc tiêu chí giữa các ca.

**a. Hoàn tiền.** Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000 đồng; yêu cầu cho ý định thứ hai được gửi trùng. Tính tổng hoàn/số còn lại đúng. Nếu một thử nghiệm ghi thêm 200000 lần nữa, nêu phần cần đối chiếu và hướng cập nhật; phân biệt số lần nhận với số tác động tiền.

**b. Fit-Gap.** So sánh đúng hai CRM-A/CRM-B. Nguyên mẫu do nhóm dựng mô phỏng một hành trình của CRM-A; chưa có bằng chứng hành trình đó chạy trên sản phẩm/cấu hình CRM-A thực. Chưa có dữ liệu đầy đủ về đáp ứng và chi phí cho hai bên. Nên cập nhật nhận định Fit-Gap thế nào? Có chọn được bên thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập với Fit-Gap: NCC-1 và NCC-3 đã chứng minh đủ điều kiện giả lập, NCC-2 chưa chứng minh một điều kiện bắt buộc. Chưa cung cấp điểm/trọng số. Xác định tập được chấm, cách ghi NCC-2 và giới hạn của kết luận. Nếu cơ chế cho phép bổ sung, cần giữ gì khi xét lại?

**d. API giao hàng.** Nguồn xác nhận thứ tự nghiệp vụ E1 → E2 → E3 cho WB001; đích nhận E1, E3, E3, E2. Đếm lần nhận/khóa sự kiện duy nhất theo cặp mã vận đơn–mã sự kiện; chỉ ra trùng/sai thứ tự. Ngay sau lần nhận E3 đầu tiên có đủ căn cứ gọi E2 thất lạc không? Cuối chuỗi còn thiếu E2 không? Nêu nội dung đặc tả cần làm rõ để giữ vết nhận và tránh tác động lặp hoặc lùi trạng thái do nhận sai thứ tự.

## 12. Gợi ý tự đối chiếu

Đây là hướng giải cho dữ liệu giả lập, không xác nhận hệ thống thật đã đạt. Bản viết khác vẫn phù hợp nếu giữ đúng nguồn, tách quan sát khỏi suy đoán và có cách kiểm chứng tương ứng.

### 12.1. Đối chiếu Bài 1

| Bản ghi | Hướng xử lý có căn cứ | Giới hạn phải giữ |
|---|---|---|
| EX-UI | ghi đúng nhiệm vụ/bản/người cần trợ giúp và cách hiểu; đề xuất sửa trạng thái/nội dung rồi thử lại nhiệm vụ liên quan | chưa chứng minh tích hợp, đã duyệt thật hoặc tỷ lệ thành công toàn bộ người dùng; không tự đổi quy tắc cấp |
| EX-SOURCE | làm rõ nghĩa và nguồn FULL; sửa ánh xạ sai upload → đủ; chọn/xác nhận cơ chế cung cấp kết quả xác minh | chưa được mặc định mọi tệp tải lên là đủ; chưa biết không đồng nghĩa thiếu đã xác nhận |
| EX-RETRY | giữ bằng chứng hai tác vụ trong lần thử; xác minh khóa/ý định/kết quả/tác động; làm rõ hợp đồng còn thiếu và sửa phần thực thi không khớp chuẩn được xác nhận | chưa suy ra tổng lỗi thật; số bản ghi nhận yêu cầu tự nó không bằng số tác vụ; hiện bài đã cho biết có hai tác vụ thực trong môi trường thử |
| EX-BORDER | giữ ngưỡng, sửa expected và bản thực thi theo nguồn đúng; liên kết các bản/runs | PASS theo expected sai không chứng minh đúng nghiệp vụ; chưa có bằng chứng bản sau đã sửa |
| EX-DATA | định nghĩa mốc/tập đo, xác nhận nguồn, phân biệt log thiếu và cấp thực, cập nhật báo cáo | không tự điền mốc hoặc cấp; chưa có căn cứ kết luận cải thiện kết quả vận hành |

Phân loại có thể gồm nhiều việc cùng lúc. EX-RETRY không buộc chọn duy nhất “lỗi code” hoặc “sửa đặc tả”: nếu hợp đồng chưa rõ, phải làm rõ; nếu chuẩn một tác động đã có, phần vi phạm là lỗi thực thi. Một màn hình mới không tự giải quyết nguồn hoặc tác động lặp.

### 12.2. Đối chiếu Bài 2

Một delta đạt cần diễn đạt được ba điểm:

- R-UPLOAD: tải thành công chỉ xác nhận trạng thái tệp theo hợp đồng tải; FULL cần kết quả xác minh đủ nghĩa từ cơ chế được xác nhận. Ghi riêng nguồn/phiên bản, trạng thái chưa biết và nơi nhận xử lý. Dừng chờ xác minh khi chưa biết là hướng đề xuất cần chốt; không biến nó thành cấp duyệt mới hoặc mặc định FULL.
- R-STATUS: chọn cấp không đồng nghĩa đã được duyệt. Đề xuất trạng thái chờ tại người/cấp nhận phù hợp, gắn vào thời điểm thực sự có kết quả chuyển xử lý theo thiết kế; thử lại cách hiểu. Không hiển thị thành công cuối cùng khi kết quả bên nhận chưa biết.
- R-SUBMIT: xác nhận định danh ý định/lần sửa/nội dung, kết quả đã ghi, gửi lại khi mất phản hồi, xử lý chưa biết/xung đột và tác động tại bên nhận. Một cơ chế chống lặp phải có bằng chứng ở tác vụ/giao dịch liên quan; nút khóa và phản hồi giống nhau chỉ là một phần thông tin.

Những chi tiết trên là đề xuất cần nguồn/đúng người xác nhận trong phạm vi. Quy tắc tiền → chứng từ → cấp và ngưỡng 20 triệu là dữ kiện đã được cho, không đưa ra thương lượng lại chỉ vì bản nháp sai.

| Ca | Hướng kết quả đúng theo dữ kiện/đề xuất được phân biệt |
|---|---|
| D1 | tiền không hợp lệ; xử lý lỗi tiền trước, không chọn cấp; cách báo sửa tiền là chi tiết cần đặc tả |
| D2 | tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước chọn cấp |
| D3 | đủ điều kiện, dưới 20 triệu: trưởng bộ phận |
| D4 | đủ điều kiện, đúng 20 triệu: giám đốc |
| D5 | chưa biết chứng từ đủ; upload không đủ để chọn cấp; làm rõ/áp dụng cơ chế xác minh được chấp nhận |
| D6 | chưa biết kết quả bên nhận; tra cứu/đối soát theo hợp đồng, không tự coi thất bại rồi tạo tác động mới |

D6 cần liên kết ý định, nội dung, lần nhận, kết quả/tác vụ và trạng thái thật. Một lần mất phản hồi có thể xảy ra trước hoặc sau khi bên nhận đã ghi kết quả; dữ kiện đề chưa cho phép khẳng định trường hợp nào. Cùng mã khác nội dung phải có hành vi được thống nhất; cùng số tiền không tự là cùng ý định. Gửi bổ sung thay đổi dữ kiện cần quan hệ/lần đánh giá rõ, không gộp mọi lần sửa thành cùng một payload.

### 12.3. Đối chiếu Bài 3

Chuẩn đúng là giám đốc tại 20000000/FULL. Không đổi ngưỡng. Giữ T-BORDER@1, input/expected/actual, B1 và báo cáo cũ; bổ sung nhận định PASS cũ dựa trên expected sai. Tạo phiên bản ca có expected đúng, liên kết nguồn/quy tắc và vấn đề thực thi. Không thay actual hoặc làm lịch sử trông như từng chạy đúng chuẩn.

Bằng chứng cũ cho biết B1 trả trưởng bộ phận trong ca này, không đáp ứng nguồn nghiệp vụ đúng. Đổi ca chưa làm B1 thay đổi. Cần sửa ở thành phần liên quan, định danh bản chạy sau và ghi actual/bằng chứng mới trên expected đúng; nếu chưa chạy thì ghi chưa chạy. Không dùng một bản nguyên mẫu thay cho bằng chứng backend.

Tập kiểm tra giả lập có thể gồm:

| Nhóm | Ca | Kỳ vọng |
|---|---|---|
| Ngay dưới biên | 19999999/FULL | trưởng bộ phận |
| Tại biên | 20000000/FULL | giám đốc |
| Ngay trên biên | 20000001/FULL | giám đốc |
| Điều kiện chứng từ trước cấp | 20000000, xác nhận thiếu | trả bổ sung, chưa chọn cấp |
| Điều kiện tiền trước chứng từ/cấp | 0/FULL | tiền không hợp lệ, không chọn cấp |

Đây là một tập có lý do để kiểm tra thay đổi, chưa là toàn bộ chứng nhận sản phẩm. Nếu thay đổi còn ảnh hưởng số thập phân, nguồn FULL hoặc hợp đồng gửi lại thì chọn thêm ca tương ứng với phần ảnh hưởng; không khẳng định năm dòng bao phủ mọi rủi ro. Ca tiền sai kèm thiếu chứng từ ở D1 giúp kiểm tra thứ tự ưu tiên, không chỉ kiểm tra hai điều kiện rời rạc.

### 12.4. Đối chiếu Bài 4

Bảng liên kết cần giữ được nguồn nghiệp vụ, bằng chứng nguồn/EX-SOURCE và EX-RETRY, các mục R-UPLOAD/R-SUBMIT cùng những liên kết chịu ảnh hưởng: dictionary, điều kiện BPMN/DMN, hợp đồng, khóa/lịch sử, ca và log. Không phải mọi artifact đều bắt buộc sửa; ghi lý do khi không ảnh hưởng. Người nhận phần việc phải có trách nhiệm phù hợp, không mặc định BA tự quyết mọi nguồn/chính sách.

Kiểm tra bản sửa gồm nghĩa FULL, thứ tự điều kiện, cơ chế gửi lại, nguồn/trách nhiệm, ngoại lệ và tính nhất quán của tài liệu. Kiểm tra thực thi cần ca phân biệt upload với xác minh, thiếu/chưa biết, gửi lại sau mất phản hồi và quan sát tác động ở bên nhận trên bản phù hợp. Bảng liên kết đã điền hoặc một walkthrough không tự chứng minh tác vụ thực chỉ xuất hiện một lần.

Các hướng chuyển tiếp đề xuất:

| Hồ sơ | Hướng cần làm rõ |
|---|---|
| P1 | xác định tiêu chí/mốc nghiệp vụ chọn phiên bản; kiểm tra tiền rồi chứng từ rồi cấp; không chọn bản bằng ngày sửa file |
| P2 | xác nhận người/nguồn và danh mục/bản dùng để kết thúc xác minh; giữ lịch sử chờ |
| P3 | gắn lần bổ sung vào hồ sơ/ý định phù hợp, giữ dữ kiện cũ và mới; đánh giá lại theo điều kiện đã chốt, không tạo tác vụ lặp |
| P4 | đối soát tính đủ và trạng thái/tác vụ hiện tại; xác định cách giữ/chuyển theo quyền và người nhận; không mặc định đủ hoặc tự xóa tác vụ/mốc cũ |
| P5 | giữ lịch sử và phiên bản để tra; nếu phát hiện cần khắc phục thì có hành động trong quyền theo trạng thái thật, không tự thực thi lại |

Chưa có t* hoặc phương án nguồn được xác nhận thì ghi rõ điểm chưa sẵn sàng tương ứng; không tự tuyên bố áp dụng toàn bộ. Khi điều kiện trước dùng đã được xác nhận theo quyền giao, tiếp tục trong phạm vi đó. Chỉ phần thay đổi vượt quyền/phạm vi mới cần quyết định phù hợp, không tạo một cổng xin phép lại cho mọi sửa tài liệu.

Đóng câu hỏi phải có kết luận/bằng chứng đúng câu hỏi. Có thể đóng lỗi diễn đạt sau kiểm tra bản sửa nhưng vẫn mở việc chứng minh nguồn hoặc thực thi. Nhãn “đã chọn phương án”, “đã sửa đặc tả”, “đã chạy đạt” và “đã áp dụng” cần giữ nghĩa riêng.

### 12.5. Đối chiếu Bài 5

W1 có chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa biết trạng thái nên chưa tính được hai đại lượng theo định nghĩa này. Nếu tính trung bình chờ đã kết thúc trên phần có dữ liệu trong ba ca, đó là 30 phút trên đúng một ca W1; phải báo W2 còn chờ và W3 chưa biết, không trình bày như trung bình của cả ba hoặc toàn hệ thống.

Sai cấp quan sát được là 1/48 × 100% ≈ 2.08%; bao phủ log là 48/50 × 100% = 96%. Tỷ lệ sai cấp toàn 50 chưa biết; không dùng 1/50 vì hai trường hợp thiếu log chưa có cấp thực đã xác minh. Các tỷ lệ này không tự là ngưỡng cho phép hoặc bằng chứng đã cải thiện.

Phiếu thiếu chứng từ mà vẫn chọn cấp là vi phạm thứ tự/điều kiện tiếp nhận, cần ghi nhận và đối soát riêng dù không thuộc mẫu số đủ điều kiện của chỉ số đề xuất. Sửa cấp sau không xóa cấp lần đầu. Khi dữ kiện nghiệp vụ đổi hợp lệ, giữ phiên bản/lịch sử để phân biệt chuyển cấp đúng do dữ kiện mới với sửa cấp sai trên cùng dữ kiện.

Cần đặc tả định nghĩa/mốc/nguồn/khóa/múi giờ, tập đo, trạng thái mở/đóng/chưa biết, cấp lần đầu, phần log thiếu và phiên bản chỉ số. Thời gian gửi → duyệt xong khác hàng đợi → bắt đầu xử lý, nên không so sánh trực tiếp như cùng chỉ số. Nếu lịch sử đủ nguồn đáng tin thì có thể tính lại nhất quán; nếu không phải nêu giới hạn. Muốn nói giảm chờ/sai cấp còn cần dữ liệu và cách so sánh phù hợp, không suy từ việc sửa đặc tả hay từ bộ giả lập.

### 12.6. Đối chiếu Bài 6

**a. Hoàn tiền:** tổng đúng 300000 + 200000 = 500000 đồng, còn 900000 − 500000 = 400000 đồng. Yêu cầu gửi trùng không tạo ý định hoàn thứ ba. Nếu thật sự phát sinh thêm tác động 200000 trong lần thử, cần xem định danh/nội dung, kết quả giao dịch và số dư ở nguồn đối soát; giữ bằng chứng, sửa thực thi và phần hợp đồng còn thiếu. Không sửa quy tắc thành hoàn theo mỗi lần nhận để làm actual đúng. Kết quả màn hình/phản hồi không thay cho bằng chứng tác động tiền.

**b. Fit-Gap:** ghi bằng chứng nguyên mẫu cho đúng câu hỏi tương tác/ý tưởng, chưa ghi CRM-A đã có năng lực thực. Cần kiểm chứng sản phẩm/cấu hình/phiên bản, điều kiện và phần chưa đáp ứng theo cùng tiêu chí với CRM-B. Không đủ dữ liệu để chọn bên thắng hoặc điều chỉnh nhu cầu cho khớp bên đang được ưa thích. Vẫn chỉ có hai phương án trong ca này.

**c. Nhà cung cấp:** chỉ NCC-1/NCC-3 được vào chấm theo dữ kiện giả lập. NCC-2 chưa chứng minh đủ điều kiện nên bị loại trước chấm, không bù bằng điểm hoặc giá. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Nếu được phép bổ sung, giữ bằng chứng, kết luận, thời điểm/phiên bản và lý do lần xét mới; không viết đè quá khứ hoặc khẳng định NCC-2 không bao giờ đáp ứng. Không mang hồ sơ/điểm của ca CRM sang đây.

**d. API:** bốn lần nhận, ba khóa duy nhất cho WB001; E3 nhận lặp, E2 nhận sau E3 là sai thứ tự theo thứ tự nghiệp vụ đã được nguồn xác nhận. Ngay sau E3 đầu chưa đủ căn cứ gọi mất E2 nếu chưa có tập kỳ vọng và thời hạn/đối soát được thống nhất; cuối chuỗi E2 đã đến. Không suy thứ tự nghiệp vụ chỉ từ tên mã hoặc thứ tự mạng.

Cần làm rõ lưu vết nhận, khóa (mã vận đơn, mã sự kiện), nội dung/xung đột, thứ tự/trạng thái theo hợp đồng, áp dụng tác động, truy vấn/đối soát và replay. Giữ nhiều lần nhận vẫn có thể chỉ tạo một tác động cho cùng sự kiện theo cơ chế được xác nhận; không để E2 cũ làm lùi chỉ vì tới sau E3. Cùng khóa khác nội dung phải được phân biệt với bản lặp giống nhau. Một ca WB001 chưa chứng minh mọi nguồn/chuỗi đều đúng.

## 13. Những lỗi thường gặp khi cập nhật sau thử nghiệm

| Lỗi | Cách sửa trong hồ sơ cập nhật |
|---|---|
| Lấy actual làm chuẩn mới để báo đạt | quay về nguồn/ý định, xác định sửa expected, thực thi hay yêu cầu bằng quyết định có căn cứ |
| Ghi “người dùng muốn” từ một thao tác/cách hiểu | giữ quan sát, giả thuyết và giới hạn; xác minh ý nghĩa trước khi biến thành yêu cầu |
| Dùng nguyên mẫu để chứng minh tích hợp, nguồn hoặc giá trị vận hành | ghi đúng tầng đã thử và bằng chứng còn thiếu ở tầng cần kết luận |
| Đổi chữ nhưng giữ ánh xạ upload → FULL sai nghĩa | xác nhận cơ chế xác minh và cập nhật hợp đồng/dữ liệu/điều kiện liên quan |
| Sửa expected rồi xóa PASS/actual cũ như chưa từng có | giữ bản/lần chạy và ghi nhận chuẩn cũ sai; tạo liên kết tới ca và kết quả mới |
| Chống gửi lặp chỉ bằng khóa nút hoặc so số tiền | làm rõ ý định/nội dung/kết quả và kiểm tra tác động ở bên nhận |
| Sửa một tài liệu nhưng các ca, mô hình, log vẫn dùng nghĩa cũ | theo liên kết tác động, cập nhật hoặc ghi lý do không ảnh hưởng |
| Ghi mọi việc Done khi mới thống nhất phương án | tách quyết định, đặc tả, bằng chứng thực thi và áp dụng theo nghĩa cụ thể |
| Áp bản mới nhất cho mọi hồ sơ, ghi lại mốc gốc | xác định mốc nghiệp vụ/nhóm chuyển tiếp, giữ lịch sử và người nhận |
| Coi rollback là đã thu hồi mọi tác động | đối soát trạng thái/tác vụ/giao dịch thật và khắc phục trong quyền |
| Gán log thiếu thành đúng, gán phiếu còn chờ bằng 0 | báo phần quan sát, còn mở và chưa biết; ghi mẫu số/độ bao phủ |
| Gọi hai chỉ số khác định nghĩa là kết quả trước–sau | giữ phiên bản, tính lại từ nguồn tin cậy khi có thể và nêu giới hạn so sánh |
| Gộp thử CRM với xét hồ sơ nhà cung cấp hoặc lấy điểm bù điều kiện | giữ hai ca độc lập; kiểm tra điều kiện bắt buộc trước chấm nhà cung cấp |
| Gọi sự kiện chưa đến là mất ngay hoặc lấy bản nhận sau làm trạng thái mới | đối chiếu hợp đồng/thứ tự nguồn, tập kỳ vọng, thời hạn và khóa sự kiện |

Một bản cập nhật có thể kiểm chứng cần chỉ được: đã học điều gì từ bản thử nào, đã quyết định điều gì theo nguồn/quyền nào, đặc tả thay đổi chỗ nào, tài liệu liên quan nào còn hở, và bằng chứng nào hỗ trợ kết luận hiện tại. Nếu một mắt xích còn thiếu, ghi đúng phần chưa biết cùng việc tiếp theo thay vì làm hồ sơ trông hoàn tất bằng cách đổi chuẩn hoặc xóa lịch sử.
