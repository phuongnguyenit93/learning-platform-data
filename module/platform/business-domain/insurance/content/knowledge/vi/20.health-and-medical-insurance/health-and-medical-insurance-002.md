# Xác định đợt điều trị và quan hệ giữa khám, nhập viện, tái khám

> **Trọng tâm bài học:** Một hành trình khám chữa bệnh có thể tạo nhiều lần khám, nhiều lần nhập viện, nhiều hóa đơn và nhiều hồ sơ yêu cầu chi trả. 
> **Nguyên tắc cốt lõi:** Phân tích nghiệp vụ phải chỉ rõ chúng liên quan với nhau thế nào theo đúng hợp đồng, thay vì mặc định một hồ sơ là một đợt điều trị hoặc mọi lần tái khám đều thuộc quyền lợi nội trú.
>
> Bài học tập trung vào bảo hiểm sức khỏe thương mại, đặc biệt việc xác định đơn vị đợt để áp dụng quyền lợi, khấu trừ và hạn mức. Các quy tắc, con người, hồ sơ và số tiền trong tình huống thực hành đều giả lập, không phải hướng dẫn chẩn đoán, điều trị hay cam kết chi trả của doanh nghiệp thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lần tiếp xúc y tế, lần nhập viện, đợt điều trị theo hợp đồng, hồ sơ yêu cầu và chứng từ chi phí.
2. Dựng trình tự khám, nhập viện, xuất viện, tái khám dựa trên ngày cung cấp dịch vụ và bằng chứng nguồn.
3. Xác lập hoặc từ chối một liên kết trước nhập viện, sau xuất viện, chuyển viện, tái nhập viện với lý do có thể kiểm tra lại.
4. Chọn phiên bản hợp đồng và mốc sự kiện thích hợp cho từng quyền lợi, không lấy ngày gửi hồ sơ làm ngày phát sinh quyền lợi.
5. Phân biệt thiếu bằng chứng với không thỏa điều kiện; chỉ ra điểm cần chuyên viên y khoa hoặc người có thẩm quyền giải quyết.
6. Tính lại quyền lợi lũy kế khi bổ sung hóa đơn, tránh khấu trừ lại và tránh thanh toán trùng một chi phí.
7. Mô tả cách nhiều hồ sơ hoặc nhiều đợt cùng sử dụng một hạn mức mà không vượt quỹ khả dụng.
8. Viết bộ tiêu chí nghiệm thu bao phủ biên thời gian, đổi phiên bản và thay đổi kết luận liên kết.

## Phạm vi: đợt điều trị là khái niệm phụ thuộc hợp đồng

### Ba lớp cần tách riêng

Trong bài, ta dùng ba lớp phân tích sau để tránh đánh đồng:

| Lớp | Câu hỏi | Ví dụ đầu ra |
|---|---|---|
| Diễn biến y tế | Người bệnh được khám hoặc điều trị gì, tại đâu, lúc nào? | Lần khám V01; nhập viện A01; xuất viện; tái khám V02 |
| Quan hệ theo hợp đồng | Những tiếp xúc nào được xét chung cho một quyền lợi hoặc một hạn mức? | V01 là chi phí trước A01; V02 là chi phí sau A01; cả hai thuộc nhóm quyền lợi của đợt E01 |
| Xử lý yêu cầu | Hồ sơ nào đã nhận, thiếu gì, đã quyết định và thanh toán bao nhiêu? | C01 yêu cầu ban đầu; C02 bổ sung; C03 bản gửi lại trùng |

Một lần khám có thể xảy ra trước nhập viện nhưng không liên quan đến nguyên nhân nhập viện. Một lần tái khám có thể diễn ra đúng thời hạn nhưng không đáp ứng giới hạn số lần hoặc điều kiện chỉ định. Một hồ sơ chứa nhiều đợt cũng không làm các đợt đó tự động gộp thành một.

Phương pháp trong bài là mô hình phân tích, không phải một định nghĩa pháp lý chung về đợt điều trị. Khi triển khai, từng kết luận phải dẫn được đến điều khoản áp dụng và hồ sơ y tế tương ứng.

### Nguồn thật cho thấy vì sao không thể dùng một con số chung

