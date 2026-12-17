# Hoàn toàn bộ, hoàn một phần và khoản phí đi kèm

Khi một khoản chuyển tiền bị từ chối, không thể ghi Có cho người thụ hưởng hoặc được các bên chấp thuận trả lại, ngân hàng phải xác định số tiền gốc được hoàn, phần đã hoàn trước đó và các khoản phí liên quan. Hoàn toàn bộ nghĩa là toàn bộ số tiền gốc của giao dịch được trả lại theo quy tắc tuyến. Hoàn một phần nghĩa là chỉ một phần số tiền gốc được trả lại, phần còn lại vẫn được xử lý theo trạng thái của giao dịch ban đầu hoặc theo thỏa thuận có căn cứ.

Phí chuyển tiền ban đầu, phí ngân hàng trung gian, phí hoàn trả, thuế trên phí và chênh lệch tỷ giá là các khoản riêng. Không mặc định phí gốc được hoàn cùng tiền gốc; cũng không tự khấu trừ phí hoàn trả vào khoản tiền trả khách hàng nếu biểu phí, hợp đồng và quy tắc thanh toán không cho phép. Chứng từ và bút toán phải giải thích được tiền gốc đã nhận lại bao nhiêu, khách hàng được ghi Có bao nhiêu, khoản phí nào được giữ/hoàn/thu thêm và vì sao.

Bài học tập trung vào nghiệp vụ hoàn chuyển tiền: phân biệt return, recall và refund; kiểm soát hoàn toàn bộ và nhiều lần hoàn một phần; xác định giới hạn hoàn lũy kế; xử lý phí, thuế và tỷ giá; tác động số dư; bút toán; quyền phê duyệt; retry và đối soát. Quy tắc cụ thể phụ thuộc tuyến thanh toán, sản phẩm, đồng tiền, hợp đồng và quy định áp dụng.

## 1. Phân biệt return, recall và refund

Ba thuật ngữ có thể cùng xuất hiện trong một hồ sơ nhưng mô tả các sự kiện khác nhau:

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| Return – trả lại khoản chuyển | Ngân hàng nhận/hệ thống thanh toán trả toàn bộ hoặc một phần khoản tiền về ngân hàng gửi theo quy tắc của tuyến | Tài khoản thụ hưởng không tồn tại nên ngân hàng nhận trả tiền |
| Recall – yêu cầu thu hồi | Ngân hàng gửi yêu cầu dừng hoặc thu hồi giao dịch đã gửi; kết quả phụ thuộc trạng thái, quy tắc tuyến và khả năng thu hồi | Người gửi báo chuyển nhầm và đề nghị ngân hàng gửi yêu cầu thu hồi |
| Refund – hoàn tiền | Người thụ hưởng hoặc bên bán chủ động gửi tiền lại cho người trả tiền; thường là một giao dịch tiền vào mới có tham chiếu giao dịch gốc | Nhà cung cấp hoàn lại 5 triệu đồng cho khách hàng sau khi hủy đơn |

Một yêu cầu recall không đồng nghĩa tiền đã được thu hồi. Khi tiền đã được ghi Có cho người thụ hưởng hoặc quyết toán cuối cùng, ngân hàng gửi có thể cần sự đồng ý của người nhận hoặc căn cứ pháp lý để lấy lại tiền. Một refund do người thụ hưởng chủ động chuyển lại cũng không tự động đảo bút toán gốc; đó thường là khoản chuyển đến mới, được liên kết để giải thích mục đích.

Trong bài này, “hoàn” được dùng theo nghĩa rộng để nói về việc tiền được trả lại, nhưng hồ sơ phải ghi rõ đó là return theo tuyến, kết quả recall hay refund bằng giao dịch mới. Không gộp ba sự kiện vào một trạng thái “đã hoàn” nếu cách hạch toán và quyền xử lý khác nhau.

## 2. Xác định số tiền gốc và số tiền còn có thể hoàn

Trước khi tạo lệnh hoàn, ngân hàng phải xác định giá trị gốc của lệnh, các khoản đã hoàn, phần đã ghi Có/đã được sử dụng và phần còn được phép trả lại. Phí không được cộng vào số tiền gốc để làm tăng giới hạn hoàn.

Ký hiệu:

- \(P\): số tiền gốc ban đầu của lệnh chuyển.
- \(R_1, R_2, \ldots, R_n\): các khoản hoàn gốc đã được quyết toán.
- \(R_{\text{lũy kế}}\): tổng số tiền gốc đã hoàn.
- \(P_{\text{còn}}\): số tiền gốc tối đa còn có thể hoàn.
- \(F_o\): phí của giao dịch ban đầu.
- \(F_r\): phí phát sinh cho việc hoàn trả.
- \(F_i\): phí trung gian/ngân hàng đại lý liên quan đến lệnh hoàn.

Quan hệ kiểm soát:

\[
R_{\text{lũy kế}} = \sum_{k=1}^{n} R_k
\]

\[
P_{\text{còn}} = P - R_{\text{lũy kế}}
\]

Trong đó, \(R_k\) chỉ gồm phần gốc đã được hoàn và xác nhận theo quy tắc. Phí hoàn, phí chuyển tiền ban đầu, thuế và khoản bồi hoàn không được tính vào \(R_{\text{lũy kế}}\) nếu không phải là tiền gốc.

Điều kiện thông thường:

\[
0 \leq R_{\text{lũy kế}} \leq P
\]

Nếu yêu cầu hoàn mới lớn hơn \(P_{\text{còn}}\), phải chặn hoặc chuyển xử lý ngoại lệ. Không tự động giảm số tiền hoàn để vừa với phần còn lại mà không thông báo; cần xác minh số tiền yêu cầu, các lần hoàn trước và bản chất khoản chênh.

