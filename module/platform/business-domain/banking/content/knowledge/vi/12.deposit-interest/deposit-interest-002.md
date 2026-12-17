# Ngày bắt đầu hưởng lãi và ngày ngừng tính lãi

Trong nghiệp vụ tiền gửi, ngày khách hàng nhìn thấy giao dịch trên ứng dụng, ngày ngân hàng nhận tiền, ngày giá trị và ngày ghi sổ có thể khác nhau. Chọn sai ngày bắt đầu hoặc ngày kết thúc tính lãi sẽ làm sai tiền lãi, số dư tiền gửi, nghĩa vụ phải trả của ngân hàng và báo cáo đối soát. Vì vậy, mỗi khoản tiền gửi phải có mốc thời gian có hiệu lực rõ ràng, căn cứ theo sản phẩm, hợp đồng và quy tắc thanh toán.

Ngày bắt đầu hưởng lãi thường gắn với ngày ngân hàng thực sự nhận được tiền gửi và ngày giá trị được xác định theo thỏa thuận. Ngày ngừng tính lãi gắn với ngày rút, tất toán hoặc đáo hạn theo quy tắc của sản phẩm. Không mặc định ngày nhập dữ liệu là ngày bắt đầu tính lãi; cũng không mặc định ngày khách hàng gửi yêu cầu rút là ngày ngân hàng ngừng tính lãi.

Bài này tập trung vào tiền gửi thanh toán, tiền gửi tiết kiệm và tiền gửi có kỳ hạn: xác định ngày bắt đầu/kết thúc tính lãi, xử lý giao dịch đến sau giờ chốt, ngày nghỉ, thay đổi số dư, rút trước hạn, đáo hạn, tái tục và hạch toán lãi. Công thức và ngày minh họa sử dụng quy ước ACT/365 để dễ kiểm tra; ngân hàng phải áp dụng đúng cơ sở tính ngày, cách làm tròn, lãi suất và quy tắc hiệu lực trong hợp đồng cùng quy định hiện hành.

## 1. Các mốc thời gian trong một khoản tiền gửi

### 1.1. Ngày khách hàng yêu cầu giao dịch

Đây là ngày khách hàng lập yêu cầu nộp tiền, chuyển tiền, mở tiền gửi, tất toán hoặc rút một phần. Ngày yêu cầu chứng minh thời điểm khách hàng đưa ra chỉ thị. Nó không luôn là ngày tiền đã được ngân hàng nhận hoặc ngày tiền bắt đầu sinh lãi.

Ví dụ, khách hàng tạo lệnh chuyển tiền vào tối thứ Sáu sau giờ chốt của kênh. Ngân hàng thụ hưởng chỉ nhận được tiền đã quyết toán vào ngày làm việc tiếp theo. Ngày khách hàng lập lệnh và ngày giá trị của khoản tiền có thể khác nhau.

### 1.2. Ngày nhận tiền

Ngày nhận tiền là ngày ngân hàng nhận được tiền mặt, tiền chuyển đến hoặc giá trị thanh toán theo quy tắc của phương thức nhận. Với tiền mặt tại quầy, cần xác định lúc ngân hàng đã kiểm đếm, chấp nhận và xác nhận nhận tiền. Với chuyển khoản, cần phân biệt thông điệp báo có với việc ngân hàng đã nhận giá trị thanh toán.

Ngày nhận tiền là dữ kiện quan trọng nhưng chưa đủ để kết luận ngày bắt đầu tính lãi nếu hợp đồng quy định ngày giá trị khác, giao dịch thuộc loại chờ thu hoặc tiền chưa được phép ghi có.

### 1.3. Ngày giá trị (value date)

Ngày giá trị là ngày được dùng để xác định thời điểm khoản tiền có hiệu lực đối với việc tính lãi và/hoặc các nghĩa vụ tài chính theo sản phẩm, kênh thanh toán và thỏa thuận. Ngày giá trị có thể trùng với ngày nhận tiền hoặc ngày ghi sổ, nhưng cũng có thể khác.

Ngân hàng phải xác định ngày giá trị theo quy tắc cụ thể của giao dịch. Không tự lấy ngày thông điệp đến, ngày hiển thị trên ứng dụng hoặc ngày xử lý batch làm ngày giá trị nếu quy tắc sản phẩm không quy định như vậy.

### 1.4. Ngày ghi sổ (posting date)

Ngày ghi sổ là ngày bút toán được ghi vào sổ tài khoản hoặc sổ kế toán. Bút toán có thể được xử lý sau ngày giá trị do cut-off, ngày nghỉ, xử lý theo lô hoặc đối soát. Khi đó, hệ thống cần lưu cả ngày ghi sổ và ngày giá trị để tính lãi đúng, đồng thời giữ được dấu vết kiểm toán.

Ví dụ, tiền chuyển đến có ngày giá trị thứ Hai nhưng bút toán được đồng bộ vào hệ thống tài khoản vào sáng thứ Ba theo quy trình xử lý. Nếu quy tắc sản phẩm xác định ngày giá trị là thứ Hai, việc ghi sổ ngày thứ Ba không tự động làm lùi ngày bắt đầu tính lãi sang thứ Ba.

### 1.5. Ngày bắt đầu tính lãi

Đây là mốc bắt đầu của khoảng thời gian mà số tiền gửi được tính lãi. Mốc này phải được xác định từ ngày nhận tiền, ngày giá trị, ngày mở tiền gửi hoặc điều kiện khác ghi trong hợp đồng. Nếu khoản tiền chưa đủ điều kiện được ghi nhận là tiền gửi, chưa được tính lãi như số dư tiền gửi đã xác lập.

### 1.6. Ngày kết thúc tính lãi

Đây là mốc kết thúc khoảng thời gian tính lãi cho số tiền hoặc kỳ hạn tương ứng. Ngày này có thể gắn với ngày liền trước ngày rút, ngày tất toán, ngày đáo hạn hoặc mốc được quy định trong hợp đồng. Cần xác định rõ ngày cuối có được tính hay không để tránh tính thừa hoặc thiếu một ngày.

### 1.7. Ngày thanh toán lãi và ngày nhập lãi vào gốc

Ngày thanh toán lãi là ngày ngân hàng thực trả lãi cho khách hàng hoặc ghi có lãi vào tài khoản nhận. Ngày nhập lãi vào gốc (capitalization) là ngày khoản lãi được cộng vào số tiền gốc để tiếp tục tính lãi theo điều khoản sản phẩm.

Lãi có thể đã phát sinh theo ngày nhưng chưa đến ngày trả. Trong giai đoạn đó, ngân hàng có thể ghi nhận lãi phải trả/accrued interest; khoản lãi này chưa mặc nhiên là số dư khả dụng hoặc tiền gốc của khách hàng. Chỉ khi được thanh toán hoặc nhập gốc theo đúng quy tắc, số dư tài khoản nhận/gốc mới thay đổi.

## 2. Quy tắc xác định ngày bắt đầu hưởng lãi

### 2.1. Mở tài khoản nhưng chưa có tiền

Việc mở tài khoản, ký thỏa thuận hoặc cấp số tài khoản tự thân không tạo ra tiền gửi và không làm phát sinh lãi trên số dư bằng không. Lãi chỉ bắt đầu khi có số tiền được ghi nhận hợp lệ và ngày giá trị có hiệu lực theo sản phẩm.