**Phạm vi pháp lý.** Luật Kinh doanh bảo hiểm, bản hợp nhất số 31/VBHN-VPQH năm 2026, tách bảo hiểm y tế không mang tính kinh doanh khỏi phạm vi áp dụng tại Điều 1. Điều 4 phân biệt bên mua bảo hiểm, người được bảo hiểm và người thụ hưởng; Điều 17 quy định nội dung hợp đồng. Vì vậy, không lấy cách thanh toán của bảo hiểm y tế nhà nước thay cho điều kiện của hợp đồng sức khỏe thương mại. [Luật Kinh doanh bảo hiểm, Điều 1, Điều 4 và Điều 17](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

**Ví dụ sản phẩm A.** Trong Quy tắc Sống Chất 2.0 ban hành theo Quyết định 178/2025/SLV-A&P ngày 11/06/2025 của Sun Life Việt Nam, Điều 23 định nghĩa đợt từ nhập viện đến xuất viện, lấy giấy ra viện làm bằng chứng kết thúc. Điều trị trước nhập viện gắn với quan hệ trực tiếp và cửa sổ 30 ngày; điều trị sau xuất viện có điều kiện chỉ định, liên quan trực tiếp, cửa sổ 60 ngày và giới hạn một lần cho một đợt. Đây là ví dụ của đúng tài liệu đó. [Sun Life, Điều 23, mục 23, 24 và 28](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-song-chat-2.0.pdf).

**Ví dụ sản phẩm B.** Điều khoản Chăm sóc Sức khỏe hạn mức cao trong bộ tài liệu Max – Sống Khỏe của Manulife, ghi công văn phê chuẩn 2659/BTC-QLBH ngày 16/03/2021, dùng cửa sổ trước nhập viện 7 ngày và sau xuất viện 30 ngày tại Phụ lục 1, mục 30–32. Điều trị sau xuất viện còn giới hạn một lần mỗi đợt và có ngoại lệ được nêu trong định nghĩa. Không ghép các con số này với sản phẩm A thành một bộ quy tắc mới. [Manulife, Phụ lục 1, mục 30–32](https://www.manulife.com.vn/content/dam/insurance/vn/documents/max-song-khoe/chi-tiet-va-dieu-khoan-san-pham.pdf).

**Suy luận phân tích:** cùng một quan hệ trước hoặc sau nhập viện nhưng cửa sổ và điều kiện khác nhau giữa các tài liệu. BA cần quản lý quy tắc theo sản phẩm, phiên bản và quyền lợi, không lập quy tắc chung kiểu “tái khám trong 60 ngày luôn được trả”. Phần còn lại dùng bộ quy tắc giả lập riêng, không sao chép hay đại diện cho hai sản phẩm trên.

### Vai trò không đồng nghĩa với người nộp hoặc người nhận tiền

Trong mô hình nghiệp vụ của bài:

- **Bên mua bảo hiểm** gắn với giao kết và đóng phí. Việc người này gửi hồ sơ không biến họ thành người có bệnh hoặc người mặc nhiên nhận quyền lợi y tế.
- **Người được bảo hiểm** là người mà tình trạng sức khỏe và dịch vụ y tế đang được xem xét. Các lần khám thuộc cùng người này mới là ứng viên liên kết cho một đợt của người đó.
- **Người thụ hưởng** được nhận tiền theo chỉ định và thỏa thuận tương ứng. Không suy từ chỉ định cho quyền lợi tử vong sang quyền nhận bồi hoàn viện phí.
- **Người nộp hồ sơ**, **người được ủy quyền** và **cơ sở nhận thanh toán bảo lãnh** là những vai trò vận hành khác; cần xác minh căn cứ riêng.

Ví dụ giả lập: bà Lan mua hợp đồng cho ông Minh; bà Hoa là người thụ hưởng của quyền lợi tử vong theo thỏa thuận riêng. Hồ sơ điều trị của Minh không được gán cho Lan vì Lan đứng tên nộp; tiền bồi hoàn y tế cũng không tự chuyển cho Hoa. Quyền nhận và tài khoản thanh toán phải được kiểm tra theo đúng quyền lợi, ủy quyền và thỏa thuận đang áp dụng.

## Từ điển nghiệp vụ tối thiểu

| Khái niệm | Cách sử dụng trong phân tích | Không được suy ra chỉ từ khái niệm này |
|---|---|---|
| Lần tiếp xúc y tế | Một lần người bệnh tiếp cận cơ sở y tế, có mã và thời điểm | Một lần tiếp xúc luôn được bảo hiểm |
| Lần khám | Một đơn vị khám theo định nghĩa và bằng chứng của sản phẩm | Mỗi phiếu xét nghiệm là một lần khám mới |
| Lần nhập viện | Sự tiếp nhận điều trị có thông tin nhập, xuất, cơ sở, hồ sơ bệnh án | Mọi lần nhập viện đều đạt điều kiện nội trú của mọi sản phẩm |
| Đợt điều trị theo hợp đồng | Đơn vị được xác lập theo định nghĩa điều khoản áp dụng | Mọi diễn biến cùng bệnh suốt đời là một đợt |
| Chuỗi điều trị liên quan | Tập tiếp xúc có quan hệ y khoa hoặc hành chính được ghi nhận | Toàn chuỗi dùng chung một hạn mức mỗi đợt |
| Chi phí trước nhập viện | Chi phí được kiểm tra để gắn với đợt làm mốc | Chỉ cần xảy ra trước ngày nhập là đạt |
| Chi phí sau xuất viện | Chi phí được kiểm tra để gắn với đợt đã kết thúc | Chữ “tái khám” trên hóa đơn đủ chứng minh liên quan |
| Tái nhập viện | Một lần nhập viện xảy ra sau lần xuất viện trước | Tự động cùng đợt hoặc tự động một đợt mới theo mọi hợp đồng |
| Chuyển viện | Chuyển điều trị giữa cơ sở, có bằng chứng chuyển và tiếp nhận | Một mã hóa đơn mới luôn mở hạn mức mới |
| Hồ sơ yêu cầu | Đơn vị tiếp nhận và xử lý yêu cầu chi trả | Một hồ sơ chỉ có một đợt hoặc một hóa đơn |
| Hồ sơ bổ sung | Thông tin hoặc chứng từ đến sau để hoàn thiện hoặc điều chỉnh yêu cầu | Toàn bộ nội dung bổ sung là chi phí mới |
| Hạn mức khả dụng | Phần có thể phân bổ sau khi xét nghĩa vụ đã sử dụng theo mô hình sản phẩm | Hạn mức ban đầu trừ duy nhất tiền đã chuyển ngân hàng |

Cần đặt tên rõ cho mã: `encounter_id` cho lần tiếp xúc, `admission_id` cho lần nhập viện, `episode_id` cho đơn vị đợt theo hợp đồng, `claim_id` cho hồ sơ. Tránh dùng một trường `case_id` cho tất cả rồi hy vọng người xử lý hiểu đúng.

## Xác định mốc thời gian trước khi liên kết

### Những ngày không được thay thế nhau

| Mốc | Vai trò khi phân tích | Sai lệch thường gặp |
|---|---|---|
| Ngày phát sinh tai nạn, nếu có | Xác định sự kiện tai nạn theo quyền lợi áp dụng | Lấy ngày nhập viện muộn hơn để né kiểm tra hiệu lực |
| Ngày khám hoặc cung cấp dịch vụ | Xét cửa sổ trước/sau, thời điểm phát sinh dòng chi phí | Lấy ngày hóa đơn in lại |
| Ngày nhập viện | Mốc mở lần nhập viện; có thể là mốc neo của đợt | Lấy ngày gửi yêu cầu bảo lãnh |
| Ngày xuất viện | Mốc đóng lần nhập viện; có thể mở cửa sổ sau xuất viện | Lấy ngày bệnh viện thu nốt công nợ |
| Ngày kê đơn, ngày cấp thuốc | Kiểm tra quan hệ đơn thuốc và thời gian theo hợp đồng | Mặc định toàn bộ thuốc phát sinh cùng ngày tái khám |
| Ngày tiếp nhận đủ hồ sơ | Quản lý xử lý và thời hạn theo quy định áp dụng | Dùng nó làm ngày sự kiện cho mọi quyền lợi |
| Ngày quyết định, ngày thanh toán | Theo dõi nghĩa vụ và thực hiện chuyển tiền | Chuyển đợt sang năm hạn mức mới vì trả tiền năm sau |
| Ngày hiệu lực sửa đổi hợp đồng | Chọn điều kiện áp dụng theo mốc của quyền lợi | Mặc định bản mới nhất thay toàn bộ bản cũ |

Không phải mọi sản phẩm đều chọn ngày nhập viện làm ngày sự kiện cho mọi quyền lợi. BA phải làm rõ cách chọn cho quyền lợi tai nạn, ngoại trú độc lập, điều trị đặc biệt và chi phí kéo dài qua thời điểm tái tục. Nếu tài liệu chưa rõ, ghi điểm cần phê duyệt thay vì tự lấy ngày có lợi cho phép tính.

### Quy ước tính cửa sổ phải được ghi cụ thể

Với một quy tắc giả lập tính theo ngày lịch:

```text
pre_gap  = ngày_nhập_viện - ngày_dịch_vụ_trước
post_gap = ngày_dịch_vụ_sau - ngày_xuất_viện

Ứng viên trước: 1 <= pre_gap <= W_pre
Ứng viên sau:   1 <= post_gap <= W_post
```

Bộ quy tắc trên chủ động loại ngày dịch vụ trùng ngày nhập hoặc xuất khỏi hai nhóm trước/sau; các dịch vụ đó được xem xét trong đợt tại viện hoặc phân loại riêng. Đây là lựa chọn của ví dụ, không phải cách đếm bắt buộc cho mọi hợp đồng. Nếu hợp đồng có quy ước khác thì cấu hình và bộ kiểm thử phải thay đổi theo.

Cần chốt thêm múi giờ, độ chính xác ngày/giờ, cách xử lý nhập viện qua nửa đêm và chứng từ chỉ có ngày. Không điền giờ giả để biến một sự kiện chưa chắc thành đủ điều kiện. Dữ liệu nhập viện sau ngày xuất viện là lỗi cần xác minh, không phải một đợt có số ngày âm được tự sửa.

### Thời gian gần nhau chỉ tạo ứng viên

Quy trình hợp lý là tìm ứng viên theo thời gian trước, sau đó kiểm tra quan hệ và điều kiện. Hai lần khám cách nhau hai ngày có thể do hai tình trạng không liên quan. Ngược lại, lần tái khám thuộc cùng chuỗi điều trị về y khoa vẫn có thể nằm ngoài cửa sổ chi trả của sản phẩm.

Mã chẩn đoán hỗ trợ tìm kiếm và cảnh báo nhưng không thay thế kết luận y khoa. Cùng mã có thể bao quát nhiều diễn biến; mã khác có thể phản ánh biến chứng hoặc điều chỉnh chẩn đoán. BA xác định bằng chứng và thẩm quyền quyết định, không tự diễn giải bệnh án như bác sĩ.

## Quy tắc xác lập quan hệ giữa các lần điều trị

### Ma trận điều kiện

| Quan hệ đề xuất | Điều kiện cần làm rõ trong sản phẩm | Bằng chứng tiêu biểu | Kết quả cần lưu |
|---|---|---|---|
| Khám trước → nhập viện | Cửa sổ, quan hệ trực tiếp, loại dịch vụ, chỉ định | Phiếu khám, chỉ định, kết quả xét nghiệm, bệnh án nhập viện | Mốc đợt; danh sách dòng chi phí được liên kết; quy tắc áp dụng |
| Xuất viện → tái khám | Cửa sổ, chỉ định, giới hạn số lần, quyền lợi đã tham gia | Giấy ra viện, lịch hẹn, phiếu tái khám, đơn thuốc | Đạt hoặc không đạt từng điều kiện; lần đã sử dụng |
| Nhập viện A → chuyển viện B | Định nghĩa chuyển viện và tính liên tục, cách tính ngày và hạn mức | Giấy chuyển viện, giờ xuất/nhập, xác nhận tiếp nhận | Gộp hay tách theo điều khoản; phần nào còn chờ xác minh |
| Xuất viện A → nhập viện B | Điều kiện tái nhập viện, cùng nguyên nhân, khoảng cách nếu có | Hai hồ sơ bệnh án, giấy ra viện, nhận định chuyên môn | Một hay hai đợt theo quy tắc; quan hệ lâm sàng lưu riêng |
| Lần khám → nhiều chứng từ | Định nghĩa lần khám, chứng từ phát hành nhiều đợt | Mã lượt khám, hóa đơn gốc, bảng kê, đơn thuốc | Một lần khám có nhiều dòng; không nhân số lần vì nhiều tệp |
| Hồ sơ ban đầu → bổ sung | Chi phí mới, bản sửa hay bản gửi lại; đợt đã chi thế nào | Mã chứng từ, số điều chỉnh, nội dung yêu cầu, quyết định cũ | Chỉ thêm bằng chứng hoặc tính chênh lệch, không mở đợt tùy tiện |

Không coi mọi cột bằng chứng là danh sách bắt buộc giống nhau cho mọi hồ sơ. Danh mục yêu cầu phải gắn với mục đích xác minh và điều khoản, tránh thu thập thông tin sức khỏe không cần thiết.

### Bảng quyết định liên kết sau xuất viện

Bảng sau là mẫu phân tích. Kết luận chi trả cuối cùng còn phụ thuộc hiệu lực, phạm vi, loại trừ, giới hạn và các khoản đã thanh toán.

| Trong cửa sổ? | Liên quan trực tiếp? | Đủ bằng chứng theo quy tắc? | Số lần còn? | Kết luận liên kết cho quyền lợi sau xuất viện |
|---|---|---|---|---|
| Có | Có | Có | Có | Chấp nhận liên kết và chuyển sang tính quyền lợi |
| Có | Chưa biết | Chưa đủ | Chưa xác định | Chờ xác minh đúng điểm thiếu; chưa kết luận không liên quan |
| Có | Không | Có | Có | Không liên kết với đợt này; xét quyền lợi khác nếu đã tham gia |
| Không | Có | Có | Có | Không đạt điều kiện thời gian của quyền lợi này |
| Có | Có | Có | Không | Không mở thêm lượt chi trả trái giới hạn; kiểm tra đó là lần khám mới hay chứng từ của lượt cũ |
| Chưa biết | Có | Thiếu ngày dịch vụ | Chưa xác định | Xác minh ngày dịch vụ, không dùng ngày nhận hồ sơ thay thế |

“Không liên kết với đợt E01” không đồng nghĩa “từ chối toàn bộ hợp đồng”. Một dòng có thể là ứng viên ngoại trú độc lập nếu có quyền lợi và thỏa điều kiện riêng. Ngược lại, quyền lợi ngoại trú không phải lối mặc định để trả mọi khoản trượt điều kiện nội trú.

### Chuyển viện, tái nhập viện và thay đổi chẩn đoán

**Chuyển viện:** lưu các lần tiếp nhận riêng để đối soát cơ sở, ngày giường và hóa đơn. Nếu hợp đồng quy định chuỗi chuyển viện liên tục dùng một đợt, thêm quan hệ gom vào cùng đơn vị tính quyền lợi. Không xóa mất lần nhập viện nguồn để đạt mô hình gộp.

**Tái nhập viện:** kiểm tra đúng điều khoản. Có sản phẩm hoặc quyền lợi có thể có quy tắc gộp riêng; nếu có phải lưu cửa sổ, nguyên nhân và ngoại lệ. Nếu không có căn cứ cho một “quy tắc 30 ngày”, BA không được tự đặt nó vì thấy hợp lý về mặt quản lý bệnh.

**Chẩn đoán thay đổi:** giữ chẩn đoán ban đầu, chẩn đoán sau và thời điểm ghi nhận. Người có thẩm quyền y khoa xác định mối liên quan; người có thẩm quyền bồi thường áp dụng hợp đồng. Một bản cập nhật không được âm thầm ghi đè lý do của quyết định cũ.

**Hai đợt cùng có thể làm mốc:** đưa dòng dịch vụ vào hàng chờ phân xử, lưu cả hai ứng viên và lý do. Nếu sản phẩm yêu cầu phân bổ duy nhất thì phải chọn một căn cứ hợp lệ, không chi hai lần. Không tự chọn đợt có hạn mức lớn nhất khi chưa có quy tắc.

## Mô hình dữ liệu và bằng chứng

### Các thực thể và quan hệ nên tách

```text
Người được bảo hiểm
  ├─ Hợp đồng / quyền lợi / phiên bản có hiệu lực
  ├─ Lần tiếp xúc y tế
  │    ├─ Lần khám, đơn thuốc, dịch vụ, chẩn đoán
  │    └─ Lần nhập viện, xuất viện, chuyển viện
  └─ Đợt theo hợp đồng
       ├─ Liên kết trước / tại viện / sau / chuyển tiếp
       ├─ Các hồ sơ yêu cầu và phiên bản quyết định
       └─ Phân bổ hạn mức, nghĩa vụ đã duyệt và thanh toán

Chứng từ gốc → phiên bản chứng từ → dòng chi phí → phân bổ quyền lợi
```

Một hồ sơ có thể tham chiếu nhiều đợt; một đợt có thể nhận nhiều hồ sơ bổ sung. Cần bảng quan hệ hoặc cấu trúc tương đương thay vì nhồi tất cả hóa đơn vào một trường ghi chú.

### Trường dữ liệu tối thiểu phục vụ bài toán đợt

| Nhóm | Trường hoặc thông tin | Mục đích kiểm tra |
|---|---|---|
| Danh tính | Mã người được bảo hiểm; mã hợp đồng; quyền lợi; vai trò người nộp | Không liên kết nhầm người hoặc nhầm quyền nhận |
| Tiếp xúc | Mã nguồn; cơ sở; thời gian dịch vụ; loại tiếp xúc | Phân biệt một lần khám với nhiều tệp đính kèm |
| Nhập/xuất | Mã lần nhập; thời gian nhập/xuất; mã bệnh án; bằng chứng kết thúc | Xác định ranh giới đợt và cửa sổ liên quan |
| Y khoa | Chẩn đoán có phiên bản; chỉ định; kết luận liên quan; người xác nhận | Không dùng mã bệnh làm quyết định tự động duy nhất |
| Liên kết | Mã đợt neo; loại quan hệ; điều khoản; trạng thái; lý do | Giải thích vì sao dòng được gộp hoặc tách |
| Hợp đồng | Phiên bản; hiệu lực; sửa đổi; thời gian chờ; điều kiện riêng | Chọn đúng quyền lợi tại mốc sự kiện |
| Chứng từ | Đơn vị phát hành; số; ngày; mã lượt; dòng; loại bản gốc/sửa/hủy | Phân biệt bổ sung, thay thế và trùng |
| Tài chính | Tiền yêu cầu; tiền hợp lệ; khấu trừ; tỷ lệ; hạn mức; đã duyệt; đã trả | Tính lũy kế và chênh lệch |
| Kiểm soát | Người quyết định; thời điểm; nguồn; phiên bản quy tắc; lý do đổi | Tái hiện được kết quả tại mỗi lần xử lý |

Dấu vân tay tệp chỉ hỗ trợ phát hiện tệp giống nhau. Một hóa đơn chụp lại sẽ có dấu vân tay khác; hai tệp giống nhau cũng có thể được gửi hợp lệ để bổ sung bằng chứng cho cùng hồ sơ. Quyết định trùng chi phí cần đối soát cả thông tin nghiệp vụ và lịch sử thanh toán.

### Ma trận bằng chứng và xử lý thiếu

| Cần chứng minh | Nguồn ưu tiên trong tình huống | Mâu thuẫn cần chú ý | Cách xử lý nghiệp vụ |
|---|---|---|---|
| Đúng người được bảo hiểm | Thông tin định danh trong hồ sơ và hợp đồng | Tên giống nhưng ngày sinh/mã khác | Tạm chưa liên kết; xác minh theo quy trình định danh |
| Đúng ngày nhập/xuất | Giấy ra viện và hồ sơ cơ sở cung cấp | Ngày trên hóa đơn khác ngày dịch vụ | Lưu cả hai loại ngày, yêu cầu làm rõ mốc y tế |
| Khám trước liên quan đợt | Kết quả và chỉ định dẫn đến nhập viện | Phiếu khám ghi tình trạng khác | Chuyển xác minh y khoa, không suy theo khoảng cách ngày |
| Tái khám được chỉ định | Giấy ra viện, lịch hẹn, phiếu tái khám | Chỉ có nhãn “tái khám” trên phiếu thu | Xin bằng chứng đúng mục đích, chưa đủ thì giữ trạng thái chờ |
| Chi phí chưa chi trùng | Hóa đơn/bảng kê và lịch sử phân bổ | Bảo lãnh viện phí rồi lại gửi bồi hoàn | Đối chiếu dòng chi phí và bên nhận tiền trước khi tạo nghĩa vụ mới |
| Bản điều chỉnh hợp lệ | Liên kết chứng từ sửa/hủy/thay thế | Tổng mới thấp hơn nhưng bản cũ vẫn đang trả | Khóa tính mới, xử lý điều chỉnh có phê duyệt và dấu vết |

Chỉ người có nhiệm vụ mới được xem thông tin y tế cần thiết. Màn hình tổng hợp có thể dùng mã thay cho mô tả bệnh; nhật ký kiểm soát nên tham chiếu tài liệu có phân quyền thay vì sao chép nguyên bệnh án. Thời hạn lưu và quyền truy cập phải theo chính sách, hợp đồng và pháp luật áp dụng được bộ phận phụ trách xác nhận.

## Luồng xử lý nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Nhận yêu cầu và định danh người được bảo hiểm"] --> B["Đối chiếu hồ sơ và chứng từ đã tồn tại"]
    B --> C{"Chi phí có dấu hiệu trùng?"}
    C -->|"Có"| D["Gắn hồ sơ hiện có và xác minh phạm vi trùng"]
    D --> E{"Có phần chi phí mới được chứng minh?"}
    E -->|"Không"| F["Ghi nhận bổ sung bằng chứng hoặc kết luận gửi trùng"]
    E -->|"Có"| G["Tách dòng mới khỏi dòng đã phân bổ"]
    C -->|"Không"| G
    G --> H["Dựng trình tự khám, nhập viện, xuất viện"]
    H --> I{"Đủ mốc và bằng chứng quan hệ?"}
    I -->|"Chưa"| J["Yêu cầu làm rõ đúng nội dung và chờ tiếp nhận"]
    J --> K["Khi có tài liệu mới, mở lại đánh giá có phiên bản"]
    I -->|"Đủ"| L["Chọn điều khoản và mốc sự kiện của quyền lợi"]
    L --> M["Xác lập đợt và liên kết trước hoặc sau"]
    M --> N{"Đạt điều kiện quyền lợi đang xét?"}
    N -->|"Không"| O["Ghi lý do và kiểm tra quyền lợi khác nếu có căn cứ"]
    N -->|"Có"| P["Tính tổng quyền lợi lũy kế của đợt"]
    P --> Q["Đối soát hạn mức chung và nghĩa vụ đã duyệt"]
    Q --> R{"Phân bổ được hạn mức?"}
    R -->|"Có"| S["Phê duyệt chênh lệch và ghi nghĩa vụ nguyên tử"]
    R -->|"Xung đột"| T["Đọc lại số dư và phân bổ theo quy tắc ưu tiên"]
    S --> U["Thanh toán đúng người nhận và đối soát"]
    U --> V["Lưu quyết định, căn cứ và giải phóng giữ chỗ còn thừa"]
```

Nhánh chờ tài liệu dừng xử lý ở trạng thái chờ; tài liệu mới tạo lần đánh giá tiếp theo, không có nghĩa hệ thống tự tạo tài liệu hay tự chấp thuận. Nhánh xung đột hạn mức cũng không được lặp vô hạn: sau số lần thử theo cơ chế vận hành, chuyển hàng chờ đối soát có người chịu trách nhiệm. Hai nhánh này phải có thời gian, chủ sở hữu và cách thông báo phù hợp.

Các kết quả như “đã liên kết”, “đủ bằng chứng”, “được duyệt” và “đã trả” là những trạng thái khác nhau. Một liên kết hợp lệ không xác nhận tất cả chi phí được trả; một đề nghị bảo lãnh cũng không được coi là khoản tiền đã thanh toán khi chưa có đối soát.

## Liên kết đợt phải đi cùng phiên bản và sổ hạn mức

### Chọn đúng bản hợp đồng

Trước khi tính tiền, cần chốt:

1. Quyền lợi nào đang xét và đã tham gia hay chưa.
2. Sự kiện làm phát sinh quyền lợi được định nghĩa thế nào; ngày nào đại diện cho sự kiện đó.
3. Phiên bản hợp đồng, sửa đổi và điều kiện riêng có hiệu lực tại mốc trên.
4. Quy tắc xử lý chi phí trước/sau và đợt kéo dài qua thay đổi quyền lợi hoặc tái tục.
5. Hạn mức thuộc người, đợt, lần khám, năm, hợp đồng hay nhóm; các hồ sơ nào đang cùng sử dụng.

Nếu một quyền lợi giả lập dùng ngày nhập viện làm mốc neo và quy định cả chi phí trước/sau theo cùng bản tại ngày nhập viện, tái khám sau ngày tăng hạn mức vẫn thuộc bản cũ của đợt. Nếu quyền lợi khác quy định ngày dịch vụ cho từng khoản thì phải phân tích khác. Không biến một quy tắc neo của ví dụ thành nguyên tắc cho tất cả hợp đồng sức khỏe.

Cần lưu cả **ngày có hiệu lực nghiệp vụ** lẫn **ngày hệ thống biết thông tin**. Giấy ra viện bổ sung tháng sau có thể chứng minh ngày xuất viện tháng trước; nó không dịch chuyển sự kiện sang tháng nhận giấy.

### Ba trạng thái tiền không được trừ chồng

Trong mô hình sổ của bài:

- `P`: đã thanh toán, có đối soát.
- `C`: đã phê duyệt nhưng chưa thanh toán, chưa nằm trong `P`.
- `H`: giữ chỗ tạm thời còn hiệu lực cho phần chưa nằm trong `C` hoặc `P`.

```text
Khả dụng = Hạn mức - P - C - H
```

Ba tập này loại trừ nhau theo từng khoản phân bổ. Khi chuyển một khoản từ đã duyệt sang đã trả, giảm `C` và tăng `P` cùng số tiền. Không cộng tiền đã trả vào một trường “đã duyệt lũy kế” rồi tiếp tục trừ cả hai trường đó.

Giữ chỗ phục vụ kiểm soát nội bộ không tự tạo nghĩa vụ bảo hiểm; phải có lý do, thời hạn, chủ sở hữu và quy tắc giải phóng. Nếu dùng số dư để tính lại chính đợt đang bổ sung, hoàn nguyên về mặt tính toán phần phân bổ cũ của đợt đó hoặc chỉ kiểm tra phần tăng thêm. Không để đợt tự cạnh tranh với chính khoản đã được duyệt của mình.

### Tính lũy kế trước, tính chênh lệch sau

Với một bộ quy tắc giả lập gồm khấu trừ `D` mỗi đợt, tỷ lệ doanh nghiệp trả `r`, trần mỗi đợt `L`:

```text
E_new = tổng chi phí hợp lệ không trùng sau cập nhật
Q_new = min(max(E_new - D, 0) × r, L)
A_new = min(Q_new, phần hạn mức năm có thể phân bổ cho đợt)
Delta = A_new - tổng nghĩa vụ đã được xác lập trước đó cho chính đợt
```

Công thức này chỉ áp dụng cho ví dụ đã quy định đúng thứ tự khấu trừ, tỷ lệ và trần. Sản phẩm có thể có thứ tự, phạm vi khấu trừ, giới hạn phụ và điều phối với bên khác khác nhau. Khi đó phải lập biểu tính riêng.

- `Delta > 0`: chỉ xét phê duyệt và chi trả phần tăng thêm sau các kiểm soát.
- `Delta = 0`: ghi nhận chứng từ hoặc quyết định mới, không tạo lệnh tiền mới.
- `Delta < 0`: chuyển quy trình điều chỉnh nghĩa vụ, bù trừ hoặc thu hồi được phê duyệt; không tự phát sinh lệnh chuyển tiền âm hay xóa lịch sử đã trả.

Nếu hồ sơ bổ sung chỉ chứng minh một quan hệ còn thiếu, chi phí không nhất thiết tăng nhưng kết quả có thể đổi từ chưa đủ điều kiện sang đủ điều kiện. Cần tách “chứng cứ mới” và “chi phí mới” trong dữ liệu đầu vào.

### Nhiều hồ sơ cập nhật cùng lúc

Giả sử hai yêu cầu có cùng khóa hạn mức và cùng đọc được 10 triệu khả dụng, mỗi yêu cầu đòi 8 triệu. Nếu cả hai cùng chốt theo bản đọc cũ, tổng sẽ vượt 6 triệu.

Thiết kế kiểm soát phải làm cho thao tác kiểm tra số dư và ghi phân bổ là một đơn vị không thể chia tách. Có thể dùng phiên bản sổ hoặc cơ chế tương đương; yêu cầu thứ hai phải đọc lại kết quả của yêu cầu thứ nhất. Thứ tự ưu tiên xử lý phải là quy tắc đã được phê duyệt, không dựa vào việc người dùng bấm nút nhiều lần.

Khóa hạn mức phải bao gồm đúng sản phẩm/quyền lợi, người hoặc nhóm, kỳ và loại hạn mức theo hợp đồng. Không lấy `claim_id` làm khóa hạn mức năm khi nhiều hồ sơ đang dùng chung quỹ. Với quyền lợi dùng chung trong gia đình, còn phải xác định cả giới hạn cá nhân và quỹ chung; không tự tạo cơ chế chia sẻ chỉ vì bên mua là một gia đình.

## Sản phẩm mẫu: một chuỗi điều trị, nhiều hồ sơ

### Quy tắc giả lập và vai trò

Toàn bộ dữ liệu trong Sản phẩm mẫu là giả lập, đơn vị tiền là **triệu đồng**. Các khoản chi phí hợp lệ đã được bộ phận chuyên môn trong tình huống xác nhận; người học không phải đánh giá chỉ định y khoa.

- Hợp đồng `HD-AN20`, người được bảo hiểm `N-MINH`, bên mua `B-LAN`. Người thụ hưởng quyền lợi tử vong riêng là `TH-HOA`; quyền lợi bồi hoàn y tế trả cho Minh hoặc bệnh viện theo căn cứ được xác minh, không mặc nhiên trả cho Hoa.
- Năm quyền lợi từ 01/01/2027 đến 31/12/2027. Hợp đồng và quyền lợi y tế liên tục có hiệu lực, đã hết thời gian chờ; trong dữ kiện không có loại trừ, không có bên bảo hiểm khác và không có giới hạn phụ cần trừ thêm.
- Quy tắc giả lập: mỗi lần nhập viện đủ điều kiện, kết thúc bằng xuất viện chính thức, tạo một đợt. Tái nhập viện sau đó tạo đợt mới, kể cả cùng chẩn đoán; không có quy tắc gộp theo khoảng cách ngày trong sản phẩm giả lập này. Chuyển viện không nằm trong dữ kiện chính.
- Chi phí trước nhập viện: liên quan trực tiếp, theo chỉ định, ngày dịch vụ trước nhập viện từ 1 đến 7 ngày. Chi phí sau xuất viện: theo chỉ định, liên quan trực tiếp, từ 1 đến 30 ngày sau xuất viện; tối đa **một lần khám sau xuất viện cho mỗi đợt**. Một lần khám có thể có nhiều dòng hoặc chứng từ bổ sung hợp lệ.
- Không tham gia quyền lợi ngoại trú độc lập. Khoản không đạt liên kết trước/sau không tự có quyền lợi thay thế.
- Cả chi phí trước, tại viện và sau xuất viện đã liên kết sử dụng phiên bản có hiệu lực tại **ngày nhập viện của đợt neo**. Sửa đổi chỉ áp dụng cho đợt mở từ ngày có hiệu lực sửa đổi, không hồi tố đợt cũ. Toàn bộ khoản trong bài nằm trong cùng năm quyền lợi.
- Chi phí hợp lệ được cộng theo đợt; trừ khấu trừ một lần mỗi đợt, sau đó doanh nghiệp trả 80%, rồi áp trần đợt và hạn mức năm. Không có quy tắc làm tròn đặc biệt; tính đến 0,01 triệu là đủ cho dữ kiện.

| Phiên bản | Ngày nhập viện thuộc khoảng | Khấu trừ mỗi đợt | Trần mỗi đợt | Hạn mức năm dùng chung |
|---|---|---:|---:|---:|
| V1 | 01/01–30/06/2027 | 1 | 20 | 60 |
| V2 | 01/07–31/12/2027 | 2 | 25 | 60, không cộng thêm 60 khi sửa đổi |

Tại thời điểm bắt đầu xử lý các hồ sơ dưới đây, các đợt ngoài tình huống đã dùng `P = 30`, đã duyệt chưa trả `C = 3`, giữ chỗ `H = 0`. Phần khả dụng ban đầu là `60 - 30 - 3 = 27`. Ba triệu trong `C` chưa nằm trong 30 triệu đã trả.

### Trình tự sự kiện và chứng từ

| Mã | Ngày dịch vụ hoặc thời gian | Dữ kiện đã được xác nhận | Chi phí yêu cầu |
|---|---|---|---:|
| V01 | 18/06/2027 | Khám, xét nghiệm liên quan trực tiếp đến tình trạng phải nhập viện A01; có chỉ định | 2 |
| A01 | Nhập 22/06, xuất 25/06/2027 | Đủ điều kiện nội trú; giấy ra viện kết thúc lần nhập; chi phí tại viện hợp lệ | 18 |
| V02 | 02/07/2027 | Một lần tái khám theo hẹn sau A01, liên quan trực tiếp; ban đầu nhận hóa đơn hợp lệ 3 | 3 |
| V03 | 04/07/2027 | Khám một tình trạng khác, chuyên viên xác nhận không liên quan A01 | 1 |
| V02-BS | Cùng dịch vụ 02/07; gửi bổ sung 20/07 | Dòng xét nghiệm mới 0,8 thuộc đúng V02; đã đối chiếu không nằm trong 3 trước đó | 0,8 |
| A01-LAP | Tệp gửi lại 21/07 | Ảnh chụp khác của chính hóa đơn 18 đã được nhận cho A01, không có chi phí mới | 18, không cộng thêm |
| A02 | Nhập 10/07, xuất 12/07/2027 | Tái nhập viện, cùng nhóm chẩn đoán; đủ điều kiện cho một đợt mới theo quy tắc giả lập | 17 |

Hồ sơ `C01` nhận ngày 15/07 chứa V01, A01, V02 và V03. Hồ sơ `C02` nhận ngày 20/07 chứa V02-BS. Hồ sơ `C03` nhận ngày 21/07 là A01-LAP. Hồ sơ `C04` cho A02 được quyết định sau khi bổ sung C02 đã được phê duyệt. Không có khoản giữ chỗ khác xen giữa các bước này.

Khoản 0,8 của V02-BS là chi phí mới đã kiểm chứng thuộc **cùng lần khám V02**, không phải một lần tái khám thứ hai. Ngày 20/07 là ngày nhận bổ sung; ngày dịch vụ vẫn là 02/07.

### Bước 1: xác lập đợt và quan hệ

| Dòng | Đợt hoặc quan hệ | Kiểm tra thời gian | Kết luận |
|---|---|---|---|
| A01 | Mở đợt E01 | Nhập 22/06, xuất 25/06 | Đợt theo V1 vì ngày nhập 22/06 |
| V01 | Trước E01 | 22/06 - 18/06 = 4 ngày | Trong 1–7 ngày, đủ quan hệ/chỉ định: liên kết E01 |
| V02 | Sau E01 | 02/07 - 25/06 = 7 ngày | Trong 1–30 ngày, là lượt sau xuất viện duy nhất được dùng: liên kết E01 |
| V03 | Không liên kết E01 | Khoảng cách 9 ngày sau xuất viện chỉ là một điều kiện | Không liên quan; không có ngoại trú độc lập nên không chi trong tình huống |
| V02-BS | Bổ sung dòng của V02 thuộc E01 | Dịch vụ 02/07, không phải 20/07 | Không tạo lượt tái khám mới; tính tăng chi phí E01 sau đối soát |
| A01-LAP | Bản gửi lại thuộc C01/E01 | Không có dịch vụ hoặc dòng chi phí mới | Không mở đợt và không cộng thêm 18 |
| A02 | Mở đợt E02, lưu quan hệ tái nhập viện với E01 | Nhập mới 10/07 sau xuất viện chính thức | Dùng V2; cùng chẩn đoán không làm gộp vì quy tắc giả lập quy định tách |

V02 xảy ra sau ngày V2 bắt đầu hiệu lực nhưng vẫn dùng V1 của E01 theo điều khoản neo đã cho. A02 là một đợt mới, nên có khấu trừ mới theo V2. Hai kết luận này đều cần căn cứ sản phẩm; không thể áp dụng chỉ bằng suy luận “cũ thì gộp, mới thì tách”.

### Bước 2: tính quyền lợi ban đầu của E01

Chi phí V03 không hợp lệ cho quyền lợi đang xét nên loại khỏi cơ sở tính, có lý do riêng. A01-LAP chưa làm phát sinh khoản mới.

```text
E01 ban đầu = V01 2 + A01 18 + V02 3 = 23
Sau khấu trừ V1 = 23 - 1 = 22
Doanh nghiệp trả 80% = 22 × 0,80 = 17,60
Sau trần đợt = min(17,60; 20) = 17,60
Sau hạn mức năm = min(17,60; 27) = 17,60
```

Giả sử quyết định phê duyệt C01 chưa được trả tiền ngay. Khi đó sổ chung có `P = 30`, `C = 3 + 17,60 = 20,60`, `H = 0`. Khả dụng còn `60 - 30 - 20,60 = 9,40`.

Không duyệt `24 × 80%` vì 1 triệu V03 không có căn cứ và khấu trừ chưa được trừ. Cũng không mở hạn mức mới cho V02 vì đã bước sang tháng 7.

### Bước 3: bổ sung và bản gửi lại

```text
E01 sau bổ sung = 23 + 0,80 = 23,80
Quyền lợi lũy kế = min((23,80 - 1) × 0,80; 20) = 18,24
Nghĩa vụ E01 đã xác lập trước bổ sung = 17,60
Phần tăng = 18,24 - 17,60 = 0,64
```

Phần tăng 0,64 nhỏ hơn 9,40 đang khả dụng nên được phê duyệt trong dữ kiện. Sau bổ sung, `P = 30`, `C = 3 + 18,24 = 21,24`, khả dụng còn `8,76`.

Không trừ lại 1 triệu vào riêng khoản bổ sung; khấu trừ theo **đợt**, không theo lần gửi chứng từ. Không trả thêm toàn bộ 18,24 vì 17,60 đã là nghĩa vụ của E01. C03 chỉ xác nhận bản gửi trùng, nên phần tăng bằng 0; tổng chi phí hợp lệ và hạn mức không đổi.

### Bước 4: E02 dùng chung hạn mức năm

```text
E02 dùng V2: chi phí hợp lệ = 17
Sau khấu trừ = 17 - 2 = 15
Quyền lợi trước hạn mức năm = min(15 × 0,80; 25) = 12
Hạn mức năm còn có thể phân bổ = 8,76
Phê duyệt E02 = min(12; 8,76) = 8,76
Phần không được phân bổ vì chạm trần năm = 12 - 8,76 = 3,24
```

Khoản 3,24 không phải một khoản chờ sẽ tự được trả khi sang năm; trong bộ quy tắc giả lập, đây là phần vượt hạn mức của năm phát sinh tương ứng. Nếu khách hàng khiếu nại hoặc có điều chỉnh dữ liệu, cần xem lại quyết định bằng quy trình có kiểm soát, không đổi ngày sự kiện.

| Thời điểm | Đã trả P | Đã duyệt chưa trả C | Giữ chỗ H | Tổng sử dụng | Khả dụng |
|---|---:|---:|---:|---:|---:|
| Trước C01 | 30,00 | 3,00 | 0 | 33,00 | 27,00 |
| Duyệt E01 ban đầu | 30,00 | 20,60 | 0 | 50,60 | 9,40 |
| Duyệt bổ sung E01 | 30,00 | 21,24 | 0 | 51,24 | 8,76 |
| Duyệt E02 | 30,00 | 30,00 | 0 | 60,00 | 0 |
| Trả riêng E01 đủ 18,24 | 48,24 | 11,76 | 0 | 60,00 | 0 |

Hàng cuối chuyển 18,24 từ `C` sang `P`. Trong `C` còn 3 của các đợt trước và 8,76 của E02. Hạn mức không tăng lên hoặc giảm thêm chỉ vì nghĩa vụ đã chuyển thành thanh toán.

### Ba lý do thiết kế cần bảo vệ

1. **Tách lần khám, đợt và hồ sơ:** V02-BS bổ sung chi phí nhưng không bổ sung số lần tái khám; C03 tạo dấu vết tiếp nhận mà không tạo thêm đợt hoặc tiền.
2. **Lưu mốc neo và phiên bản:** E01 nhận quyền lợi V1 dù có dịch vụ tháng 7; E02 theo V2. Có thể giải thích khác biệt khấu trừ 1 và 2 mà không dựa vào người xử lý nhớ lại.
3. **Tính tổng và phân bổ cùng sổ:** E01 bổ sung chỉ tăng 0,64; E02 nhìn thấy phần năm còn 8,76. Cách này bảo vệ cả việc không trừ khấu trừ lặp lẫn việc không vượt hạn mức.

### Ba biến thể độc lập để thử độ vững

Mỗi biến thể dưới đây bắt đầu từ dữ kiện được nêu riêng, **không cộng dồn** vào kết quả chính hoặc vào biến thể khác.

**Biến thể A: thiếu chứng minh quan hệ tái khám.** Giữ E01 ban đầu nhưng V02 chỉ có phiếu thu, chưa có bằng chứng chỉ định và liên quan. Giữ trạng thái V02 chờ xác minh, không kết luận không liên quan. Nếu sản phẩm và thẩm quyền cho phép quyết định phần độc lập đã đủ, V01 + A01 = 20; quyền lợi phần đủ là `(20 - 1) × 80% = 15,20`, thấp hơn các trần. V02 không tự được tính; sau khi bổ sung đủ bằng chứng phải tính lại cả E01 và lấy chênh lệch, không mở một đợt mới.

**Biến thể B: tài liệu đến muộn nhưng ngày dịch vụ trong cửa sổ.** Một hồ sơ giả lập độc lập có nhập 05/04, xuất 08/04/2027; tái khám được chỉ định ngày 20/04, hồ sơ đến 10/05. Quy tắc sau xuất viện là 1–30 ngày, đủ điều kiện khác và chưa sử dụng lượt. Khoảng cách dịch vụ là 12 ngày nên đạt điều kiện thời gian liên kết. Vẫn phải kiểm tra thời hạn nộp theo quy định áp dụng riêng; không dùng 32 ngày từ xuất viện đến nhận hồ sơ để kết luận ngoài cửa sổ dịch vụ.

**Biến thể C: bằng chứng chuyển viện xuất hiện sau quyết định.** Hai cơ sở ban đầu được ghi thành hai đợt; sau đó có giấy chuyển viện và điều khoản của một sản phẩm giả lập khác yêu cầu chuỗi chuyển viện liên tục là một đợt. Phải lập phiên bản liên kết mới, tính lại tổng, số ngày, khấu trừ và các hạn mức; xác định chênh lệch so với nghĩa vụ cũ của cả hai. Nếu giảm nghĩa vụ hoặc đã trả thừa, chuyển thẩm quyền điều chỉnh, không âm thầm xóa đợt cũ hoặc tự thu tiền từ tài khoản khách hàng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Một `claim_id` bằng một đợt | Bổ sung mở thêm hạn mức hoặc khấu trừ mới | Quản lý quan hệ nhiều hồ sơ với một đợt |
| Cùng chẩn đoán luôn cùng đợt | Gộp sai tái nhập viện và sai quyền lợi | Dùng định nghĩa sản phẩm, lưu quan hệ y khoa riêng |
| Khác cơ sở luôn khác đợt | Tách sai chuyển viện liên tục | Đối chiếu giấy chuyển và quy tắc gộp cụ thể |
| Trước nhập viện trong vài ngày là được trả | Chi khoản không liên quan | Kiểm tra cửa sổ cùng quan hệ, chỉ định và phạm vi |
| Có chữ “tái khám” là đủ | Bỏ qua số lần, ngày và nội dung | Kiểm tra bộ bằng chứng phù hợp và đợt neo |
| Hết cửa sổ sau xuất viện là từ chối toàn hợp đồng | Bỏ sót quyền lợi ngoại trú đã tham gia | Xét quyền lợi khác trên căn cứ riêng, không trả trùng |
| Ngày nhận bổ sung là ngày dịch vụ | Đổi sai phiên bản hoặc loại nhầm ngoài cửa sổ | Lưu ngày dịch vụ và ngày nhận riêng |
| Dùng bản hợp đồng mới nhất cho mọi đợt | Áp sai khấu trừ, trần hoặc điều kiện | Chọn bản theo mốc sự kiện và quy tắc chuyển tiếp |
| Tệp khác nhau nghĩa là chi phí khác nhau | Bồi hoàn lại hóa đơn đã bảo lãnh | Đối soát chứng từ, dòng chi phí và lịch sử phân bổ |
| Mỗi lần bổ sung trừ lại khấu trừ | Trả thiếu cho cùng đợt | Tính tổng hợp lệ lũy kế rồi trừ nghĩa vụ cũ |
| Bổ sung thì trả lại tổng tính mới | Trả lặp phần đã duyệt hoặc đã trả | Chỉ tạo nghĩa vụ cho phần chênh lệch được phép |
| Trừ cả đã duyệt lũy kế và đã thanh toán | Làm thiếu giả hạn mức | Dùng các tập tiền loại trừ nhau hoặc định nghĩa trường thật rõ |
| Hai hồ sơ cùng đọc một số dư rồi cùng chốt | Vượt hạn mức chung | Kiểm tra và ghi phân bổ nguyên tử, xử lý xung đột |
| Thiếu chứng từ được ghi là không thuộc phạm vi | Không phân biệt chờ xác minh với kết luận | Tách trạng thái, lý do và quyền mở lại |
| Người nộp là người nhận tiền | Chuyển tiền sai đối tượng | Xác minh căn cứ nhận của từng quyền lợi |
| Xóa quan hệ cũ khi đổi kết luận | Không giải trình được số đã trả | Phiên bản hóa liên kết và quyết định; giữ đường truy vết |

## Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây dùng quy tắc giả lập của Sản phẩm mẫu, trừ khi chính tiêu chí nêu dữ kiện khác. Trạng thái hệ thống cụ thể có thể khác tên nhưng phải giữ đúng ý nghĩa.

| Mã | Given: dữ kiện | When: hành động | Then: kết quả quan sát được |
|---|---|---|---|
| AC01 | YAML nghiệp vụ giả lập của hợp đồng xác định người bệnh Minh, người nộp Lan | Nhận hồ sơ do Lan gửi | Đợt gắn với Minh, vai trò người nộp vẫn là Lan |
| AC02 | Dịch vụ trước nhập viện đúng 7 ngày, đủ bằng chứng liên quan và chỉ định | Xét liên kết trước đợt | Đạt biên thời gian, chuyển bước kiểm tra quyền lợi |
| AC03 | Dịch vụ trước nhập viện 8 ngày theo cùng quy tắc 1–7 | Xét liên kết trước đợt | Không đạt cửa sổ này, lưu lý do, không làm tròn còn 7 |
| AC04 | Tái khám đúng 30 ngày sau xuất viện, đủ điều kiện khác và còn lượt | Xét quan hệ sau đợt | Đạt biên thời gian |
| AC05 | Tái khám sau xuất viện 31 ngày | Xét cùng quan hệ | Không đạt cửa sổ, không đổi ngày theo ngày hóa đơn |
| AC06 | Tái khám ngày 02/07, hồ sơ nhận 20/07 | Tính khoảng cách với xuất viện 25/06 | Sử dụng 7 ngày, không sử dụng 25 ngày từ nhận hồ sơ |
| AC07 | Trong cửa sổ nhưng chuyên viên xác nhận không liên quan | Xét gắn với E01 | Không liên kết E01, giữ kết luận chuyên môn và lý do |
| AC08 | Trong cửa sổ nhưng chưa đủ bằng chứng chỉ định | Xử lý yêu cầu | Chờ xác minh đúng nội dung, không tự ghi từ chối cuối cùng |
| AC09 | E01 nhập 22/06, V02 tái khám 02/07, V2 hiệu lực 01/07 | Tính quyền lợi V02 đã liên kết | V1 theo quy tắc neo giả lập; không dùng khấu trừ V2 |
| AC10 | E02 nhập mới 10/07 sau xuất viện E01, cùng chẩn đoán | Xác lập đợt theo quy tắc giả lập | Tạo E02 theo V2, không tự gộp vì cùng bệnh |
| AC11 | V02 đã dùng một lượt sau xuất viện; 0,8 là dòng mới của chính V02 | Nhận C02 và kiểm chứng | Không tăng số lượt; tổng E01 tăng từ 23 lên 23,8 |
| AC12 | Một lần tái khám mới sau V02, vẫn trong 30 ngày, chỉ có quyền lợi một lượt | Xét quyền lợi sau xuất viện | Không trả thêm lượt thứ hai; không coi đó là dòng bổ sung V02 |
| AC13 | E01 đã duyệt 17,60 và đủ số dư cho phần tăng | Duyệt bổ sung 0,8 hợp lệ | Quyền lợi lũy kế 18,24; nghĩa vụ tăng 0,64 |
| AC14 | Ảnh chụp khác của hóa đơn A01 đã phân bổ 18 | Gửi lại C03 | Không tăng chi phí, nghĩa vụ hay sử dụng hạn mức |
| AC15 | Một hóa đơn tại viện đã được thanh toán qua bảo lãnh | Gửi yêu cầu bồi hoàn cùng dòng | Chặn nghĩa vụ trùng trong lúc đối soát; không tạo lệnh tiền mới |
| AC16 | Còn 10 của cùng khóa hạn mức; hai yêu cầu hợp lệ 8 đồng thời | Hai yêu cầu cùng phê duyệt | Tổng phân bổ mới không quá 10; yêu cầu xung đột được đọc lại và có kết quả rõ |
| AC17 | C có 18,24 của E01, chưa nằm trong P | Đối soát trả 18,24 | P tăng và C giảm cùng 18,24; tổng sử dụng không đổi |
| AC18 | Chứng từ điều chỉnh làm quyền lợi tính lại thấp hơn nghĩa vụ đã trả | Tái đánh giá | Tạo chênh lệch âm cho quy trình điều chỉnh có thẩm quyền; không tự chuyển tiền âm |
| AC19 | Có hai ứng viên đợt neo cho một dòng chi phí | Xử lý liên kết | Không chi hai lần; lưu quyết định phân bổ và căn cứ |
| AC20 | Ngày xuất viện trong nguồn sớm hơn ngày nhập | Xác lập đợt | Đánh dấu mâu thuẫn và chờ xác minh, không tự sửa ngày |

Khi nghiệm thu, nên đối chiếu cả màn hình kết quả, phép tính và sổ phân bổ. Một thông báo “thành công” mà không chứng minh được đợt neo, bản hợp đồng và thay đổi số dư chưa đủ xác nhận kết quả.

## Bài thực hành

Các bài dưới đây dùng dữ liệu giả lập riêng, không cộng dồn với nhau hoặc với Sản phẩm mẫu. Phần lời giải được tách để người học tự làm trước.

### Bài 1. Xếp dòng vào trước, tại viện, sau hay chưa liên kết

Quy tắc sản phẩm X: trước nhập viện 1–7 ngày; sau xuất viện 1–30 ngày, cần liên quan trực tiếp và chỉ định; tối đa một lượt khám sau xuất viện. Không có ngoại trú độc lập. Đợt nhập ngày 12/08/2027, xuất ngày 16/08/2027. Mọi điều kiện khác đều đạt trừ điều được nêu.

| Dòng | Ngày | Bằng chứng |
|---|---|---|
| A | 05/08 | Khám liên quan, có chỉ định dẫn đến đợt nhập |
| B | 04/08 | Liên quan và có chỉ định |
| C | 16/08 | Dịch vụ tại viện thuộc bảng kê của đợt, đã xác minh |
| D | 15/09 | Một lượt tái khám liên quan theo chỉ định, chưa dùng lượt sau |
| E | 16/09 | Lượt khám mới, liên quan theo chỉ định |
| F | 20/08 | Khám tình trạng khác, không liên quan |

Yêu cầu: phân loại từng dòng; với E, chỉ rõ lỗi thời gian trước khi cân nhắc số lượt. Áp dụng quy ước tính ngày trong phần “Quy ước tính cửa sổ phải được ghi cụ thể”.

<details>
<summary>Tự đối chiếu bài 1</summary>

- A: trước nhập viện đúng 7 ngày, đạt điều kiện liên kết.
- B: trước nhập viện 8 ngày, ngoài cửa sổ sản phẩm X dù có liên quan.
- C: nằm trong bảng kê tại viện của đợt; không tự tạo một lượt sau xuất viện chỉ vì cùng ngày xuất.
- D: 15/09 trừ 16/08 bằng 30 ngày, đạt biên và là lượt sau xuất viện được sử dụng.
- E: 31 ngày, không đạt điều kiện thời gian. Đây còn là lượt mới sau D nhưng không cần bỏ qua lỗi thời gian để xét nó như chứng từ bổ sung.
- F: trong 4 ngày sau xuất viện nhưng không liên quan; không gắn vào quyền lợi này. Không có ngoại trú độc lập nên không có căn cứ khác trong dữ kiện.

</details>

### Bài 2. Hồ sơ đến sau khi quyền lợi được nâng cấp

Hợp đồng Y có V1 áp dụng cho đợt nhập đến hết 30/09/2027: khấu trừ 1 triệu/đợt, doanh nghiệp trả 80%, trần 15 triệu/đợt. V2 từ 01/10: khấu trừ 0,5 triệu, doanh nghiệp trả 90%, trần 20 triệu. Cả trước/tại/sau của một đợt dùng bản tại ngày nhập; bổ sung không đổi mốc; số dư năm không giới hạn thêm trong bài.

Người được bảo hiểm nhập 28/09, xuất 02/10. Chi phí hợp lệ tại viện 11 triệu; tái khám có chỉ định và đủ cửa sổ ngày 10/10 là 2 triệu, chưa có lượt sau khác. Hồ sơ nhận 20/10. Yêu cầu: chọn phiên bản, tính quyền lợi; nêu kết quả sai nếu dùng V2 để thấy khác biệt.

<details>
<summary>Tự đối chiếu bài 2</summary>

Ngày nhập 28/09 là mốc neo nên dùng V1 cho toàn bộ 13 triệu đã hợp lệ. Quyền lợi là `min((13 - 1) × 80%; 15) = 9,60 triệu`.

Nếu dùng V2 sai căn cứ sẽ được `(13 - 0,5) × 90% = 11,25 triệu`, cao hơn 1,65 triệu. Ngày xuất viện, tái khám và nhận hồ sơ sau 01/10 không thay quy tắc neo đã cho. Cần lưu V1, điều khoản neo và ngày nhập trong kết quả tính.

</details>

### Bài 3. Bổ sung chi phí hay gửi lại hóa đơn?

Một đợt theo sản phẩm Z có chi phí hợp lệ ban đầu 14 triệu; khấu trừ 2 triệu/đợt; doanh nghiệp trả 80%; trần đợt 20 triệu; hạn mức năm còn đủ. Đã duyệt và trả 9,6 triệu. Hồ sơ bổ sung chứa ba mục:

1. Ảnh mới của hóa đơn 6 triệu đã nằm trong 14 triệu ban đầu.
2. Một dòng chi phí hợp lệ mới 1,5 triệu thuộc lần khám đã liên kết, chưa từng phân bổ.
3. Một bảng giải thích chẩn đoán không thu thêm tiền, dùng để hoàn thiện bằng chứng.

Yêu cầu: xác định tổng chi phí mới, quyền lợi lũy kế, phần trả thêm và ảnh hưởng số lượt khám.

<details>
<summary>Tự đối chiếu bài 3</summary>

Chỉ mục 2 thêm chi phí: tổng hợp lệ mới `14 + 1,5 = 15,5 triệu`. Mục 1 là bản gửi lại; mục 3 là chứng cứ mới không có tiền.

Quyền lợi lũy kế `(15,5 - 2) × 80% = 10,8 triệu`; phần tăng `10,8 - 9,6 = 1,2 triệu`. Không trả lại 10,8; không trừ 2 triệu thêm một lần. Mục 2 thuộc lần khám đã có nên không tự tăng số lượt; cần giữ mã lần khám và kiểm chứng dòng mới như đề đã xác nhận.

</details>

### Bài 4. Hai yêu cầu cùng dùng một hạn mức

Hạn mức năm chung là 40 triệu cho đúng một người và quyền lợi đang xét. Đã trả `P = 22`; đã duyệt chưa trả `C = 5`; giữ chỗ hợp lệ `H = 1`, không trùng P hoặc C và không thuộc hai yêu cầu mới. Không có thay đổi xen giữa. Hai yêu cầu A và B, sau mọi kiểm tra và giới hạn đợt, đều có quyền lợi tính toán 8 triệu. Quy tắc ưu tiên giả lập đã được phê duyệt là A được chốt trước B; khoản giữ chỗ 1 vẫn còn hiệu lực.

Yêu cầu: tính khả dụng, số phân bổ A/B; mô tả lỗi nếu cả hai chốt theo số dư ban đầu; sau khi trả riêng 5 triệu cũ trong C, khả dụng có đổi không?

<details>
<summary>Tự đối chiếu bài 4</summary>

Khả dụng ban đầu `40 - 22 - 5 - 1 = 12 triệu`. A được 8; B còn tối đa 4 theo quy tắc ưu tiên và dữ kiện. Tổng sổ sau duyệt: `P = 22`, `C = 5 + 8 + 4 = 17`, `H = 1`, tổng 40, khả dụng 0.

Nếu mỗi yêu cầu đều ghi 8 theo số dư 12 cũ, tổng sẽ thành 44, vượt 4 triệu. Cần kiểm tra và ghi nguyên tử, không chỉ cảnh báo trên giao diện.

Khi trả 5 triệu cũ: `P = 27`, `C = 12`, `H = 1`, tổng vẫn 40. Khả dụng vẫn 0 vì khoản đó chuyển trạng thái, không phát sinh quyền lợi mới.

</details>

### Bài 5. Chuyển viện hay hai đợt độc lập?

Sản phẩm Q giả lập quy định: chuyển viện có giấy chuyển hợp lệ và tiếp nhận liên tục theo chỉ định được tính một đợt; vẫn lưu từng lần nhập viện. Khấu trừ 1 triệu/đợt, doanh nghiệp trả 80%, trần đợt 12 triệu, số dư năm đủ; không có giới hạn phụ khác.

Người bệnh nhập cơ sở M ngày 03/11, chuyển sang N ngày 05/11 theo giấy chuyển và xuất viện N ngày 09/11. Chuyên viên đã xác nhận chuỗi đáp ứng điều kiện liên tục. Chi phí hợp lệ tại M là 6 triệu, tại N là 10 triệu, chưa duyệt hoặc trả. Yêu cầu: xác lập đợt, tính quyền lợi; chỉ ra phép tính sai nếu tách hai đợt. Nếu thiếu giấy chuyển lúc nhận, có nên tự gộp ngay không?

<details>
<summary>Tự đối chiếu bài 5</summary>

Có hai lần tiếp nhận nhưng một đợt tính quyền lợi theo sản phẩm Q. Tổng chi phí 16 triệu; tính `min((16 - 1) × 80%; 12) = min(12; 12) = 12 triệu`.

Tách sai sẽ tính `(6 - 1) × 80% + (10 - 1) × 80% = 4 + 7,2 = 11,2 triệu`, trả thiếu 0,8 triệu trong dữ kiện này. Sai mô hình có thể gây thiếu hoặc thừa tùy số liệu và trần, nên không đánh giá chỉ từ việc tổng tiền có vẻ nhỏ.

Nếu chưa có giấy chuyển hoặc bằng chứng hợp lệ tương đương theo quy tắc, ghi quan hệ ứng viên và yêu cầu xác minh, không tự kết luận liên tục. Khi bổ sung đủ, phiên bản hóa liên kết và tính lại trước phê duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng số hồ sơ yêu cầu để đếm số đợt điều trị?
2. Một lần tái khám trong 10 ngày sau xuất viện cần kiểm tra gì ngoài khoảng cách ngày?
3. Cùng mã chẩn đoán có đủ căn cứ gộp hai lần nhập viện không?
4. Tại sao cần lưu ngày dịch vụ khác với ngày hóa đơn và ngày tiếp nhận?
5. Bổ sung 0,8 triệu có luôn làm quyền lợi tăng 0,8 triệu không?
6. Nếu đã thanh toán qua bảo lãnh, gửi hóa đơn lại có được bồi hoàn thêm không?
7. Vì sao đợt đang bổ sung không được tự trừ cả phân bổ cũ của nó khi tính tổng mới?
8. Người thụ hưởng quyền lợi tử vong có mặc nhiên nhận bồi hoàn y tế không?

<details>
<summary>Đáp án giải thích</summary>

1. Hồ sơ là đơn vị vận hành, đợt là đơn vị theo hợp đồng. Một đợt có thể có hồ sơ ban đầu, bổ sung và bản gửi lại; một hồ sơ cũng có thể chứa nhiều đợt.
2. Cần quyền lợi đã tham gia, định nghĩa lượt, quan hệ trực tiếp, chỉ định, số lượt còn lại, bằng chứng, phạm vi và các điều kiện tài chính. “Trong 10 ngày” không chứng minh các yếu tố đó.
3. Không. Phải dùng định nghĩa đợt, điều kiện tái nhập/chuyển viện của sản phẩm và kết luận chuyên môn cần thiết. Mã chẩn đoán chỉ là dữ liệu hỗ trợ.
4. Mỗi ngày trả lời một câu hỏi khác: dịch vụ dùng để xét cửa sổ theo quy tắc; hóa đơn dùng đối soát chứng từ; tiếp nhận dùng quản lý xử lý. Trộn chúng có thể đổi cả phiên bản và kết quả liên kết.
5. Không. Có tỷ lệ, khấu trừ, trần, số dư và khoản đã phân bổ. Trong Sản phẩm mẫu, chi phí tăng 0,8 nhưng quyền lợi tăng 0,64; nếu đã hết trần thì có thể không tăng tiền.
6. Cần đối soát dòng đã được thanh toán. Cùng một chi phí không tự phát sinh nghĩa vụ mới vì đổi kênh gửi. Có phần chưa thanh toán hợp lệ thì chỉ xem xét phần đó theo quyền lợi và bằng chứng.
7. Vì số dư đã trừ phân bổ cũ. Cần tính phần tăng hoặc phục hồi phần phân bổ của chính đợt về mặt tính toán trước khi so tổng mới; nếu không sẽ tạo thiếu hạn mức giả. Thao tác ghi sổ vẫn phải bảo toàn nghĩa vụ và kiểm soát đồng thời.
8. Không. Vai trò và căn cứ nhận tiền phụ thuộc quyền lợi, chỉ định và thỏa thuận tương ứng. Cần xác minh người nhận hoặc cơ sở nhận bảo lãnh, không suy từ người nộp hay người thụ hưởng của quyền lợi khác.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi là bảo hiểm sức khỏe thương mại hay cơ chế khác đã được xác định.
- [ ] Phân biệt bên mua, người được bảo hiểm, người thụ hưởng, người nộp và người nhận tiền.
- [ ] Lần tiếp xúc, lần nhập viện, đợt theo hợp đồng và hồ sơ có mã và định nghĩa riêng.
- [ ] Định nghĩa đợt có dẫn điều khoản và phiên bản áp dụng.
- [ ] Ngày dịch vụ, nhập, xuất, nhận hồ sơ, quyết định và trả tiền không bị dùng thay nhau.
- [ ] Mốc sự kiện cho từng quyền lợi đã được xác nhận.
- [ ] Cửa sổ trước/sau có đơn vị, mốc đầu/cuối và quy ước tính biên.
- [ ] Điều kiện quan hệ trực tiếp, chỉ định và số lượt được mô tả độc lập.
- [ ] Có cách xử lý dịch vụ cùng ngày nhập hoặc xuất mà không đếm trùng.
- [ ] Chuyển viện và tái nhập viện có quy tắc riêng, không tự gộp theo cảm tính.
- [ ] Cùng hoặc khác chẩn đoán không phải tiêu chí quyết định duy nhất.
- [ ] Hai ứng viên đợt cho một dòng được phân xử và lưu căn cứ.
- [ ] Thiếu bằng chứng khác với không thuộc phạm vi; có người phụ trách xác minh.
- [ ] Bổ sung chứng cứ, bổ sung tiền và chứng từ sửa/hủy/thay thế được phân biệt.
- [ ] Kiểm soát trùng đối chiếu cả dòng đã bảo lãnh và đã bồi hoàn.
- [ ] Phiên bản hợp đồng, sửa đổi, chuyển tiếp và kỳ hạn mức được lưu trong kết quả tính.
- [ ] Khấu trừ, tỷ lệ và các trần có thứ tự áp dụng rõ cho sản phẩm.
- [ ] Bổ sung tính lũy kế và chênh lệch, không trừ khấu trừ lặp theo hồ sơ.
- [ ] Đã trả, đã duyệt chưa trả và giữ chỗ không bị trừ chồng.
- [ ] Nhiều hồ sơ cùng hạn mức có cơ chế chốt nguyên tử và xử lý xung đột.
- [ ] Điều chỉnh giảm và khoản đã trả có quy trình phê duyệt, không xóa lịch sử.
- [ ] Quyền xem dữ liệu y tế và dấu vết quyết định được giới hạn đúng nhiệm vụ.
- [ ] Bộ kiểm thử có các biên ngày, ngày thiếu, nhận muộn và đổi phiên bản.
- [ ] Kết quả có thể giải thích bằng chuỗi bằng chứng → đợt → điều khoản → phép tính → nghĩa vụ → thanh toán.

## Tổng kết

Bài toán đợt điều trị bắt đầu từ một trình tự sự kiện có bằng chứng, sau đó mới ánh xạ sang đơn vị và quyền lợi trong hợp đồng. Cần giữ riêng liên quan y khoa, quan hệ theo hợp đồng và hồ sơ vận hành để không gộp sai, tách sai hoặc thanh toán lặp.

Một kết quả tốt phải trả lời được: chi phí của ai, phát sinh khi nào, liên quan đợt nào, vì điều khoản nào, dùng phiên bản nào, đã dùng bao nhiêu quyền lợi và phần nghĩa vụ mới là bao nhiêu. Khi một mắt xích chưa đủ bằng chứng, giữ rõ điểm chờ xác minh tốt hơn việc điền một kết luận không có căn cứ.

## Tài liệu tham khảo

1. **Quốc hội/Văn phòng Quốc hội, Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026.** Đọc Điều 1 về phạm vi, Điều 4 về chủ thể và khái niệm, Điều 17 về nội dung hợp đồng. [Bản chính thức trên Cổng Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).
2. **Sun Life Việt Nam, Quy tắc và Điều khoản Bảo hiểm – Sống Chất 2.0, Quyết định 178/2025/SLV-A&P ngày 11/06/2025.** Đối chiếu Điều 23, các mục 23, 24 và 28; chỉ dùng như ví dụ của đúng bản sản phẩm. [Tài liệu do doanh nghiệp công bố](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-song-chat-2.0.pdf).
3. **Manulife Việt Nam, Điều khoản Sản phẩm Bảo hiểm Chăm sóc Sức khỏe hạn mức cao, tài liệu ghi công văn 2659/BTC-QLBH ngày 16/03/2021.** Đối chiếu Phụ lục 1, mục 30–32; không coi là điều kiện chung của mọi sản phẩm Manulife. [Tài liệu trong bộ Max – Sống Khỏe](https://www.manulife.com.vn/content/dam/insurance/vn/documents/max-song-khoe/chi-tiet-va-dieu-khoan-san-pham.pdf).

Các nguồn được đối chiếu ngày 17/12/2026. Khi xử lý hồ sơ thật, phải lấy bộ hợp đồng và sửa đổi áp dụng cho người được bảo hiểm, kiểm tra tình trạng pháp lý liên quan và chuyển điểm chưa rõ đến thẩm quyền phù hợp. Không dùng số liệu hoặc quy tắc giả lập trong bài để cam kết quyền lợi thực tế.