### 2.1. Số tiền đã gửi trả khác số tiền đã được quyết toán

Một thông điệp hoàn đã được gửi đi nhưng chưa có xác nhận cuối không được tính như khoản hoàn đã hoàn tất. Cần phân biệt:

- **Đã yêu cầu hoàn:** hồ sơ được lập, chưa chắc đã gửi.
- **Đã gửi lệnh hoàn:** thông điệp đã rời ngân hàng nhưng chưa có kết quả cuối.
- **Đã được chấp nhận:** bên nhận lệnh hoàn đã chấp nhận xử lý.
- **Đã quyết toán:** tiền đã được chuyển về theo quy tắc tuyến.
- **Đã ghi Có khách hàng:** tài khoản người gửi đã nhận lại tiền.

Tùy quy trình, ngân hàng có thể dành trước một phần hạn mức hoàn đang chờ để tránh gửi hai yêu cầu vượt số gốc. Tuy nhiên, báo cáo phải tách số đã hoàn quyết toán và số đang chờ; không cộng khoản đang chờ vào số đã hoàn thực tế.

## 3. Hoàn toàn bộ

Hoàn toàn bộ là việc trả lại toàn bộ số tiền gốc còn phải hoàn của giao dịch. Nếu trước đó chưa có lần hoàn nào, số tiền gốc hoàn bằng \(P\). Nếu đã hoàn một phần, số tiền hoàn tiếp theo để tất toán gốc bằng \(P - R_{\text{lũy kế}}\).

Trước khi xác nhận hoàn toàn bộ, ngân hàng cần kiểm tra:

1. Giao dịch gốc đã được xác định bằng mã tham chiếu và chứng từ.
2. Lý do hoàn hợp lệ: từ chối, không thể ghi Có, hủy theo quy tắc, hoặc thỏa thuận hoàn được chấp nhận.
3. Người thụ hưởng chưa được ghi Có, hoặc nếu đã ghi Có thì có căn cứ thu hồi/hoàn trả riêng.
4. Số tiền gốc chưa được hoàn trước đó và chưa có lệnh hoàn khác đang chờ.
5. Không có phong tỏa, yêu cầu pháp lý hoặc kiểm soát tuân thủ ngăn việc trả.
6. Đồng tiền, phí và tỷ giá được xử lý đúng điều khoản.
7. Người có thẩm quyền đã phê duyệt theo hạn mức và lý do.

### 3.1. Ví dụ hoàn toàn bộ

Khách hàng chuyển 20.000.000 VND. Ngân hàng gửi thu phí chuyển tiền 10.000 VND. Giao dịch bị ngân hàng nhận từ chối trước khi người thụ hưởng được ghi Có; toàn bộ tiền gốc 20.000.000 VND được quyết toán trả về.

Nếu phí gốc không được hoàn theo biểu phí, khách hàng được ghi Có lại 20.000.000 VND; phí 10.000 VND vẫn được giữ theo điều khoản. Tác động ròng của giao dịch đối với khách hàng là đã trả phí 10.000 VND.

Nếu ngân hàng quyết định hoàn cả phí gốc, khoản phí 10.000 VND phải được hoàn bằng một sự kiện/bút toán riêng. Khi đó khách hàng được ghi Có tổng 20.010.000 VND nếu không có phí hoàn trả hợp lệ nào phải chịu.

Không dùng một dòng “hoàn 20.010.000 VND” nếu trong đó có cả tiền gốc và phí mà không tách thành phần. Người tra soát phải nhận biết 20 triệu là tiền chuyển và 10 nghìn là phí dịch vụ được hoàn.

## 4. Hoàn một phần

Hoàn một phần xảy ra khi chỉ một phần tiền gốc được trả lại và phần còn lại không được hoàn trong cùng sự kiện. Trường hợp này có thể phát sinh do:

- Ngân hàng nhận chỉ ghi Có được một phần theo quy tắc của sản phẩm/tuyến.
- Một phần giao dịch bị từ chối hoặc không thể phân bổ, phần còn lại đã được ghi Có hợp lệ.
- Người thụ hưởng trả lại một phần theo thỏa thuận.
- Các bên thống nhất hoàn một phần sau tra soát.
- Tuyến thanh toán cho phép return một phần với mã lý do và tham chiếu hợp lệ.

Không phải mọi hệ thống thanh toán đều hỗ trợ return một phần cho cùng một lệnh. Nếu tuyến chỉ cho phép hoàn toàn bộ, khoản tiền người thụ hưởng gửi lại có thể phải được xử lý như giao dịch refund mới. Ngân hàng phải theo đúng quy tắc tuyến, không tự chia một thông điệp hoàn thành nhiều phần nếu hệ thống không hỗ trợ.

### 4.1. Ví dụ một lần hoàn một phần

Lệnh gốc có số tiền 20.000.000 VND. Ngân hàng nhận trả lại 8.000.000 VND; phần 12.000.000 VND còn lại đã được ghi Có cho người thụ hưởng theo bằng chứng của ngân hàng nhận.

Sau khi khoản hoàn 8.000.000 VND được quyết toán và ghi Có cho người gửi:

- Tiền gốc ban đầu: 20.000.000 VND.
- Gốc đã hoàn: 8.000.000 VND.
- Gốc còn chưa được hoàn: 12.000.000 VND.
- Trạng thái lệnh gốc: đã hoàn một phần/đã hoàn một phần tiền, phần còn lại đã hoàn tất theo tuyến.

Không ghi nhận lệnh gốc là “đã hoàn toàn bộ”. Cần lưu bằng chứng người thụ hưởng nhận 12 triệu và bằng chứng 8 triệu đã trả về.