Nếu tài khoản được mở trong ngày nhưng tiền nộp vào ngày hôm sau, không tính lãi từ ngày mở tài khoản chỉ vì hồ sơ đã hoàn tất. Nếu khách hàng mở tiền gửi có kỳ hạn với số tiền được chuyển từ tài khoản khác, ngày bắt đầu phải theo ngày giá trị của giao dịch chuyển vào và điều khoản mở tiền gửi.

### 2.2. Nộp tiền mặt tại quầy

Với khoản nộp tiền mặt, ngân hàng xác định thời điểm nhận tiền sau khi kiểm đếm và chấp nhận số tiền thực tế. Chứng từ phải thể hiện số tiền ngân hàng nhận, loại tiền, ngày giao dịch, tài khoản nhận và ngày giá trị theo quy định.

Nếu khách hàng đưa 10.000.000 VND nhưng kiểm đếm chỉ xác nhận 9.900.000 VND, số tiền được tính vào tiền gửi là 9.900.000 VND khi giao dịch được chấp nhận. 100.000 VND không được tính lãi vì ngân hàng chưa nhận số tiền đó. Nếu tiền đã nhận nhưng đang chờ xác minh hoặc xử lý tiền nghi giả, không tự ghi nhận toàn bộ vào số dư sinh lãi.

Giao dịch nộp tiền sau giờ chốt có thể được xử lý theo ngày giao dịch hoặc ngày giá trị kế tiếp tùy sản phẩm và quy tắc công bố. Cần hiển thị rõ cho khách hàng; không tự lùi ngày giá trị hoặc tính lãi sớm hơn căn cứ cho phép.

### 2.3. Chuyển khoản nội bộ

Với chuyển tiền giữa hai tài khoản trong cùng ngân hàng, ngày giá trị được xác định theo quy tắc nội bộ và thời điểm hiệu lực của bút toán. Khi tiền được chuyển từ tài khoản nguồn sang tiền gửi của người nhận, cần bảo đảm không tính lãi đồng thời cho cùng số tiền ở cả hai tài khoản trong một khoảng thời gian trái với quy tắc sản phẩm.

Nếu lệnh chuyển bị từ chối trước khi ghi nợ, số dư nguồn không giảm và tài khoản nhận không phát sinh tiền gửi. Nếu nguồn đã bị ghi nợ nhưng khoản tiền chưa được ghi có cho người nhận, ngân hàng phải theo dõi khoản thanh toán đang xử lý; không tính lãi cho người nhận khi chưa đủ điều kiện và không để người gửi bị trừ tiền mà không có trạng thái đối soát.

### 2.4. Chuyển tiền từ ngân hàng khác

Thông điệp báo có hoặc thông báo người gửi đã chuyển tiền không nhất thiết chứng minh ngân hàng thụ hưởng đã nhận quyết toán. Ngân hàng cần xác định:

- Thời điểm nhận thông điệp thanh toán.
- Thời điểm ngân hàng nhận được giá trị thanh toán/quyết toán.
- Ngày giá trị do kênh thanh toán quy định.
- Thời điểm tài khoản khách hàng đủ điều kiện được ghi có.
- Quy tắc tính lãi của sản phẩm nhận tiền.

Nếu tiền chưa quyết toán, không cộng vào số dư tiền gửi sinh lãi. Nếu tiền đã quyết toán nhưng đang chờ xác định người thụ hưởng hoặc chứng từ bắt buộc, khoản tiền có thể được theo dõi ở tài khoản phải trả chờ xử lý; nó chưa phải số dư tiền gửi của khách hàng. Khi đủ điều kiện ghi có, áp dụng ngày giá trị theo quy tắc và lưu dấu vết nếu ngày ghi sổ khác ngày giá trị.

### 2.5. Séc và chứng từ chờ thu

Ngày khách hàng nộp séc không nhất thiết là ngày tiền bắt đầu sinh lãi. Ngân hàng phải xét ngày thu được tiền, ngày giá trị và điều kiện cho phép sử dụng khoản ghi có tạm thời. Nếu khoản tiền chỉ là chứng từ chờ thu, chưa được phép tính lãi như tiền gửi đã thu, không cộng vào số dư sinh lãi.

Nếu sản phẩm cho phép ghi có tạm thời và tính lãi trước khi hoàn tất thu hộ, hợp đồng phải nêu rõ cách tính và cách xử lý khi chứng từ bị trả. Khi bị trả, ngân hàng điều chỉnh khoản tiền và lãi liên quan theo quy tắc, không xóa giao dịch gốc.

### 2.6. Mở tiền gửi có kỳ hạn

Với tiền gửi có kỳ hạn, hồ sơ cần xác định ngày mở/nhận tiền, ngày giá trị, kỳ hạn, ngày đáo hạn, lãi suất, phương thức trả lãi và quy tắc tái tục. Ngày bắt đầu tính lãi là mốc hiệu lực của khoản tiền gửi theo hợp đồng, không nhất thiết là ngày nhân viên tạo bản ghi trên hệ thống.

Nếu tiền gửi được mở bằng tiền từ tài khoản thanh toán, cần xác định giao dịch trích tiền đã hoàn tất và tiền gửi có hiệu lực từ ngày nào. Không vừa tiếp tục tính lãi tiền gửi thanh toán trên toàn bộ tiền vừa tính lãi tiền gửi có kỳ hạn trên cùng số tiền trong cùng khoảng thời gian nếu giao dịch đã chuyển quyền số dư theo quy tắc.

## 3. Quy tắc xác định ngày ngừng tính lãi

### 3.1. Rút tiền gửi không kỳ hạn

Với tiền gửi không kỳ hạn, lãi thường được tính theo số dư thực tế từng ngày. Khi khách hàng rút tiền, số tiền rút không còn nằm trong số dư tính lãi từ ngày hiệu lực của giao dịch rút theo quy tắc sản phẩm. Số tiền còn lại tiếp tục được tính lãi.

Không dùng ngày khách hàng bắt đầu điền yêu cầu rút làm ngày ngừng tính lãi nếu giao dịch chưa được chấp nhận. Cũng không dùng ngày giao dịch được ghi sổ muộn hơn nếu ngày giá trị đã được xác định hợp lệ khác đi.

### 3.2. Tất toán tiền gửi có kỳ hạn đúng hạn

Ngày đáo hạn là mốc kết thúc kỳ hạn theo hợp đồng. Ngân hàng phải xác định khoảng tính lãi từ ngày bắt đầu đến mốc kết thúc theo quy ước bao gồm/loại trừ ngày đã công bố. Sau khi kỳ hạn kết thúc, khoản gốc được thanh toán, tái tục hoặc chuyển sang sản phẩm khác theo chỉ thị và điều khoản.

Nếu ngày đáo hạn rơi vào ngày nghỉ hoặc ngày hệ thống không thanh toán, cách xử lý phụ thuộc hợp đồng và quy tắc áp dụng: có thể chuyển ngày thanh toán sang ngày làm việc kế tiếp, xác định ngày giá trị riêng hoặc áp dụng cách tính lãi trong thời gian chờ. Không tự kéo dài kỳ hạn hoặc trả lãi thêm ngày nếu hợp đồng không quy định.

### 3.3. Rút trước hạn toàn bộ

Khi khách hàng tất toán trước hạn, phải xác định ngày hiệu lực của việc tất toán và mức lãi suất áp dụng cho thời gian thực gửi. Lãi có thể được tính lại theo mức lãi suất rút trước hạn hoặc quy tắc khác được thỏa thuận và pháp luật cho phép. Không lấy lãi suất kỳ hạn ban đầu áp cho toàn bộ thời gian nếu điều khoản rút trước hạn quy định mức khác.

Ngày ngừng tính lãi theo mức lãi suất cũ là mốc tất toán có hiệu lực. Hệ thống phải tính lại số lãi phải trả, so sánh với lãi đã tạm tính/đã trả, xác định khoản điều chỉnh và cập nhật nghĩa vụ phải trả. Nếu đã trả lãi định kỳ trước đó, cần xử lý phần chênh lệch theo hợp đồng, không tự ý trừ vào tài khoản khác.

### 3.4. Rút trước hạn một phần

Nếu sản phẩm cho phép rút một phần, chỉ số tiền rút ra ngừng tính lãi theo mốc hiệu lực; phần gốc còn lại tiếp tục hưởng lãi theo kỳ hạn/lãi suất được áp dụng. Một số sản phẩm có thể áp dụng lãi suất khác cho phần rút trước hạn hoặc yêu cầu duy trì số dư tối thiểu.

Hệ thống cần tách số tiền thành các phần có lịch sử riêng: gốc ban đầu, phần rút, gốc còn lại, lãi đã phát sinh, lãi điều chỉnh và lãi suất áp dụng. Không tính lãi tiếp trên toàn bộ gốc ban đầu sau khi đã rút một phần.

### 3.5. Đóng tài khoản hoặc chuyển đổi sản phẩm

Khi khách hàng đóng tài khoản, tiền gửi còn lại được tất toán hoặc chuyển đi theo quy trình. Ngày ngừng tính lãi của số tiền được tất toán phụ thuộc ngày giá trị và điều khoản. Nếu chỉ đóng tài khoản thanh toán nhưng còn một khoản tiền gửi có kỳ hạn độc lập, không tự động dừng tính lãi khoản tiền gửi đó nếu hợp đồng vẫn còn hiệu lực.

Khi chuyển đổi từ sản phẩm này sang sản phẩm khác, phải xác định thời điểm kết thúc lãi của sản phẩm cũ và thời điểm bắt đầu lãi của sản phẩm mới. Hai khoảng thời gian phải nối tiếp theo đúng ngày giá trị, không có khoảng trống hoặc chồng lấn trái quy tắc.

### 3.6. Phong tỏa hoặc giữ tiền không tự động dừng tính lãi

Phong tỏa, cầm cố hoặc giữ tiền thường hạn chế quyền sử dụng, nhưng không nhất thiết làm thay đổi số dư gốc hoặc dừng phát sinh lãi. Ngân hàng phải kiểm tra hợp đồng tiền gửi, hợp đồng bảo đảm, lệnh phong tỏa và quy định liên quan. Nếu khoản tiền vẫn là tiền gửi có hiệu lực, lãi có thể tiếp tục được tính dù khách hàng chưa được rút.

Chỉ dừng hoặc thay đổi cách tính lãi khi có căn cứ trong sản phẩm, hợp đồng hoặc quy định. Không dùng trạng thái `FROZEN` hoặc `HOLD` như một quy tắc tự động đặt lãi suất bằng 0.

## 4. Quy ước tính ngày và công thức lãi

### 4.1. Khoảng ngày bao gồm ngày đầu, loại trừ ngày cuối

Một cách biểu diễn phổ biến để tránh tính trùng ngày là khoảng tính lãi dạng `[ngày bắt đầu, ngày kết thúc)`: ngày bắt đầu được tính, ngày kết thúc không được tính. Theo cách biểu diễn này, tiền gửi có ngày bắt đầu 10/04 và ngày kết thúc 01/05 có 21 ngày tính lãi.

Tuy nhiên, quy tắc cụ thể phải theo hợp đồng và quy định áp dụng. Nếu sản phẩm định nghĩa khác, hệ thống phải thực hiện đúng định nghĩa đó và hiển thị được ngày đầu/ngày cuối đã dùng. Không để các màn hình dùng hai quy ước khác nhau cho cùng một khoản tiền gửi.

### 4.2. Công thức minh họa ACT/365

Với số dư và lãi suất không đổi trong một khoảng:

```text
Tiền lãi = Số tiền gốc x Lãi suất năm x Số ngày tính lãi / 365
```

Ví dụ gửi 100.000.000 VND, lãi suất 4,8%/năm, từ ngày 10/04 đến ngày 01/05 theo quy ước `[10/04, 01/05)`:

```text
Số ngày = 21
Tiền lãi = 100.000.000 x 4,8% x 21 / 365
         = 276.164,38 VND
```

Số tiền thực trả phụ thuộc quy tắc làm tròn, thuế (nếu có), phương thức trả lãi và cách tính được ghi trong hợp đồng. Nếu ngân hàng dùng cơ sở ngày khác, ví dụ ACT/360 hoặc quy ước riêng được phép, kết quả sẽ khác.

### 4.3. Lãi khi số dư thay đổi trong kỳ

Khi số dư hoặc lãi suất thay đổi, phải chia kỳ thành các đoạn mà số dư và lãi suất không đổi. Có thể biểu diễn:

```text
Tổng lãi kỳ
  = Tổng của từng đoạn:
    Số dư tính lãi x Lãi suất năm x Số ngày đoạn / Cơ sở ngày
```

Ví dụ khách hàng có 100.000.000 VND từ 10/04, nộp thêm 20.000.000 VND có ngày giá trị 15/04, kết thúc kỳ tính lãi ngày 01/05. Giả định ACT/365 và lãi suất 4,8%/năm không đổi:

| Đoạn | Số dư tính lãi | Khoảng ngày | Số ngày |
|---|---:|---|---:|
| 1 | 100.000.000 VND | [10/04, 15/04) | 5 |
| 2 | 120.000.000 VND | [15/04, 01/05) | 16 |

```text
Lãi = (100.000.000 x 4,8% x 5 / 365)
    + (120.000.000 x 4,8% x 16 / 365)
    = 318.246,58 VND
```

Không tính 120.000.000 VND cho toàn bộ 21 ngày vì 20.000.000 VND chỉ có hiệu lực từ ngày 15/04.

### 4.4. Ví dụ rút một phần

Khách hàng có 100.000.000 VND từ 10/04, rút 30.000.000 VND có ngày giá trị 20/04, kết thúc kỳ tính lãi ngày 01/05. Giả định sản phẩm cho phép rút một phần, lãi suất 4,8%/năm không đổi, ACT/365 và phần còn lại tiếp tục hưởng cùng lãi suất:

| Đoạn | Số dư tính lãi | Khoảng ngày | Số ngày |
|---|---:|---|---:|
| 1 | 100.000.000 VND | [10/04, 20/04) | 10 |
| 2 | 70.000.000 VND | [20/04, 01/05) | 11 |

```text
Lãi = (100.000.000 x 4,8% x 10 / 365)
    + (70.000.000 x 4,8% x 11 / 365)
    = 232.767,12 VND
```