### 4.2. Nhiều lần hoàn một phần

Nếu quy tắc tuyến cho phép nhiều lần hoàn một phần, mỗi lần phải có mã sự kiện riêng, liên kết với lệnh gốc và cập nhật số còn được hoàn.

Ví dụ lệnh gốc 20.000.000 VND:

| Sự kiện | Gốc hoàn trong lần này | Gốc hoàn lũy kế | Gốc còn có thể hoàn |
|---|---:|---:|---:|
| Ban đầu | 0 | 0 | 20.000.000 |
| Hoàn lần 1 | 8.000.000 | 8.000.000 | 12.000.000 |
| Hoàn lần 2 | 7.000.000 | 15.000.000 | 5.000.000 |
| Hoàn lần 3 | 5.000.000 | 20.000.000 | 0 |

Sau lần thứ ba, tiền gốc đã được hoàn đủ. Nếu nhận thêm yêu cầu hoàn 1.000.000 VND cho cùng lệnh, hệ thống phải chặn vì \(P_{\text{còn}} = 0\), trừ khi khoản yêu cầu thực chất là phí, lãi, bồi hoàn hoặc một giao dịch mới có căn cứ khác.

### 4.3. Không chia tỷ lệ phí một cách máy móc

Hoàn 40% tiền gốc không đồng nghĩa phải hoàn 40% phí chuyển tiền ban đầu. Phí phụ thuộc điều khoản: có thể không hoàn, hoàn toàn bộ khi lỗi thuộc ngân hàng, hoàn một phần theo chính sách hoặc thu riêng theo từng sự kiện. Nếu hoàn một phần phí, cần nêu căn cứ, cách tính, số tiền và phê duyệt; không tự lấy tỷ lệ hoàn gốc nhân với phí.

## 5. Phí giao dịch ban đầu, phí hoàn trả và phí trung gian

### 5.1. Phí giao dịch ban đầu

Phí gốc \(F_o\) là phí ngân hàng thu khi tiếp nhận/xử lý lệnh ban đầu. Việc có hoàn phí hay không phụ thuộc:

- Dịch vụ đã được cung cấp đến mức nào.
- Lý do giao dịch không hoàn tất.
- Biểu phí và điều khoản khách hàng đã chấp thuận.
- Quy định pháp luật và chính sách xử lý khi lỗi do ngân hàng.
- Phí đã được thu, đang giữ hay mới tính phải thu.

Ví dụ, nếu lệnh bị từ chối do thông tin người thụ hưởng sai do khách hàng cung cấp, phí xử lý có thể không được hoàn nếu điều khoản cho phép. Nếu giao dịch thất bại do lỗi của ngân hàng và chính sách quy định hoàn phí, ngân hàng phải hoàn riêng khoản đó.

### 5.2. Phí hoàn trả

Phí hoàn trả \(F_r\) có thể do ngân hàng gửi, ngân hàng nhận hoặc đơn vị trung gian thu khi thực hiện return/recall. Phí này chỉ được thu từ khách hàng khi có căn cứ trong biểu phí/hợp đồng và đã được công bố theo quy định. Nếu ngân hàng chịu phí, ghi nhận vào chi phí phù hợp; không khấu trừ vào tiền gốc khách hàng được nhận lại.

### 5.3. Phí ngân hàng trung gian

Ngân hàng trung gian có thể khấu trừ phí khi trả tiền về. Số tiền thực nhận ở ngân hàng gửi có thể thấp hơn số tiền gốc đã chuyển. Cần xác định:

- Phí nào đã được khấu trừ trên tuyến.
- Phí thuộc trách nhiệm người gửi, người hưởng hay ngân hàng theo chỉ dẫn chịu phí.
- Phí có được phép khấu trừ từ khoản hoàn không.
- Ngân hàng nào đã thu và có chứng từ gì.

Không ghi phần thiếu là “phí ngân hàng trung gian” nếu chưa có thông tin từ đối tác hoặc sao kê đại lý. Khoản chưa rõ phải đưa vào tra soát.

### 5.4. Thuế và điều chỉnh thuế

Nếu phí gốc đã chịu thuế và được hoàn, nghĩa vụ thuế có thể cần điều chỉnh theo quy định. Việc hoàn phí và điều chỉnh thuế phải có chứng từ liên kết. Không tự hoàn thuế cho khách hàng nếu chưa có căn cứ; cũng không giữ thuế đã thu khi nghĩa vụ thuế đã được điều chỉnh theo quy định.

## 6. Số tiền thực trả cho khách hàng

Để tránh nhầm lẫn, cần tách:

- \(P_r\): tiền gốc thực tế ngân hàng nhận lại.
- \(F_i\): phí trung gian bị khấu trừ trên khoản hoàn.
- \(F_r\): phí hoàn trả được phép thu từ khách hàng.
- \(F_o^{refund}\): phần phí giao dịch ban đầu được hoàn.
- \(T^{refund}\): phần thuế được điều chỉnh/hoàn theo quy định.
- \(C\): số tiền cuối cùng ghi Có cho khách hàng.

Một mô hình minh họa khi khách hàng chịu phí hoàn trả và phí đã được khấu trừ trên dòng tiền:

\[
C = P_r - F_i - F_r + F_o^{refund} + T^{refund}
\]

Đây chỉ là công thức minh họa cho cách thu đã nêu. Nếu ngân hàng chịu phí trung gian, hoặc thu phí riêng thay vì trừ vào khoản hoàn, công thức thay đổi. Mỗi thành phần phải được thể hiện riêng trên chứng từ và sao kê; không dùng một công thức chung cho mọi tuyến.

### 6.1. Ví dụ hoàn một phần có khấu trừ phí