Nếu sản phẩm áp dụng lãi suất rút trước hạn riêng cho 30.000.000 VND, phải tính phần rút theo lãi suất đó và phần còn lại theo điều khoản của khoản tiền gửi. Ví dụ trên chỉ minh họa cách chia số dư theo ngày giá trị.

### 4.5. Cơ sở ngày, năm nhuận và làm tròn

Ngân hàng phải cấu hình rõ cơ sở tính ngày được phép áp dụng: mẫu số 365, 366, 360 hoặc quy ước khác theo sản phẩm/quy định. Cần xác định cách xử lý năm nhuận, kỳ đi qua hai năm, ngày đầu/cuối, lãi suất thay đổi và cách làm tròn từng ngày hay cuối kỳ.

Không làm tròn từng giao dịch trung gian nếu quy tắc quy định cộng dồn rồi mới làm tròn; cũng không giữ quá nhiều chữ số rồi trả một kết quả khác với điều khoản. Kết quả tính lãi cần tái lập được từ gốc, lãi suất, ngày hiệu lực, số ngày, cơ sở ngày và quy tắc làm tròn.

## 5. Ảnh hưởng của ngày nghỉ, giờ chốt và xử lý theo lô

### 5.1. Giao dịch sau giờ chốt

Một giao dịch được nhập sau giờ chốt có thể mang ngày giao dịch kế tiếp hoặc ngày giá trị theo quy tắc riêng. Hệ thống phải lưu thời điểm thực tế, ngày giao dịch, ngày giá trị và ngày ghi sổ. Không tự động lấy ngày máy chủ hoặc ngày batch chạy làm ngày bắt đầu tính lãi.

Ví dụ khách hàng nộp tiền mặt lúc 17:30 sau giờ chốt 17:00. Nếu sản phẩm quy định giao dịch sau giờ chốt có ngày giá trị ngày làm việc kế tiếp, lãi bắt đầu từ ngày đó. Nếu sản phẩm và quy định cho phép ngày giá trị cùng ngày, áp dụng đúng quy tắc đã công bố. Nhân viên không tự chọn ngày có lợi hơn cho một bên.

### 5.2. Cuối tuần và ngày lễ

Tiền gửi thường tính lãi theo số ngày thực tế trong khoảng, bao gồm ngày nghỉ nếu số tiền vẫn có hiệu lực và hợp đồng tính theo ngày lịch. Ngày nghỉ có thể ảnh hưởng ngày nhận/ghi sổ hoặc ngày thanh toán nhưng không mặc nhiên loại khỏi số ngày tính lãi.

Với tiền gửi có kỳ hạn đáo hạn vào ngày nghỉ, phải áp dụng quy tắc trong hợp đồng về ngày thanh toán và lãi trong thời gian kéo dài (nếu có). Không tự động dời ngày bắt đầu của kỳ mới hoặc kéo dài kỳ cũ mà không có căn cứ.

### 5.3. Ngày giá trị lùi và điều chỉnh giao dịch

Một số giao dịch được điều chỉnh ngày giá trị do lỗi thanh toán hoặc quy tắc đối soát. Điều chỉnh ngày giá trị có thể làm thay đổi số ngày tính lãi và tiền lãi của cả tài khoản nguồn/đích. Việc sửa phải có lý do, bằng chứng từ kênh, phê duyệt và lịch sử trước/sau.

Không cho phép người dùng nhập lùi ngày tùy ý để tăng lãi. Nếu có bút toán điều chỉnh, phải tính lại phần lãi liên quan, xác định kỳ đã trả lãi có cần điều chỉnh không và bảo đảm không ghi nhận trùng phần lãi đã hạch toán.

### 5.4. Ngày giá trị khác ngày ghi sổ

Khi bút toán được ghi sổ sau ngày giá trị, hệ thống phải tính lãi theo ngày giá trị được xác nhận nếu hợp đồng/quy tắc yêu cầu. Cần lưu bằng chứng để giải thích vì sao khách hàng thấy tiền vào ngày thứ Ba nhưng tiền lãi được tính từ thứ Hai. Nếu không có căn cứ cho ngày giá trị sớm hơn, không tự áp dụng hồi tố.

## 6. Thay đổi lãi suất và số tiền gốc

### 6.1. Lãi suất cố định

Với tiền gửi lãi suất cố định, lãi suất áp dụng trong kỳ theo thỏa thuận tại thời điểm mở hoặc tái tục. Ngày bắt đầu/kết thúc kỳ hạn và số tiền gốc phải được lưu cùng phiên bản điều khoản. Thay đổi lãi suất niêm yết sau ngày mở không tự động thay lãi suất đã cam kết cho kỳ đang chạy.

### 6.2. Lãi suất thả nổi hoặc điều chỉnh theo kỳ

Nếu sản phẩm có lãi suất biến đổi, cần lưu từng mức lãi suất và ngày hiệu lực. Kỳ tính lãi được chia tại ngày thay đổi. Không áp dụng lãi suất mới cho các ngày trước ngày hiệu lực nếu không có căn cứ điều chỉnh hồi tố.

Ví dụ gốc 100.000.000 VND hưởng 4,5%/năm từ 01/06 đến 15/06; lãi suất mới 4,8% có hiệu lực từ 15/06. Kỳ kết thúc 01/07. Theo quy ước `[ngày đầu, ngày cuối)` và ACT/365, tính hai đoạn: [01/06,15/06) với 14 ngày ở 4,5%, và [15/06,01/07) với 16 ngày ở 4,8%.

### 6.3. Nộp thêm tiền

Nếu sản phẩm cho phép nộp thêm, khoản tăng gốc bắt đầu hưởng lãi từ ngày giá trị của lần nộp thêm, không hồi tố về ngày mở khoản tiền gửi ban đầu. Nếu mỗi lần nộp tạo một chứng chỉ/khoản tiền gửi riêng, mỗi khoản có kỳ hạn và ngày đáo hạn riêng.

### 6.4. Rút một phần hoặc giảm gốc

Khi rút một phần, số tiền rút ra ngừng tính lãi từ ngày hiệu lực theo điều khoản; phần còn lại tiếp tục tính lãi nếu sản phẩm cho phép. Nếu việc rút một phần làm thay đổi lãi suất hoặc kỳ hạn của phần còn lại, phải lưu quyết định và ngày hiệu lực mới.

### 6.5. Nhập lãi vào gốc

Nếu lãi được nhập vào gốc theo kỳ, khoản lãi chỉ trở thành gốc mới từ ngày capitalization có hiệu lực. Trước ngày đó, lãi phát sinh là khoản phải trả hoặc khoản lãi chờ thanh toán theo cách hạch toán của ngân hàng. Sau ngày nhập gốc, số dư mới được dùng để tính lãi cho giai đoạn tiếp theo nếu sản phẩm áp dụng lãi kép.

Không cộng lãi dự thu vào gốc từ đầu kỳ khi hợp đồng chỉ cho phép nhập lãi vào cuối kỳ. Làm như vậy sẽ tính lãi kép sớm hơn thỏa thuận.

## 7. Đáo hạn, tái tục và tất toán

### 7.1. Đáo hạn và thanh toán gốc/lãi

Đến ngày đáo hạn, ngân hàng tính lãi đến mốc kết thúc theo hợp đồng, xác định số tiền lãi, thuế/phí (nếu có), gốc và phương thức chi trả. Gốc/lãi có thể được chuyển vào tài khoản thanh toán, trả tiền mặt theo quy định hoặc tái tục theo chỉ thị.

Nếu khách hàng đã chọn nhận lãi định kỳ, phần lãi đã trả trước đó không được trả lại lần nữa tại ngày đáo hạn. Ngân hàng cần xác định kỳ nào đã thanh toán, kỳ nào còn phải trả và tổng số lãi cuối cùng.

### 7.2. Tái tục cả gốc và lãi

Nếu khách hàng chỉ thị tái tục cả gốc và lãi, khoản tiền mới có thể bằng gốc cũ cộng lãi được nhập gốc. Kỳ cũ kết thúc tại ngày đáo hạn; kỳ mới bắt đầu từ ngày hiệu lực tái tục. Cần xác định lãi suất mới, kỳ hạn mới, số tiền gốc mới và ngày đáo hạn mới.

Ví dụ gốc 100.000.000 VND, lãi đến hạn 1.000.000 VND. Nếu điều khoản cho phép tái tục cả gốc và lãi, gốc kỳ mới là 101.000.000 VND từ ngày bắt đầu kỳ mới. Không tính lãi kỳ mới trên 101.000.000 VND trước ngày capitalization/tái tục có hiệu lực.

### 7.3. Tái tục gốc, trả lãi

Nếu khách hàng chọn tái tục gốc và nhận lãi, gốc kỳ mới giữ nguyên theo số tiền được tái tục; khoản lãi được ghi có vào tài khoản nhận. Ngày bắt đầu kỳ mới và ngày ghi có lãi có thể là cùng ngày hoặc khác theo quy tắc thanh toán. Phải tránh vừa cộng lãi vào gốc vừa ghi có khoản lãi đó cho khách hàng.

### 7.4. Không tái tục

Nếu không tái tục, khoản tiền gửi kết thúc theo hợp đồng và gốc/lãi được chuyển sang tài khoản nhận hoặc trạng thái chờ chi trả. Nếu tài khoản nhận đóng, bị hạn chế hoặc không đủ điều kiện nhận, khoản tiền được theo dõi theo quy trình phải trả; không tự mở lại tài khoản hoặc chuyển sang tài khoản khác.

### 7.5. Rút trước hạn

Khi rút trước hạn, hệ thống cần xác định ngày yêu cầu, ngày tất toán có hiệu lực, số tiền rút, lãi suất áp dụng, lãi đã trả và phần lãi phải điều chỉnh. Với rút một phần, tính riêng phần rút và phần gốc còn lại. Với rút toàn bộ, chấm dứt kỳ tiền gửi và tất toán toàn bộ nghĩa vụ theo hợp đồng.

Nếu khách hàng yêu cầu tất toán nhưng ngân hàng chưa xác thực được chỉ thị hoặc chưa hoàn tất kiểm tra, khoản tiền gửi chưa nhất thiết dừng tính lãi ngay tại thời điểm tạo yêu cầu. Mốc ngừng lãi phải theo ngày giá trị của tất toán được chấp nhận.

## 8. Bút toán lãi và biến động số dư

### 8.1. Ghi nhận lãi phát sinh

Tùy chế độ kế toán và quy trình, ngân hàng có thể ghi nhận chi phí lãi và khoản lãi phải trả theo ngày hoặc theo kỳ. Bút toán khái niệm khi trích trước lãi:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | Số lãi phát sinh | |
| Lãi phải trả khách hàng | | Số lãi phát sinh |

Việc trích trước lãi làm tăng nghĩa vụ lãi phải trả của ngân hàng nhưng không nhất thiết làm tăng số dư tiền gửi hiển thị hoặc số dư khả dụng của khách hàng.

### 8.2. Thanh toán lãi vào tài khoản

Khi trả lãi vào tài khoản thanh toán, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | Số lãi thanh toán | |
| Tiền gửi phải trả khách hàng/tài khoản nhận | | Số lãi thực ghi có |

Số dư tài khoản nhận tăng vào ngày giá trị/ghi có theo quy tắc sản phẩm. Nếu có khấu trừ thuế hoặc khoản phải thu hợp lệ, phải thể hiện riêng phần lãi gộp, khoản khấu trừ và số lãi ròng.

### 8.3. Nhập lãi vào gốc

Khi nhập lãi vào gốc, ngân hàng chuyển khoản lãi phải trả sang nghĩa vụ tiền gửi gốc. Số dư gốc tăng từ ngày nhập lãi có hiệu lực và bắt đầu sinh lãi theo kỳ tiếp theo. Không ghi tăng gốc trước khi đến ngày capitalization.

### 8.4. Điều chỉnh lãi do thay đổi ngày giá trị

Nếu ngày giá trị được sửa hợp lệ, phải tính lại số ngày và số lãi của các kỳ bị ảnh hưởng. Phần chênh lệch được ghi nhận bằng bút toán điều chỉnh có tham chiếu giao dịch gốc, lý do và phê duyệt. Không sửa trực tiếp số tiền lãi đã trả hoặc xóa bút toán cũ.

### 8.5. Phân biệt lãi phát sinh, lãi đã trả và số dư gốc

| Chỉ tiêu | Ý nghĩa | Có làm tăng số dư gốc ngay không? |
|---|---|---|
| Lãi phát sinh/dự thu | Lãi tính được theo ngày nhưng chưa đến hạn thanh toán | Không, trừ khi hợp đồng quy định nhập gốc tại mốc đó |
| Lãi phải trả | Nghĩa vụ lãi đã được ghi nhận nhưng chưa thanh toán | Không |
| Lãi đã ghi có vào tài khoản nhận | Khách hàng đã nhận lãi vào tài khoản | Tăng số dư tài khoản nhận, không nhất thiết tăng gốc tiền gửi kỳ hạn |
| Lãi nhập gốc | Lãi được cộng vào gốc theo thỏa thuận | Có, từ ngày nhập gốc có hiệu lực |
| Lãi điều chỉnh/thu hồi | Điều chỉnh chênh lệch theo căn cứ | Tùy bút toán và thỏa thuận; phải liên kết kỳ gốc |

## 9. Ngoại lệ và quy tắc xử lý