Lệnh gốc 20.000.000 VND. Ngân hàng nhận trả 8.000.000 VND. Ngân hàng trung gian khấu trừ 15.000 VND trên khoản hoàn. Theo thỏa thuận, khách hàng chịu khoản phí này; không hoàn phí giao dịch ban đầu và không thu thêm phí hoàn.

Số tiền ngân hàng gửi thực nhận:

\[
8.000.000 - 15.000 = 7.985.000\ \text{VND}
\]

Khách hàng được ghi Có 7.985.000 VND. Hồ sơ phải cho thấy gốc hoàn là 8.000.000 VND, phí trung gian 15.000 VND, tiền thực nhận/ghi Có 7.985.000 VND. Gốc hoàn lũy kế được tính là 8.000.000 VND, không phải 7.985.000 VND; phí không làm giảm số gốc đã được trả lại.

Nếu ngân hàng chịu phí 15.000 VND theo cam kết, khách hàng phải được ghi Có đủ 8.000.000 VND. Ngân hàng ghi nhận 15.000 VND là chi phí/ khoản phải thu đối tác theo căn cứ; không giảm số gốc hoàn trong hồ sơ.

### 6.2. Phí hoàn trả được thu riêng

Nếu khoản hoàn gốc là 8.000.000 VND và phí hoàn trả hợp lệ là 20.000 VND do khách hàng chịu, ngân hàng có thể ghi Có tiền gốc 8.000.000 VND và thu phí 20.000 VND riêng từ tài khoản khách hàng. Nếu hai khoản được bù trừ theo quy tắc, số ròng khách hàng nhận là 7.980.000 VND, nhưng chứng từ vẫn phải hiển thị gốc hoàn và phí hoàn riêng.

Không trừ phí vào gốc hoàn mà không ghi nhận rõ khoản phí và căn cứ. Nếu khách hàng không đủ số dư để thu phí riêng, xử lý theo điều khoản thu phí; không tự giảm tiền gốc hoàn nếu hợp đồng không cho phép.

## 7. Hoàn tiền khác đồng tiền và chênh lệch tỷ giá

Với chuyển tiền quốc tế, tiền gốc gửi đi, tiền ngân hàng nhận được khi trả và tiền khách hàng nhận có thể khác đồng tiền. Cần lưu:

- Số tiền gốc và đồng tiền của lệnh ban đầu.
- Số tiền/đồng tiền thực tế được trả từ ngân hàng nhận.
- Tỷ giá và thời điểm quy đổi ở từng chặng nếu có.
- Phí trung gian/phí hoàn trả và đồng tiền bị khấu trừ.
- Số tiền ghi Có tài khoản khách hàng và đồng tiền.
- Bên chịu chênh lệch tỷ giá theo hợp đồng và quy tắc tuyến.

Không mặc định hoàn lại đúng số VND đã bị trừ nếu khoản gốc được chuyển bằng USD và tỷ giá tại ngày hoàn khác tỷ giá ban đầu. Việc hoàn bằng đồng tiền gốc hay đồng tiền tài khoản nguồn phụ thuộc điều khoản và quy tắc sản phẩm.

Ví dụ, khách hàng bị ghi Nợ 250.000.000 VND để mua 10.000 USD theo tỷ giá 25.000 VND/USD. Khi hoàn, ngân hàng nhận lại 10.000 USD và quy đổi theo tỷ giá mua 24.900 VND/USD, số tiền quy đổi là 249.000.000 VND trước phí. Chênh lệch tỷ giá là 1.000.000 VND. Bên chịu khoản chênh lệch phải theo hợp đồng và chính sách; không tự động ghi thiếu 1 triệu vào tiền gốc hoặc thu thêm khách hàng.

Nếu hoàn trả chỉ một phần 4.000 USD, phải tính và lưu riêng phần tiền gốc hoàn, tỷ giá áp dụng và chênh lệch của phần đó. Phần gốc chưa hoàn vẫn được theo dõi bằng đồng tiền gốc ban đầu; không cộng phần chênh lệch tỷ giá vào số gốc đã hoàn.

## 8. Bút toán và biến động số dư

Các bút toán dưới đây là ví dụ giản lược để làm rõ quan hệ nghiệp vụ. Tên tài khoản cụ thể và thời điểm ghi nhận phụ thuộc sơ đồ tài khoản, trạng thái clearing/settlement và chính sách kế toán của ngân hàng.

### 8.1. Ghi nhận lệnh chuyển ban đầu

Khách hàng chuyển 20.000.000 VND và chịu phí 10.000 VND. Ngân hàng gửi ghi Nợ tài khoản khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 20.010.000 | |
| Phải trả thanh toán/clearing | | 20.000.000 |
| Thu nhập phí dịch vụ | | 10.000 |

Tài khoản khách hàng giảm 20.010.000 VND; nghĩa vụ thanh toán là 20.000.000 VND; phí là 10.000 VND. Nếu ngân hàng chỉ giữ chỗ trước, số dư khả dụng giảm nhưng chưa phát sinh bút toán này cho đến khi ghi sổ.

### 8.2. Nhận lại toàn bộ tiền gốc vào tài khoản chờ hoàn

Giả sử 20.000.000 VND được trả về và đã quyết toán về tài khoản thanh toán của ngân hàng gửi. Ngân hàng ghi nhận:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán tại đơn vị quyết toán | 20.000.000 | |
| Phải trả hoàn tiền chuyển đến | | 20.000.000 |

Khoản tiền đã về ngân hàng nhưng chưa được ghi Có cho khách hàng cho đến khi đối chiếu và hoàn tất xử lý. Tài khoản “phải trả hoàn tiền” thể hiện nghĩa vụ trả lại khoản tiền gốc.