| Tình huống | Rủi ro tính lãi | Cách xử lý nghiệp vụ |
|---|---|---|
| Mở tài khoản nhưng chưa có tiền | Tính lãi từ ngày mở tài khoản dù số dư bằng 0 | Chỉ bắt đầu khi tiền gửi có hiệu lực và có số dư tính lãi |
| Thông điệp chuyển đến nhưng chưa quyết toán | Tính lãi trên tiền chưa nhận | Không cộng vào số dư sinh lãi; chờ xác nhận thanh toán |
| Tiền đã quyết toán nhưng chờ xác định người nhận | Tính lãi cho tài khoản khách hàng khi chưa ghi có | Theo dõi khoản phải trả chờ xác định; ghi có theo ngày giá trị khi đủ điều kiện |
| Giao dịch sau giờ chốt | Lấy ngày nhập lệnh thay cho ngày giá trị | Áp dụng cut-off và ngày giá trị công bố; lưu thời điểm thực tế |
| Tiền đến ngày nghỉ | Bỏ ngày nghỉ khỏi số ngày tính lãi | Dùng số ngày theo hợp đồng; ngày nghỉ vẫn có thể nằm trong kỳ tính lãi |
| Bút toán ghi sổ muộn hơn ngày giá trị | Bắt đầu lãi muộn hoặc ghi lùi không có căn cứ | Dùng ngày giá trị hợp lệ và lưu bằng chứng đối soát |
| Rút tiền đang chờ xác thực | Dừng tính lãi ngay khi khách hàng bấm yêu cầu | Chỉ dừng tại mốc tất toán có hiệu lực theo hợp đồng |
| Rút trước hạn | Dùng lãi suất kỳ hạn ban đầu cho toàn bộ kỳ | Áp dụng quy tắc lãi suất rút trước hạn và tính lại phần liên quan |
| Rút một phần | Tiếp tục tính lãi trên toàn bộ gốc cũ | Chia số dư theo ngày giá trị; tính riêng phần rút và phần còn lại |
| Đáo hạn ngày nghỉ | Tự kéo dài kỳ hạn và tính thêm lãi | Áp dụng điều khoản ngày đáo hạn/ngày thanh toán |
| Tái tục cả gốc và lãi | Tính lãi kỳ mới trước khi nhập lãi vào gốc | Chỉ dùng gốc mới từ ngày tái tục/capitalization hiệu lực |
| Phong tỏa tiền gửi | Tự dừng lãi khi tài khoản bị phong tỏa | Kiểm tra hợp đồng; hạn chế sử dụng không tự động dừng lãi |
| Lãi suất thay đổi giữa kỳ | Áp dụng mức mới cho cả kỳ | Chia kỳ theo ngày hiệu lực của từng mức lãi suất |
| Giao dịch gửi lại cùng mã | Cộng gốc hoặc đặt lại ngày bắt đầu lãi lần hai | Tra cứu giao dịch gốc; không ghi tăng tiền hoặc tạo kỳ mới |
| Hai khoản tiền gửi độc lập cùng số tiền | Gộp thành một khoản và mất ngày giá trị riêng | Quản lý từng khoản/chứng chỉ; tổng hợp lãi theo từng khoảng hiệu lực |

### 9.1. Ngày giá trị bị điều chỉnh hồi tố

Nếu ngân hàng gửi hoặc hệ thống thanh toán xác nhận ngày giá trị cần sửa, phải xác định ảnh hưởng tới số dư sinh lãi, lãi đã trả, lãi phải trả và các báo cáo kỳ trước. Mọi điều chỉnh cần có chứng từ nguồn, lý do, người phê duyệt và lịch sử trước/sau. Không cho phép thay ngày giá trị chỉ để điều chỉnh lãi theo yêu cầu miệng.

### 9.2. Giao dịch đến muộn sau khi khoản tiền gửi đã tất toán

Nếu khoản tiền được xác định thuộc về khách hàng sau khi tài khoản/tiền gửi đã tất toán, ngân hàng cần xác định nghĩa vụ phải trả và ngày giá trị theo căn cứ. Không tự mở lại khoản tiền gửi cũ hoặc tính lãi tiếp trên khoản đã tất toán nếu hợp đồng không quy định. Nếu cần trả khoản lãi bổ sung do điều chỉnh ngày giá trị, ghi nhận thành khoản điều chỉnh riêng và liên kết kỳ tiền gửi gốc.

### 9.3. Tài khoản nhận lãi bị đóng hoặc hạn chế

Nếu tiền gửi đến ngày trả lãi nhưng tài khoản nhận đã đóng, ngân hàng không ghi có vào tài khoản không còn hiệu lực. Khoản lãi phải trả được theo dõi và chi trả theo phương thức hợp lệ sau khi xác minh khách hàng. Việc tài khoản nhận bị phong tỏa không nhất thiết làm mất nghĩa vụ trả lãi; cách xử lý khoản tiền phụ thuộc phạm vi lệnh và hợp đồng.

## 10. Gửi lại giao dịch và phân biệt khoản tiền gửi độc lập

### 10.1. Một giao dịch nộp tiền được gửi lại

Nếu cùng mã giao dịch nộp tiền hoặc cùng tham chiếu thanh toán được gửi lại do timeout, ngân hàng phải tra cứu bản ghi gốc. Lần gửi lại không tạo thêm tiền gốc, không tạo thêm một khoản tiền gửi và không đặt lại ngày bắt đầu tính lãi. Nếu giao dịch gốc đã được ghi có với ngày giá trị 10/04, retry ngày 11/04 vẫn trả trạng thái của giao dịch gốc và giữ nguyên ngày giá trị 10/04.

Nếu cùng mã nhưng số tiền, loại tiền hoặc tài khoản nhận khác, phải chuyển lỗi xung đột và tra soát. Không ghi tăng số dư theo bản tin đến sau.

### 10.2. Hai khoản nộp độc lập

Hai giao dịch có mã riêng và là hai lần nộp/chuyển tiền độc lập phải được ghi nhận riêng. Nếu cùng một tài khoản thanh toán nhận 10.000.000 VND ngày 10/04 và 5.000.000 VND ngày 12/04, số dư tính lãi thay đổi theo ngày giá trị: 10.000.000 VND trong đoạn đầu và 15.000.000 VND từ ngày 12/04. Không tính 15.000.000 VND từ ngày 10/04.

Với hai khoản tiền gửi có kỳ hạn riêng, mỗi khoản có ngày bắt đầu, kỳ hạn, lãi suất và ngày đáo hạn riêng. Không gộp chúng thành một hợp đồng nếu khách hàng chưa chỉ thị và sản phẩm không quy định tự động gộp.

### 10.3. Bảng phân biệt

| Trường hợp | Nhận diện | Kết quả tính lãi |
|---|---|---|
| Cùng mã giao dịch được gửi lại | Một giao dịch gốc, cùng nội dung | Một lần tăng gốc; giữ nguyên ngày giá trị và ngày bắt đầu lãi |
| Cùng mã nhưng khác số tiền/tài khoản | Xung đột dữ liệu | Không tạo gốc mới; tra soát và xác minh |
| Hai mã riêng, hai lần nộp độc lập | Hai giao dịch hợp lệ | Mỗi khoản có ngày giá trị riêng; tính lãi từ ngày hiệu lực của khoản đó |
| Hai khoản tiền gửi kỳ hạn riêng | Hai hợp đồng/chứng chỉ hoặc chỉ thị riêng | Tính lãi, đáo hạn và tái tục riêng |
| Một giao dịch được điều chỉnh ngày giá trị | Cùng giao dịch, có chứng từ sửa đổi | Tính lại lãi theo ngày giá trị đã được phê duyệt; lưu lịch sử điều chỉnh |

## 11. Đối soát lãi và yêu cầu khi tải cao

### 11.1. Dữ liệu cần đối chiếu

Đối soát lãi phải liên kết:

- Số tiền gốc và lịch sử biến động gốc.
- Ngày nhận tiền, ngày giá trị, ngày ghi sổ và ngày hiệu lực sản phẩm.
- Lãi suất, phiên bản biểu lãi suất và khoảng thời gian áp dụng.
- Quy ước ngày đầu/ngày cuối, cơ sở ngày, năm nhuận và quy tắc làm tròn.
- Ngày bắt đầu/kết thúc kỳ tính lãi, ngày đáo hạn và ngày tất toán.
- Lãi phát sinh, lãi phải trả, lãi đã thanh toán, lãi nhập gốc và khoản điều chỉnh.
- Mã giao dịch gốc, mã tham chiếu thanh toán và các lần retry.

### 11.2. Các sai lệch cần phát hiện

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Tính lãi sớm | Lãi bắt đầu trước ngày giá trị | Kiểm tra ngày nhận/quyết toán và điều khoản; điều chỉnh phần lãi sai |
| Tính lãi muộn | Ngày ghi sổ muộn làm lùi ngày bắt đầu dù value date hợp lệ | Dùng ngày giá trị theo căn cứ; ghi bút toán điều chỉnh nếu cần |
| Tính thừa một ngày | Ngày kết thúc bị tính hai lần | Kiểm tra quy ước bao gồm/loại trừ ngày cuối và chuẩn hóa khoảng ngày |
| Bỏ sót ngày nghỉ | Số ngày tính lãi ít hơn số ngày thực tế theo hợp đồng | Tính lại theo lịch và quy tắc ngày lịch/ngày làm việc |
| Dùng sai lãi suất | Mức mới áp dụng trước ngày hiệu lực | Chia kỳ theo phiên bản lãi suất và tính lại |
| Không giảm gốc sau rút một phần | Tiền lãi vẫn tính trên toàn bộ gốc | Tách đoạn số dư theo ngày giá trị rút |
| Tính lãi kỳ mới quá sớm | Lãi được nhập gốc trước ngày tái tục | Điều chỉnh ngày capitalization và tính lại lãi |
| Giao dịch retry làm tăng gốc | Cùng mã nhưng hai bút toán ghi Có | Xác định bản gốc, đảo bản trùng có phê duyệt, tính lại lãi |
| Hai giao dịch độc lập bị gộp | Hai mã riêng nhưng chỉ một lần tăng gốc | Khôi phục từng giao dịch và ngày giá trị tương ứng |

### 11.3. Đối soát cuối ngày/cuối kỳ

Cuối ngày, hệ thống cần đối chiếu số dư sinh lãi theo ngày giá trị với số dư sổ cái và các khoản điều chỉnh hợp lệ. Cuối kỳ, tổng lãi theo từng đoạn phải khớp với lãi phải trả, lãi đã trả và lãi nhập gốc. Chênh lệch phải được phân loại theo nguyên nhân: sai số dư, sai ngày giá trị, sai lãi suất, sai số ngày, sai cơ sở ngày, sai làm tròn hoặc bút toán trùng.

Giao dịch chưa rõ kết quả phải giữ nguyên mã tham chiếu và trạng thái chờ. Không tự tạo thêm giao dịch nộp tiền hoặc tất toán chỉ vì chưa nhận được phản hồi. Nếu bút toán đã ghi nhưng phản hồi bị timeout, chỉ gửi lại phản hồi theo cùng mã; không cộng gốc hoặc tính lãi lần thứ hai.

### 11.4. Yêu cầu khi tải giao dịch cao

Đo độ trễ riêng cho tiếp nhận giao dịch, xác định ngày giá trị, cập nhật số dư sinh lãi, tính lãi định kỳ, ghi lãi phải trả, thanh toán/tái tục và đối soát. Theo dõi thông lượng đỉnh, p95/p99, tỷ lệ timeout, số khoản chờ ngày giá trị và số khoản chênh lệch lãi.

Tăng tải không được làm thay đổi thứ tự hiệu lực của giao dịch hoặc làm một khoản tiền được tính lãi hai lần. Khi nhiều khoản nộp/rút đồng thời trên cùng tài khoản, mỗi giao dịch phải có ngày giá trị và trạng thái riêng; số dư tính lãi của từng ngày phải được xác định nhất quán. Khi kết quả thanh toán chưa rõ, phải đối soát trước khi ghi nhận lại gốc hoặc tính lại lãi.

## 12. Hồ sơ và dấu vết kiểm toán

Mỗi khoản tiền gửi cần lưu đủ dữ liệu để tái dựng tiền lãi tại bất kỳ ngày nào:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Khoản tiền gửi | Mã tài khoản/khoản tiền gửi, loại sản phẩm, loại tiền, số gốc, kỳ hạn |
| Mốc thời gian | Ngày yêu cầu, ngày nhận, ngày giá trị, ngày ghi sổ, ngày bắt đầu/kết thúc tính lãi, ngày đáo hạn/tất toán |
| Giao dịch | Mã giao dịch gốc, mã tham chiếu, số tiền tăng/giảm, nội dung và trạng thái quyết toán |
| Lãi suất | Mức lãi suất, loại cố định/thả nổi, phiên bản, ngày hiệu lực và nguồn áp dụng |
| Quy tắc tính | Cơ sở ngày, quy ước ngày đầu/cuối, năm nhuận, làm tròn và phương thức tính lãi |
| Kết quả lãi | Lãi phát sinh, lãi phải trả, lãi đã thanh toán, lãi nhập gốc, thuế/khấu trừ và điều chỉnh |
| Phê duyệt | Người/quy tắc duyệt ngoại lệ, thay đổi ngày giá trị, thay đổi lãi suất và tất toán |
| Lịch sử | Giá trị trước/sau, thời điểm sửa, lý do, người thực hiện và tài liệu chứng minh |