### 8.3. Ghi Có tiền gốc hoàn cho khách hàng

Khi đủ điều kiện ghi Có:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hoàn tiền chuyển đến | 20.000.000 | |
| Tiền gửi khách hàng | | 20.000.000 |

Số dư khách hàng tăng 20.000.000 VND. Phí gốc 10.000 VND vẫn được giữ nếu điều khoản không hoàn phí.

### 8.4. Hoàn phí giao dịch ban đầu

Nếu ngân hàng phải hoàn thêm phí 10.000 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Thu nhập phí dịch vụ/giảm trừ doanh thu phí | 10.000 | |
| Tiền gửi khách hàng | | 10.000 |

Nếu có thuế trên phí, điều chỉnh phần thuế riêng theo quy định và chứng từ tương ứng. Không gộp bút toán hoàn thuế vào bút toán hoàn tiền gốc.

### 8.5. Nhận và ghi Có một phần tiền hoàn

Giả sử ngân hàng nhận 8.000.000 VND của khoản gốc 20.000.000 VND:

Khi tiền hoàn được quyết toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán tại đơn vị quyết toán | 8.000.000 | |
| Phải trả hoàn tiền chuyển đến | | 8.000.000 |

Khi ghi Có khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hoàn tiền chuyển đến | 8.000.000 | |
| Tiền gửi khách hàng | | 8.000.000 |

Hồ sơ lệnh gốc cập nhật gốc đã hoàn 8 triệu, gốc còn có thể hoàn 12 triệu. Không tất toán nghĩa vụ hoàn của toàn bộ 20 triệu khi mới nhận 8 triệu.

### 8.6. Phí trung gian bị khấu trừ và ngân hàng chịu phí

Nếu khoản hoàn gốc là 8.000.000 VND nhưng ngân hàng chỉ nhận 7.985.000 VND do phí trung gian 15.000 VND mà ngân hàng cam kết chịu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán tại đơn vị quyết toán | 7.985.000 | |
| Chi phí phí ngân hàng đại lý | 15.000 | |
| Phải trả hoàn tiền chuyển đến | | 8.000.000 |

Khi ghi Có khách hàng, ghi Nợ phải trả hoàn 8.000.000 VND và ghi Có tiền gửi khách hàng 8.000.000 VND. Nếu khách hàng chịu phí trung gian, nghĩa vụ phải trả/ghi Có có thể chỉ là 7.985.000 VND; phần phí phải được chứng minh và thể hiện riêng. Hai cách xử lý không được trộn lẫn.

Nếu phí trung gian 15.000 VND được khấu trừ từ khoản hoàn và khách hàng chịu phí theo thỏa thuận, có thể theo dõi khoản phí phải thu khách hàng riêng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán tại đơn vị quyết toán | 7.985.000 | |
| Phải thu phí hoàn trả từ khách hàng | 15.000 | |
| Phải trả hoàn tiền chuyển đến | | 8.000.000 |

Khi phân bổ khoản hoàn cho khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hoàn tiền chuyển đến | 8.000.000 | |
| Tiền gửi khách hàng | | 7.985.000 |
| Phải thu phí hoàn trả từ khách hàng | | 15.000 |

Nếu ngân hàng thu phí riêng từ tài khoản khách hàng thay vì bù trừ, ghi nhận khoản phải thu/thu phí theo chính sách kế toán và lập bút toán thu riêng. Tên tài khoản cụ thể tùy sơ đồ tài khoản; điều kiện cốt lõi là phần gốc hoàn 8 triệu và phí 15 nghìn không bị gộp thành một giá trị gốc duy nhất.

## 9. Phê duyệt và quyền quyết định hoàn

Quyền phê duyệt phải dựa trên loại sự kiện, số tiền, lý do, trạng thái giao dịch gốc và chính sách ngân hàng. Không chỉ dựa vào số tiền hoàn.

| Tình huống | Kiểm soát nghiệp vụ cần có |
|---|---|
| Return tự động do mã lỗi chuẩn, chưa ghi Có người hưởng | Có thể xử lý theo quy tắc tự động đã được phê duyệt; lưu mã lỗi và bằng chứng tuyến |
| Hoàn toàn bộ theo yêu cầu khách hàng sau khi giao dịch đã ghi Có | Xác minh quyền yêu cầu, căn cứ thu hồi, trạng thái người hưởng và quy tắc tuyến; cần phê duyệt theo thẩm quyền |
| Hoàn một phần theo thỏa thuận | Xác minh số tiền, phần còn lại, sự đồng ý/căn cứ và giới hạn hoàn lũy kế |
| Hoàn phí gốc | Kiểm tra biểu phí, nguyên nhân lỗi, chính sách miễn/hoàn và chứng từ thu ban đầu |
| Thu phí hoàn trả | Kiểm tra điều khoản, bên chịu phí và việc đã thông báo/chấp thuận |
| Hoàn khác đồng tiền | Kiểm tra tỷ giá, bên chịu chênh lệch, số tiền gốc và phí |
| Có phong tỏa/cảnh báo tuân thủ | Chuyển bộ phận có thẩm quyền; không tự động trả hoặc ghi Có |
| Số tiền hoàn vượt phần gốc còn lại | Chặn giao dịch và chuyển tra soát/phê duyệt ngoại lệ |

Người lập yêu cầu hoàn không nên tự phê duyệt nếu quy định phân tách nhiệm vụ. Với tài khoản doanh nghiệp, cần kiểm tra mandate và số chữ ký; với hoàn phí hoặc bồi hoàn vượt biểu phí, cần cấp phê duyệt tương ứng. Lưu người lập, người duyệt, lý do, thời điểm và chứng cứ.

## 10. Trạng thái vòng đời hoàn trả

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Chưa đủ điều kiện | Chưa có căn cứ hoặc hồ sơ hoàn | Bổ sung bằng chứng/tra soát |
| Chờ phê duyệt | Đã lập đề nghị hoàn | Kiểm tra thẩm quyền và số tiền |
| Đã phê duyệt | Được phép thực hiện theo phạm vi đã duyệt | Tạo thông điệp/lệnh hoàn |
| Đã gửi lệnh hoàn | Đã gửi yêu cầu ra tuyến | Chờ phản hồi; không gửi lặp |
| Được chấp nhận/đang xử lý | Bên nhận lệnh hoàn đã chấp nhận | Theo dõi quyết toán |
| Đã quyết toán hoàn | Tiền đã quay về ngân hàng theo quy tắc tuyến | Đối chiếu số tiền và phí |
| Chờ ghi Có khách hàng | Tiền đã nhận, còn bước phân bổ/ghi Có | Kiểm tra tài khoản và ghi Có |
| Đã ghi Có một phần | Khách hàng nhận một phần gốc | Theo dõi phần còn lại |
| Đã ghi Có toàn bộ | Toàn bộ gốc còn phải hoàn đã được ghi Có | Đối soát phí và đóng hồ sơ |
| Bị từ chối/không thực hiện | Lệnh hoàn không được chấp nhận hoặc thất bại | Xác định nguyên nhân, xử lý lại theo quy tắc |
| Đang tra soát | Kết quả hoặc số tiền chưa rõ | Tra cứu đối tác và sổ cái |

Trạng thái hoàn gốc và trạng thái phí nên được theo dõi riêng. Ví dụ, gốc đã hoàn đủ nhưng phí ban đầu đang chờ quyết định hoàn; không giữ toàn bộ lệnh ở trạng thái “đang hoàn” nếu phần gốc đã hoàn tất. Ngược lại, phí đã hoàn không có nghĩa tiền gốc đã quay về.

## 11. Phân biệt retry lệnh hoàn với nhiều lần hoàn hợp lệ

Lệnh hoàn cũng có thể bị gửi lại do timeout. Nếu không nhận diện mã lệnh hoàn gốc, ngân hàng có thể trả tiền hai lần cho cùng một giao dịch.

**Retry cùng lệnh hoàn:** cùng mã sự kiện hoàn, cùng lệnh chuyển gốc, cùng số tiền và cùng chỉ thị đã được phê duyệt. Lần gửi lại phải trả về trạng thái của lệnh hoàn gốc; không tạo thêm khoản phải trả, thông điệp thanh toán hoặc bút toán ghi Có khách hàng.

**Nhiều lần hoàn một phần hợp lệ:** mỗi lần có mã sự kiện riêng, số tiền riêng, căn cứ và phê duyệt phù hợp; tổng gốc đã hoàn không vượt số tiền gốc còn có thể hoàn. Đây là nhiều sự kiện hoàn cho cùng một lệnh gốc, không phải retry.

**Hai giao dịch gốc riêng:** khách hàng có hai lệnh chuyển độc lập, mỗi lệnh có mã riêng. Nếu cả hai cần hoàn, mỗi lệnh có hồ sơ hoàn riêng dù số tiền, người nhận và lý do giống nhau.

| Dấu hiệu | Retry cùng lệnh hoàn | Nhiều lần hoàn một phần | Hoàn hai giao dịch gốc |
|---|---|---|---|
| Mã giao dịch gốc | Một mã | Một mã | Hai mã |
| Mã sự kiện hoàn | Cùng mã | Mỗi lần một mã | Mỗi lệnh có mã hoàn riêng |
| Số tiền | Cùng số tiền của sự kiện gốc | Các phần tiền khác nhau | Theo từng giao dịch gốc |
| Tổng hoàn lũy kế | Không tăng do retry | Tăng theo từng lần quyết toán | Theo dõi riêng từng gốc |
| Bút toán ghi Có | Một lần | Mỗi phần được quyết toán một lần | Một bộ cho từng giao dịch |

Nếu một lệnh hoàn 8.000.000 VND bị gửi lại cùng mã do timeout, ngân hàng không ghi Có 16.000.000 VND. Nếu khách hàng được hoàn lần một 8 triệu và lần hai 7 triệu theo hai quyết định riêng, hai sự kiện có mã riêng và tổng gốc hoàn là 15 triệu.

## 12. Đối soát số tiền hoàn, phí và số dư

Đối soát cần nối giao dịch gốc, thông điệp hoàn, tài khoản quyết toán, khoản phải trả hoàn, tài khoản khách hàng và các khoản phí/thuế.

Các nội dung tối thiểu:

1. Mã giao dịch gốc, số tiền gốc, đồng tiền và trạng thái ghi Nợ/ghi Có ban đầu.
2. Mã sự kiện hoàn, số tiền yêu cầu, số tiền được chấp nhận, số tiền đã quyết toán và số tiền đã ghi Có.
3. Tổng gốc đã hoàn lũy kế và phần gốc còn có thể hoàn.
4. Phí gốc đã thu, phần phí được hoàn, phí hoàn trả và phí trung gian thực tế.
5. Thuế trên phí và bút toán điều chỉnh thuế nếu có.
6. Tỷ giá, đồng tiền, ngày giá trị và chênh lệch quy đổi.
7. Bút toán tài khoản thanh toán, phải trả hoàn, tiền gửi khách hàng và thu nhập/chi phí phí.
8. Người lập/duyệt, lý do, chứng từ và trạng thái xử lý.