Không ghi đè ngày giá trị, lãi suất hoặc kết quả tính lãi cũ. Khi điều chỉnh, lưu phiên bản trước/sau và tính lại các kỳ bị ảnh hưởng. Hồ sơ phải cho phép giải thích vì sao cùng số tiền nhưng hai khoản tiền gửi có tiền lãi khác nhau do ngày giá trị, kỳ hạn hoặc lãi suất khác nhau.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng xác định đúng ngày bắt đầu/kết thúc tính lãi và tác động đúng đến số dư, lãi phải trả. Cơ sở ngày, cách làm tròn, ngày giá trị và quy tắc ngày nghỉ phải được cấu hình theo sản phẩm/hợp đồng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-INT-DATE-01 | Mở tài khoản nhưng chưa có số dư tiền gửi | Không phát sinh lãi chỉ từ ngày mở tài khoản |
| BANK-INT-DATE-02 | Nộp tiền mặt 10.000.000 VND, ngân hàng chấp nhận 9.900.000 VND | Chỉ 9.900.000 VND được đưa vào số dư sinh lãi từ ngày giá trị hợp lệ |
| BANK-INT-DATE-03 | Tiền chuyển đến có thông điệp nhưng chưa quyết toán | Không tính lãi cho người nhận trên khoản chưa nhận |
| BANK-INT-DATE-04 | Tiền đã quyết toán nhưng đang chờ xác định người thụ hưởng | Theo dõi khoản phải trả chờ xác định; chưa tính lãi như tiền gửi khách hàng |
| BANK-INT-DATE-05 | Ngày ghi sổ khác ngày giá trị đã xác nhận | Tính lãi theo ngày giá trị hợp lệ; lưu cả hai mốc và bằng chứng |
| BANK-INT-DATE-06 | Giao dịch sau giờ chốt | Áp dụng đúng cut-off và ngày giá trị sản phẩm; không tự chọn ngày theo thời điểm nhập |
| BANK-INT-DATE-07 | Khoản tiền gửi có ngày bắt đầu 10/04, kết thúc 01/05, quy ước `[đầu, cuối)` | Xác định đúng 21 ngày tính lãi |
| BANK-INT-DATE-08 | Gốc 100.000.000 VND, lãi suất 4,8%, 21 ngày, ACT/365 | Tính lãi trước làm tròn là 276.164,38 VND |
| BANK-INT-DATE-09 | Nộp thêm 20.000.000 VND có value date 15/04 | Chỉ tính phần tăng thêm từ 15/04; không hồi tố về ngày mở |
| BANK-INT-DATE-10 | Rút 30.000.000 VND có value date 20/04 từ gốc 100.000.000 VND | Tính 100.000.000 đến 20/04 và 70.000.000 từ 20/04 theo quy tắc minh họa |
| BANK-INT-DATE-11 | Khách hàng gửi yêu cầu rút nhưng chưa xác thực/phê duyệt | Chưa dừng lãi chỉ vì yêu cầu được tạo; chờ ngày hiệu lực tất toán |
| BANK-INT-DATE-12 | Tất toán trước hạn toàn bộ | Dừng kỳ tại mốc hiệu lực và áp dụng đúng lãi suất/quy tắc rút trước hạn |
| BANK-INT-DATE-13 | Tất toán trước hạn một phần | Phần rút và phần gốc còn lại được tính theo quy tắc riêng; không tính lãi trên gốc đã rút |
| BANK-INT-DATE-14 | Ngày đáo hạn rơi vào ngày nghỉ | Áp dụng đúng điều khoản ngày thanh toán/ngày giá trị; không tự kéo dài lãi |
| BANK-INT-DATE-15 | Tái tục cả gốc và lãi | Kỳ cũ kết thúc và kỳ mới bắt đầu đúng ngày hiệu lực; gốc mới chỉ gồm lãi được nhập gốc hợp lệ |
| BANK-INT-DATE-16 | Tái tục gốc, trả lãi | Gốc kỳ mới giữ đúng số tiền; lãi được ghi có riêng, không vừa nhập gốc vừa trả lãi |
| BANK-INT-DATE-17 | Lãi suất thay đổi có hiệu lực giữa kỳ | Chia kỳ tại ngày hiệu lực; không áp dụng hồi tố mức mới |
| BANK-INT-DATE-18 | Tiền gửi bị phong tỏa nhưng hợp đồng vẫn còn hiệu lực | Tiếp tục tính lãi nếu điều khoản quy định; không tự đặt lãi suất bằng 0 |
| BANK-INT-DATE-19 | Lãi phát sinh nhưng chưa đến ngày thanh toán | Ghi nhận lãi phải trả theo quy trình; không tự cộng vào số dư khả dụng/gốc |
| BANK-INT-DATE-20 | Đến ngày nhập lãi vào gốc | Tăng gốc từ đúng ngày capitalization và tính lãi tiếp theo trên gốc mới |
| BANK-INT-DATE-21 | Cùng mã giao dịch nộp tiền được gửi lại sau timeout | Chỉ tăng gốc một lần; giữ nguyên ngày giá trị và ngày bắt đầu lãi |
| BANK-INT-DATE-22 | Hai khoản nộp độc lập cùng tài khoản, ngày giá trị khác nhau | Tính lãi theo số dư từng đoạn; không áp dụng số dư cuối kỳ cho toàn bộ kỳ |
| BANK-INT-DATE-23 | Hai khoản tiền gửi kỳ hạn có mã hợp đồng riêng | Tính lãi, ngày đáo hạn và tái tục riêng cho từng khoản |
| BANK-INT-DATE-24 | Ngày giá trị được điều chỉnh có chứng từ và phê duyệt | Tính lại lãi các kỳ bị ảnh hưởng, lưu lịch sử và bút toán điều chỉnh |
| BANK-INT-DATE-25 | Tài khoản nhận lãi đã đóng | Không ghi có vào tài khoản đóng; theo dõi khoản lãi phải trả và chi trả theo cách hợp lệ |
| BANK-INT-DATE-26 | Đối soát cuối kỳ | Lãi phát sinh = lãi đã trả + lãi phải trả còn lại + điều chỉnh theo quy tắc; chênh lệch có nguyên nhân |
| BANK-INT-DATE-27 | Giao dịch ở tải đỉnh đã thống nhất | Đạt p95/p99 theo từng mốc; không mất giao dịch, thay sai ngày giá trị hoặc tính lãi trùng |
| BANK-INT-DATE-28 | Tra cứu lại kết quả tính lãi tại một ngày quá khứ | Tái dựng được gốc, lãi suất, ngày hiệu lực, số ngày, cơ sở ngày và cách làm tròn |

### Ví dụ kiểm tra tổng hợp

Khách hàng mở tiền gửi có kỳ hạn 100.000.000 VND, lãi suất cố định 4,8%/năm, ngày giá trị bắt đầu 10/04 và ngày đáo hạn 01/05. Hợp đồng minh họa quy ước ACT/365, tính ngày đầu và loại trừ ngày cuối. Ngày 15/04 khách hàng nộp thêm 20.000.000 VND theo sản phẩm cho phép nộp thêm, có ngày giá trị cùng ngày. Ngày 20/04 khách hàng yêu cầu rút 30.000.000 VND; giả định yêu cầu được chấp thuận và có ngày giá trị 20/04, phần còn lại tiếp tục hưởng cùng lãi suất.

Kết quả cần quan sát:

1. Từ 10/04 đến trước 15/04, số dư tính lãi là 100.000.000 VND trong 5 ngày.
2. Từ 15/04 đến trước 20/04, số dư tính lãi là 120.000.000 VND trong 5 ngày.
3. Từ 20/04 đến trước 01/05, số dư tính lãi là 90.000.000 VND trong 11 ngày sau khi rút 30.000.000 VND.
4. Tổng lãi minh họa được tính theo ba đoạn trên; không tính 120.000.000 VND cho cả kỳ và không tiếp tục tính trên 30.000.000 VND đã rút.
5. Nếu yêu cầu rút ngày 20/04 chưa được phê duyệt hoặc chưa có ngày giá trị hiệu lực, hệ thống không tự giảm gốc và không tự ngừng lãi cho phần yêu cầu.
6. Nếu giao dịch nộp thêm ngày 15/04 được gửi lại cùng mã, chỉ ghi tăng 20.000.000 VND một lần và giữ nguyên ngày giá trị; nếu có một khoản nộp khác với mã độc lập, ghi nhận riêng.
7. Đối soát cuối kỳ khớp gốc ban đầu, khoản nộp thêm, khoản rút, số dư từng ngày, lãi phát sinh, lãi phải trả và bút toán thanh toán/tái tục.

Khi nghiệm thu, cần kiểm tra hợp đồng, chứng từ nhận tiền, ngày giá trị, lịch sử gốc, lãi suất theo ngày hiệu lực, quy ước ngày, bảng tính lãi, bút toán lãi phải trả và số tiền thực thanh toán. Chỉ so sánh tổng tiền lãi cuối kỳ mà không tái dựng được từng đoạn số dư và ngày hiệu lực là chưa đủ.