Đối soát phải so cả số lượng và giá trị theo từng mã gốc và từng sự kiện hoàn. Tổng giá trị hoàn có thể khớp nhưng một khoản bị ghi Có hai lần và một khoản khác chưa được ghi Có. Số lượng sự kiện có thể đúng nhưng phí bị hạch toán nhầm vào tiền gốc.

### 12.1. Các trường hợp lệch cần phát hiện

- Đã nhận tiền hoàn ở tài khoản quyết toán nhưng chưa ghi nhận khoản phải trả hoàn.
- Đã ghi Có khách hàng nhưng khoản phải trả hoàn chưa giảm.
- Một mã hoàn có hai bút toán ghi Có khách hàng.
- Tổng gốc hoàn lũy kế vượt gốc ban đầu.
- Phí trung gian bị trừ nhưng không có sao kê/chứng từ.
- Phí gốc bị hoàn hai lần hoặc hoàn sai số tiền.
- Thuế trên phí không được điều chỉnh dù khoản phí đã hoàn.
- Số tiền ngoại tệ nhận lại khác số tiền ghi Có do quy đổi nhưng không có tỷ giá/căn cứ.
- Lệnh hoàn bị từ chối nhưng hồ sơ vẫn ở trạng thái đã hoàn.

Mỗi khoản lệch phải có mã giao dịch, số tiền, đồng tiền, loại chênh lệch, chặng cuối đã xác nhận, người xử lý và thời hạn. Không đóng đối soát chỉ vì tổng tài khoản suspense/phải trả bằng tổng tiền dự kiến.

## 13. Timeout, tải cao và kết quả chưa rõ

Trong giờ cao điểm hoặc khi hệ thống thanh toán chậm, lệnh hoàn có thể timeout sau khi gửi. Ngân hàng không thể kết luận lệnh hoàn thất bại chỉ vì chưa nhận phản hồi.

Yêu cầu nghiệp vụ cần quy định:

- **Độ trễ:** đo thời gian từ khi lập/phê duyệt lệnh hoàn đến khi bên nhận chấp nhận, tiền quyết toán về và khách hàng được ghi Có; theo dõi SLA, p95/p99, tỷ lệ pending và tuổi hồ sơ.
- **Tính đúng số dư:** chỉ ghi Có khách hàng theo số tiền đã nhận/được xác nhận hoặc theo cơ chế cấp tín dụng/ứng trước được phê duyệt; không ghi Có hai lần do retry.
- **Giới hạn hoàn lũy kế:** cập nhật số gốc đã hoàn và số đang chờ; các yêu cầu đồng thời không được vượt số gốc còn có thể hoàn.
- **Phí tách riêng:** phí gốc, phí hoàn trả, phí trung gian và thuế phải có trạng thái/bút toán riêng; retry không thu phí thêm.
- **Kết quả chưa rõ:** tra cứu mã hoàn gốc, tham chiếu thông điệp, tài khoản quyết toán, tài khoản phải trả hoàn và lịch sử ghi Có trước khi gửi lại.
- **Đối soát:** so giao dịch gốc, từng sự kiện hoàn, số tiền quyết toán, số ghi Có khách hàng, phí và tỷ giá; so cả số lượng lẫn giá trị.

Khi hai yêu cầu hoàn một phần đến đồng thời cho cùng lệnh gốc, ngân hàng phải kiểm tra phần gốc còn có thể hoàn sau khi tính cả khoản đã quyết toán và khoản đang được giữ chỗ cho yêu cầu hoàn đã chấp nhận. Nếu hai yêu cầu cùng muốn sử dụng một phần gốc, chỉ yêu cầu được chấp nhận theo thứ tự và thẩm quyền mới được giữ phần đó; yêu cầu còn lại phải chờ hoặc bị từ chối.

Không đặt một SLA chung cho mọi tuyến. Phải xác định rõ điểm bắt đầu/kết thúc, đồng tiền, loại return/refund, thời gian ngân hàng trung gian và thời hạn xử lý ngoại lệ. Dù tải cao, tổng gốc hoàn không vượt gốc, phí không bị thu trùng và số dư khách hàng phải chính xác.

## 14. Ví dụ tổng hợp hoàn nhiều lần và phí

Khách hàng chuyển 20.000.000 VND và bị ghi Nợ phí gốc 10.000 VND. Ngân hàng nhận trả lại một phần 8.000.000 VND; ngân hàng trung gian khấu trừ phí 15.000 VND. Theo hợp đồng, khách hàng chịu phí trung gian; phí gốc không được hoàn; không có phí hoàn trả riêng.

**Lần hoàn thứ nhất:**

- Gốc ban đầu: 20.000.000 VND.
- Gốc được return: 8.000.000 VND.
- Phí trung gian khấu trừ: 15.000 VND.
- Tiền thực nhận và ghi Có khách hàng: 7.985.000 VND.
- Gốc hoàn lũy kế: 8.000.000 VND.
- Gốc còn có thể hoàn: 12.000.000 VND.
- Phí gốc còn giữ: 10.000 VND.

**Lần hoàn thứ hai:**

Ngân hàng nhận tiếp tục trả 12.000.000 VND, không phát sinh phí trung gian. Ngân hàng ghi Có khách hàng 12.000.000 VND. Gốc hoàn lũy kế đạt 20.000.000 VND; gốc còn có thể hoàn bằng 0.

**Đối chiếu sau hai lần:**

| Thành phần | Số tiền |
|---|---:|
| Tổng gốc ban đầu | 20.000.000 VND |
| Gốc hoàn lần 1 | 8.000.000 VND |
| Gốc hoàn lần 2 | 12.000.000 VND |
| Gốc hoàn lũy kế | 20.000.000 VND |
| Phí trung gian khách hàng chịu | 15.000 VND |
| Phí chuyển ban đầu không hoàn | 10.000 VND |
| Tổng tiền ghi Có khách hàng | 19.985.000 VND |

Tác động ròng đối với khách hàng là đã chịu 25.000 VND phí theo giả định. Hồ sơ phải cho thấy gốc đã hoàn đủ 20 triệu, còn 15 nghìn là phí trung gian và 10 nghìn là phí ban đầu không hoàn. Không được ghi gốc hoàn là 19.985.000 VND vì như vậy sẽ sai giới hạn hoàn lũy kế.

Nếu lần hoàn thứ hai bị gửi lại cùng mã sau timeout, ngân hàng chỉ ghi Có 12.000.000 VND một lần. Nếu nhận thêm một yêu cầu hoàn 1.000.000 VND cho cùng lệnh gốc, phải chặn vì gốc còn có thể hoàn bằng 0; nếu đó là khoản bồi hoàn/chi phí khác, phải lập hồ sơ riêng và phê duyệt theo căn cứ tương ứng.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Chức năng hoàn toàn bộ, hoàn một phần và xử lý phí được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Phân biệt đúng loại sự kiện:** return, recall và refund được phân loại rõ; không coi yêu cầu recall là tiền đã thu hồi hoặc refund là đảo bút toán gốc.
2. **Xác định đúng gốc:** lưu số tiền gốc, đồng tiền, mã giao dịch, số đã hoàn, số đang chờ và số còn có thể hoàn.
3. **Giới hạn hoàn lũy kế:** tổng gốc đã hoàn không vượt gốc ban đầu; yêu cầu vượt phần còn lại bị chặn hoặc chuyển ngoại lệ.
4. **Hoàn toàn bộ đúng:** chỉ đánh dấu hoàn toàn bộ khi toàn bộ gốc còn phải hoàn đã được quyết toán và ghi Có theo quy tắc.
5. **Hoàn một phần đúng:** từng lần hoàn có mã sự kiện, số tiền, căn cứ và trạng thái riêng; phần gốc còn lại được theo dõi chính xác.
6. **Không tính phí vào gốc:** phí gốc, phí hoàn, phí trung gian, thuế và chênh lệch tỷ giá được theo dõi riêng; không làm sai giới hạn hoàn gốc.
7. **Hoàn phí có căn cứ:** phí ban đầu chỉ được hoàn theo biểu phí/chính sách; số hoàn, lý do, chứng từ và thuế điều chỉnh được lưu.
8. **Thu phí hoàn trả đúng:** chỉ thu khi có căn cứ và bên chịu phí rõ; không tự khấu trừ vào tiền gốc nếu điều khoản không cho phép.
9. **Xử lý tỷ giá đúng:** hoàn khác đồng tiền lưu tỷ giá, thời điểm, số tiền gốc, số tiền quy đổi và bên chịu chênh lệch; không nhầm chênh lệch tỷ giá với gốc đã hoàn.
10. **Bút toán cân bằng:** nhận tiền hoàn, ghi nhận phải trả, ghi Có khách hàng, hoàn phí và thu phí có tổng Nợ bằng tổng Có, tham chiếu lệnh gốc và sự kiện hoàn.
11. **Phê duyệt đúng thẩm quyền:** hoàn toàn bộ, một phần, hoàn phí, thu phí và ngoại lệ tuân thủ mandate/hạn mức; có phân tách người lập và người duyệt theo quy định.
12. **Phân biệt retry với nhiều lần hoàn:** retry cùng mã không tạo thêm bút toán/ghi Có; nhiều lần hoàn một phần có mã riêng và tổng lũy kế trong giới hạn; hai giao dịch gốc riêng được theo dõi riêng.
13. **Xử lý timeout:** tra cứu mã hoàn gốc, clearing/settlement, khoản phải trả và lịch sử ghi Có trước khi gửi lại; không đánh dấu hoàn thành khi chỉ mới gửi thông điệp.
14. **Đối soát đầy đủ:** khớp giao dịch gốc, từng lần hoàn, phí, thuế, tỷ giá, tài khoản quyết toán, phải trả hoàn và sao kê theo số lượng lẫn giá trị.
15. **Đáp ứng SLA khi tải cao:** đo độ trễ phê duyệt, gửi, quyết toán và ghi Có theo SLA/p95/p99; các yêu cầu đồng thời không vượt giới hạn gốc và không tạo hoàn trùng.
16. **Có lịch sử kiểm toán:** lưu chỉ thị gốc, từng sự kiện hoàn, phí, chứng từ, người lập/duyệt, bút toán, phản hồi đối tác và kết quả đối soát để tái dựng toàn bộ vòng đời.

## 16. Kết luận

Hoàn toàn bộ và hoàn một phần phải được xác định trên số tiền gốc của giao dịch, trong khi phí ban đầu, phí hoàn trả, phí trung gian, thuế và chênh lệch tỷ giá được theo dõi riêng. Ngân hàng cần tính số gốc còn có thể hoàn sau mỗi lần quyết toán, phân biệt khoản đã gửi yêu cầu với khoản đã thực sự nhận và ghi Có, đồng thời chỉ hoàn phí hoặc thu phí khi có căn cứ.

Retry cùng một lệnh hoàn không tạo thêm lần ghi Có; nhiều lần hoàn một phần hợp lệ phải có mã sự kiện và phê duyệt riêng; hai giao dịch gốc độc lập được xử lý riêng. Khi timeout hoặc tải cao, phải đối chiếu mã gốc, số hoàn lũy kế, tài khoản quyết toán, khoản phải trả, phí và bút toán trước khi gửi lại hoặc đóng hồ sơ. Cách kiểm soát này giúp ngân hàng không hoàn vượt gốc, không trả tiền hai lần và giải thích được số tiền ròng khách hàng nhận.
