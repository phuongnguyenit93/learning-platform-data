# Danh sách thu hồi CRL, Delta CRL và bộ nhớ đệm

Chứng chỉ số có thể bị mất độ tin cậy trước ngày hết hạn: khóa riêng bị lộ, thiết bị bị mất, chủ thể không còn được phép sử dụng, CA phát hành sai hoặc thông tin danh tính không còn chính xác. Bên xác minh vì vậy cần kiểm tra trạng thái thu hồi ngoài việc kiểm tra chữ ký, thời hạn và đường dẫn chứng chỉ.

Certificate Revocation List (CRL) là danh sách thu hồi do CA hoặc chủ thể được ủy quyền ký và công bố. Delta CRL chứa những thay đổi kể từ một CRL đầy đủ làm cơ sở. Bộ nhớ đệm giúp bên xác minh tái sử dụng dữ liệu trạng thái đã kiểm tra thay vì tải lại ở mọi kết nối. Ba thành phần này cần được phối hợp đúng: CRL phải đúng issuer và phạm vi, Delta CRL phải ghép với base CRL tương thích, còn cache phải tôn trọng chữ ký, số phiên bản và thời hạn.

Bài học này trình bày cấu trúc và vòng đời CRL, cách kết hợp Delta CRL, thiết kế cache, chính sách khi dữ liệu cũ hoặc không truy cập được, cùng các tình huống kiểm thử. Các nguyên tắc áp dụng chung cho PKI và xác thực bằng chứng chỉ số, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. CRL giải quyết vấn đề gì?

Một chứng chỉ có thời hạn hiệu lực. Trong khoảng thời gian đó, một sự kiện có thể khiến CA hoặc tổ chức không còn muốn các bên dựa vào chứng chỉ:

- Khóa riêng tương ứng bị mất, bị sao chép hoặc nghi bị xâm phạm.
- Thiết bị hoặc tài khoản được cấp chứng chỉ bị mất quyền kiểm soát.
- Người dùng rời tổ chức hoặc không còn đủ thẩm quyền.
- Chứng chỉ được cấp sai danh tính, sai mục đích hoặc sai thuộc tính.
- CA trung gian hoặc khóa CA bị xâm phạm.
- Chủ thể yêu cầu chấm dứt hoặc thay thế chứng chỉ.
- Một sự kiện nghiệp vụ hoặc pháp lý yêu cầu chấm dứt hiệu lực sớm.

CA có thể thu hồi chứng chỉ trước ngày hết hạn và công bố trạng thái để bên xác minh kiểm tra. CRL là một cơ chế phân phối trạng thái theo lô: CA tạo một danh sách đã ký, các bên tải về và kiểm tra khi xác minh chứng chỉ.

CRL trả lời câu hỏi liệu chứng chỉ có nằm trong danh sách bị thu hồi thuộc phạm vi CRL đó hay không. Nó không tự chứng minh chứng chỉ hợp lệ. Bên xác minh vẫn cần kiểm tra đường dẫn tin cậy, chữ ký, thời hạn, mục đích, định danh và chính sách liên quan.

## 2. CRL đầy đủ (Complete CRL)

CRL đầy đủ, thường gọi là base CRL hoặc complete CRL trong ngữ cảnh Delta CRL, là danh sách trạng thái thu hồi cho một phạm vi xác định tại thời điểm phát hành. Nó thường chứa các mục thu hồi vẫn còn hiệu lực trong phạm vi đó.

Một CRL X.509 thường có các thành phần:

| Trường / phần mở rộng | Ý nghĩa |
|---|---|
| Version | Phiên bản cấu trúc CRL |
| Signature Algorithm | Thuật toán dùng để ký CRL |
| Issuer | Danh tính CA hoặc đơn vị phát hành CRL |
| This Update | Thời điểm CRL được phát hành hoặc bắt đầu có hiệu lực theo dữ liệu |
| Next Update | Thời điểm dự kiến có CRL kế tiếp |
| Revoked Certificates | Các mục chứng chỉ bị thu hồi |
| CRL Number | Số phiên bản CRL do issuer quản lý |
| Authority Key Identifier (AKI) | Hỗ trợ xác định khóa đã ký CRL |
| Issuing Distribution Point (IDP) | Mô tả phạm vi CRL, ví dụ loại chứng chỉ hoặc lý do thu hồi |
| Delta CRL Indicator | Chỉ ra CRL là delta và tham chiếu CRL cơ sở |
| Freshest CRL | Có thể chỉ ra nơi lấy Delta CRL |

Mỗi mục thu hồi thường có serial number của chứng chỉ và thời điểm thu hồi. Các extension ở cấp mục có thể cung cấp reason code, invalidity date hoặc thông tin issuer trong trường hợp indirect CRL.

CRL được ký số. Bên xác minh phải kiểm tra chữ ký bằng khóa của issuer có thẩm quyền ký CRL, đồng thời xác minh rằng khóa đó được phép dùng cho mục đích ký CRL theo chính sách, thường thể hiện qua Key Usage `cRLSign`. Không được tin CRL chỉ vì tải được từ một URL được ghi trong chứng chỉ.

### CRL không phải danh sách toàn cục

Một CRL chỉ có ý nghĩa trong phạm vi được xác định bởi issuer và các extension liên quan. Phạm vi có thể được phân chia theo CA phát hành, loại chứng chỉ, lý do thu hồi hoặc distribution point.

Ví dụ, một CA có thể phát hành CRL riêng cho chứng chỉ người dùng và chứng chỉ CA. Một CRL khác có thể chỉ bao phủ một nhóm lý do thu hồi. Bên xác minh phải chọn đúng CRL bao phủ chứng chỉ cần kiểm tra; không thấy serial number trong một CRL không đúng phạm vi không có nghĩa chứng chỉ chưa bị thu hồi.

## 3. Các mục thu hồi và reason code

Một entry trong CRL thường chứa serial number và revocation date. Extension reasonCode có thể mô tả nguyên nhân, ví dụ:

- `keyCompromise`: khóa riêng bị xâm phạm.
- `cACompromise`: khóa CA bị xâm phạm.
- `affiliationChanged`: quan hệ hoặc đơn vị liên kết đã thay đổi.
- `superseded`: chứng chỉ đã được thay thế.
- `cessationOfOperation`: hoạt động liên quan đã chấm dứt.
- `certificateHold`: chứng chỉ bị tạm giữ theo chính sách.
- `privilegeWithdrawn`: quyền hoặc đặc quyền đã bị rút.
- `unspecified`: lý do không được chỉ rõ.

Reason code hỗ trợ điều tra và quy trình vận hành. Bên xác minh không nên diễn giải một reason code thành quyền tự động bỏ qua thu hồi. Nếu chứng chỉ nằm trong CRL hợp lệ và trạng thái áp dụng cho mục đích đang kiểm tra, quyết định chấp nhận hay từ chối phải tuân theo chính sách thu hồi.

Một số reason code có thể ảnh hưởng đến cách xử lý Delta CRL. Đặc biệt, `removeFromCRL` được dùng trong ngữ cảnh Delta CRL để loại bỏ một entry đã có trong base CRL, thường liên quan đến chứng chỉ từng bị đặt ở trạng thái certificateHold và sau đó được gỡ giữ theo quy trình. Nó không phải tín hiệu chung rằng mọi chứng chỉ đã thu hồi đều có thể được khôi phục.

### Invalidity Date

Invalidity Date có thể ghi nhận thời điểm mà khóa hoặc chứng chỉ được xem là không còn hợp lệ, có thể sớm hơn thời điểm CA công bố thu hồi. Thông tin này hữu ích cho điều tra và đánh giá sự kiện, nhưng không thay thế revocation date hoặc chính sách quyết định trạng thái.

## 4. CRL Distribution Point và phạm vi CRL

Chứng chỉ có thể chứa extension CRL Distribution Points (CDP), chỉ ra nơi bên xác minh có thể tìm CRL phù hợp. Đây là thông tin định vị, không phải bằng chứng xác thực dữ liệu.

Khi nhận CRL từ distribution point, bên xác minh cần kiểm tra:

1. CRL có đúng issuer hoặc issuer được ủy quyền không?
2. Chữ ký CRL có hợp lệ không?
3. Khóa ký có được phép ký CRL không?
4. AKI có phù hợp với khóa hoặc chứng chỉ issuer dự kiến không?
5. IDP và phạm vi CRL có bao phủ loại chứng chỉ đang kiểm tra không?
6. Thời gian thisUpdate và nextUpdate có phù hợp không?
7. CRL Number có hợp lý so với dữ liệu đã lưu không?
8. Có extension critical nào không hiểu hoặc không xử lý được không?

Một CRL có thể được phân vùng. Ví dụ, IDP có thể chỉ rõ CRL áp dụng cho user certificates, CA certificates hoặc một số lý do nhất định. Nếu CRL chỉ bao phủ CA certificate mà bên xác minh cần kiểm tra chứng chỉ người dùng, CRL đó không đủ để kết luận trạng thái người dùng.

### Indirect CRL

Trong một số kiến trúc, CRL có thể do một issuer khác với CA phát hành chứng chỉ ký, theo mô hình indirect CRL. Khi đó, extension như issuingDistributionPoint và certificateIssuer trong entry hỗ trợ xác định issuer thực của chứng chỉ bị thu hồi.

Bên xác minh cần hỗ trợ đúng quy tắc indirect CRL nếu chính sách và PKI sử dụng chúng. Không nên giả định mọi serial number trong CRL đều thuộc cùng một CA chỉ dựa trên một issuer đơn giản.

## 5. CRL Number và tính mới của dữ liệu

CRL Number là số phiên bản do issuer phát hành để giúp phân biệt các CRL theo trình tự. Trong cùng phạm vi CRL, số này thường tăng theo các lần phát hành. Bên xác minh có thể dùng nó để phát hiện dữ liệu cũ hoặc việc thay thế CRL bằng phiên bản trước đó.

Ví dụ:

| CRL | CRL Number | This Update | Vai trò |
|---|---:|---|---|
| CRL A | 120 | 09:00 | Bản đầy đủ trước đó |
| CRL B | 121 | 10:00 | Bản đầy đủ mới hơn |
| CRL C | 122 | 11:00 | Bản đầy đủ tiếp theo |

Số CRL cần được đánh giá trong đúng ngữ cảnh issuer và phạm vi. Không nên so sánh CRL Number của hai CA khác nhau hoặc hai partition CRL khác nhau như thể chúng thuộc cùng một chuỗi.

This Update cho biết thời điểm dữ liệu được phát hành. Next Update cho biết thời điểm dự kiến có dữ liệu mới. Nếu CRL đã quá Next Update, nó được xem là stale theo chính sách sử dụng. Nếu CRL được phát hành trong tương lai so với đồng hồ bên xác minh, cần kiểm tra sai lệch thời gian hoặc dữ liệu bất thường.

Không nên chỉ dựa vào thời gian tải về để đánh giá độ mới. Một CRL cũ có thể vừa được tải từ cache hoặc máy chủ phân phối. Cần kiểm tra chữ ký, CRL Number và các trường thời gian bên trong CRL.

## 6. Delta CRL là gì?

Khi một CA quản lý số lượng lớn chứng chỉ, CRL đầy đủ có thể chứa nhiều entry và cần được tải lại thường xuyên. Delta CRL giảm lượng dữ liệu truyền bằng cách công bố những thay đổi kể từ một CRL đầy đủ làm cơ sở.

Delta CRL không phải bản CRL đầy đủ thay thế độc lập. Nó cần được kết hợp với base CRL tương thích để tạo trạng thái thu hồi hiệu lực.

Ví dụ:

```text
Base CRL #120
  - serial 1001: revoked
  - serial 1002: revoked
  - serial 1003: revoked

Delta CRL #124 (các thay đổi kể từ base phù hợp)
  - serial 1004: revoked
  - serial 1002: removeFromCRL (nếu được phép theo quy tắc)

Trạng thái kết hợp:
  - serial 1001: revoked
  - serial 1003: revoked
  - serial 1004: revoked
  - serial 1002: được loại khỏi danh sách theo ngữ nghĩa removeFromCRL
```

Ví dụ trên minh họa cách hợp nhất, không phải quy tắc cho phép tùy ý xóa một lần thu hồi. Việc removeFromCRL chỉ được xử lý theo ngữ nghĩa và điều kiện của tiêu chuẩn, thường áp dụng cho trường hợp certificateHold được gỡ bỏ.

### Delta CRL Indicator

Delta CRL có extension Delta CRL Indicator, tham chiếu CRL Number của base CRL mà delta dựa vào. Extension này giúp bên xác minh xác định bản đầy đủ cần có để kết hợp.

Để kết hợp an toàn, base CRL và delta CRL phải tương thích về issuer và phạm vi, bao gồm các thuộc tính như AKI, IDP và các điều kiện của tiêu chuẩn. CRL Number của base phải nằm trong quan hệ hợp lệ với giá trị được Delta CRL Indicator chỉ ra và số của delta. Bên xác minh cần áp dụng chính xác quy tắc RFC 5280 hoặc profile đang sử dụng, không ghép hai CRL chỉ vì chúng được tải từ cùng một địa chỉ.

### Delta CRL không phải bản vá tùy ý

Delta CRL được ký và có cấu trúc chuẩn. Không nên tự tạo hoặc chỉnh sửa entry trong cache rồi coi đó là dữ liệu CA đã ký. Bản kết hợp là kết quả xử lý của bên xác minh từ các CRL đã xác thực; cần giữ được nguồn gốc, phiên bản và thời gian của từng thành phần.

## 7. Cách kết hợp Base CRL và Delta CRL

Quy trình khái quát:

1. Lấy base CRL đầy đủ phù hợp với issuer và phạm vi.
2. Xác minh chữ ký, thời gian, CRL Number, AKI, IDP và các extension.
3. Lấy Delta CRL có Delta CRL Indicator tham chiếu base CRL tương thích.
4. Xác minh chữ ký và các điều kiện tương tự cho delta.
5. Kiểm tra delta và base cùng issuer, cùng phạm vi và thỏa quan hệ số phiên bản theo tiêu chuẩn.
6. Tạo trạng thái hiệu lực bằng cách áp dụng các thay đổi của delta lên base.
7. Lưu metadata về base, delta, thời điểm xác minh và thời hạn sử dụng của kết quả kết hợp.
8. Khi base mới được phát hành, chuyển sang base mới và chỉ kết hợp delta tương thích với base mới đó.

Có thể hình dung:

```text
Base CRL đã xác minh
       |
       v
Tập entry thu hồi ban đầu
       |
       + <--- Delta CRL đã xác minh
       |       - thêm entry thu hồi
       |       - áp dụng removeFromCRL hợp lệ
       v
Trạng thái CRL kết hợp
       |
       v
Tra cứu serial number của chứng chỉ cần kiểm tra
```

Nếu không có base phù hợp, delta không đủ để xác định trạng thái đầy đủ. Bên xác minh cần lấy base CRL phù hợp hoặc dùng cơ chế trạng thái khác được chính sách chấp nhận. Không được xem delta như một danh sách đầy đủ và kết luận rằng serial không xuất hiện trong delta là chưa bị thu hồi.

Nếu Delta CRL bị lỗi chữ ký, hết hạn, sai issuer, sai IDP hoặc không khớp base, không được áp dụng nó. Có thể tiếp tục dùng base CRL nếu base vẫn còn hợp lệ theo chính sách, nhưng không được coi trạng thái kết hợp đã được cập nhật đến thời điểm delta.

## 8. Khi nào Delta CRL hữu ích?

Delta CRL phù hợp khi:

- Số lượng chứng chỉ lớn và CRL đầy đủ có kích thước đáng kể.
- Thay đổi trạng thái diễn ra thường xuyên.
- Băng thông hoặc chi phí phân phối CRL là yếu tố cần tối ưu.
- Các bên xác minh có thể lưu base CRL và áp dụng delta đúng chuẩn.
- Hạ tầng phân phối và cache hỗ trợ phiên bản, phạm vi và thời hạn rõ ràng.

Delta CRL có thể giảm lượng dữ liệu phải tải giữa các lần phát hành base CRL. Tuy nhiên, nó tăng độ phức tạp ở bên xác minh: cần giữ base, tải delta, xác thực cả hai và quản lý trường hợp delta bị thiếu hoặc không tương thích.

Với PKI nhỏ, CRL đầy đủ đơn giản có thể dễ vận hành và ít lỗi hơn. Không nên bật Delta CRL chỉ vì nó có sẵn; cần cân nhắc kích thước CRL, tần suất thay đổi, khả năng tương thích của client và chi phí vận hành.

## 9. Thiết kế bộ nhớ đệm CRL

Cache giảm số lần tải CRL và giúp xác minh nhanh hơn. Nhưng cache trạng thái thu hồi là một thành phần bảo mật: nếu dùng dữ liệu cũ, sai issuer hoặc sai phạm vi, bên xác minh có thể chấp nhận chứng chỉ đã bị thu hồi hoặc từ chối chứng chỉ hợp lệ.

### Khóa định danh cache

Không nên lưu một CRL dưới một khóa cache chỉ dựa trên URL. Cần phân biệt ít nhất các thuộc tính phù hợp với profile:

- Issuer của CRL.
- Authority Key Identifier hoặc định danh khóa ký.
- Issuing Distribution Point và phạm vi.
- Distribution Point hoặc nguồn phân phối.
- Loại CRL: base hay delta.
- CRL Number và Delta CRL Indicator khi áp dụng.

Các thuộc tính này giúp tránh dùng nhầm CRL của CA khác hoặc một partition khác. Nếu một URL phân phối dữ liệu cho nhiều phạm vi hoặc nội dung thay đổi theo thời gian, cache phải lưu metadata để xác định đúng bản.

### Nội dung cache và metadata

Có thể lưu:

| Dữ liệu | Mục đích |
|---|---|
| CRL nguyên bản đã xác minh | Giữ bằng chứng được CA ký |
| Issuer, AKI, IDP | Xác định nguồn và phạm vi |
| CRL Number | Phát hiện phiên bản cũ hoặc rollback |
| This Update / Next Update | Đánh giá độ mới |
| Thời điểm tải và xác minh | Theo dõi hoạt động cache |
| Base CRL tham chiếu | Kết hợp Delta CRL |
| Delta CRL tương ứng | Áp dụng thay đổi mới |
| Trạng thái kết hợp | Tra cứu nhanh sau khi xác thực các thành phần |
| Kết quả xác minh chữ ký | Tránh sử dụng dữ liệu chưa xác thực |

Cache có thể lưu CRL nguyên bản và cấu trúc tra cứu đã tạo từ CRL. Nếu lưu trạng thái kết hợp, cần có khả năng tái tạo hoặc kiểm tra nguồn gốc từ base và delta đã xác thực. Không nên chỉ lưu một tập serial number không có metadata issuer và phạm vi.

## 10. Quy trình cập nhật cache an toàn

Một quy trình cập nhật nên tách việc tải dữ liệu khỏi việc đưa dữ liệu vào cache đang phục vụ:

1. Tải CRL từ distribution point hoặc nguồn được phép.
2. Phân tích cấu trúc và kiểm tra định dạng.
3. Xác minh chữ ký bằng khóa được phép ký CRL.
4. Kiểm tra issuer, AKI, IDP, phạm vi và extension quan trọng.
5. Kiểm tra This Update, Next Update và CRL Number.
6. Nếu là delta, tìm base phù hợp và kiểm tra Delta CRL Indicator.
7. Tạo trạng thái kết hợp trong vùng tạm.
8. Chỉ công bố bản cache mới sau khi mọi kiểm tra thành công.
9. Giữ bản trước đó trong thời gian và phạm vi được chính sách cho phép để hỗ trợ phục hồi có kiểm soát.
10. Ghi nhận kết quả, lỗi và thời điểm cập nhật.

Cách cập nhật nguyên tử giúp tránh trạng thái cache nửa cũ nửa mới, ví dụ base đã thay nhưng delta cũ vẫn được áp dụng. Khi một bước thất bại, hệ thống không nên ghi đè cache tốt bằng dữ liệu chưa xác minh.

### Chống rollback

Nếu cache đã nhận CRL Number mới hơn mà sau đó nhận một CRL có số nhỏ hơn trong cùng issuer và phạm vi, cần xem đây là dấu hiệu dữ liệu cũ hoặc bất thường. Không tự động ghi đè phiên bản mới bằng phiên bản cũ.

Cần lưu ý rằng việc so sánh số phiên bản chỉ có ý nghĩa trong đúng ngữ cảnh issuer và phạm vi. Việc đổi CA, đổi khóa CA hoặc thay partition có thể tạo một chuỗi CRL khác; quá trình chuyển đổi phải được quản lý rõ thay vì so sánh số giữa các miền khác nhau.

## 11. Chính sách thời hạn và dữ liệu stale

Cache cần tôn trọng thời hạn của CRL. This Update và Next Update là cơ sở để đánh giá dữ liệu còn phù hợp hay đã cũ. Một CRL đã hết Next Update không nên được coi là dữ liệu mới chỉ vì nó vẫn nằm trong cache.

Các câu hỏi cần xác định:

- CRL được làm mới trước Next Update bao lâu?
- Có cho phép độ lệch đồng hồ trong giới hạn nào?
- Khi tải CRL mới thất bại, có thể dùng bản cache cũ đến đâu?
- Có yêu cầu trạng thái thu hồi mới hơn cho giao dịch rủi ro cao không?
- Cache có được chia sẻ giữa các tiến trình hoặc vùng triển khai không?
- Khi CA phát hành CRL mới nhưng chưa phân phối đến mọi điểm, cách xử lý chênh lệch là gì?

Không nên kéo dài hiệu lực CRL tùy tiện bằng cách sửa Next Update hoặc tự gán thời gian mới trong cache. Nếu cần cơ chế stale-if-error, giới hạn phải được quy định trong chính sách và đánh giá rủi ro; metadata gốc của CRL vẫn phải được giữ nguyên.

### Freshness và cửa sổ rủi ro

CRL không phải thông báo tức thời. Có khoảng thời gian từ khi sự cố xảy ra, CA nhận và xác minh yêu cầu thu hồi, phát hành CRL mới, phân phối đến điểm cache, rồi bên xác minh làm mới cache. Trong khoảng đó, một bên có thể chưa biết chứng chỉ đã bị thu hồi.

Độ trễ này phụ thuộc chu kỳ phát hành, quy trình CA, thời gian phân phối và cache. Cần đặt lịch phát hành và làm mới tương xứng với mức rủi ro. Với hành động nhạy cảm, có thể cần kiểm tra trạng thái mới hơn hoặc cơ chế bổ sung.

## 12. Khi không lấy được CRL mới

Lỗi mạng, DNS, proxy, máy chủ phân phối hoặc CA có thể khiến bên xác minh không lấy được CRL mới. Đây là trường hợp không xác định trạng thái hiện tại, không đồng nghĩa chứng chỉ chưa bị thu hồi.

Hai cách tiếp cận chính:

- **Fail closed:** từ chối hoặc tạm dừng thao tác cần trạng thái thu hồi khi không có dữ liệu đủ mới. Phù hợp với hoạt động có rủi ro cao hoặc yêu cầu bảo đảm nghiêm ngặt.
- **Soft-fail có giới hạn:** cho phép sử dụng dữ liệu cache còn trong khoảng thời gian được phê duyệt, hoặc áp dụng chính sách giảm quyền trong thời gian nguồn trạng thái không sẵn sàng. Chỉ phù hợp khi đánh giá rủi ro cho phép và có giới hạn rõ.

Không có một lựa chọn chung cho mọi hệ thống. Chính sách cần xác định theo loại chứng chỉ, hành động, tài nguyên, mức rủi ro và yêu cầu sẵn sàng. Không nên dùng cùng một quy tắc soft-fail cho cả truy cập thông thường và thao tác quản trị hoặc giao dịch quan trọng.

Nếu CRL đã hết hạn và không có dữ liệu thay thế, hệ thống không nên ghi nhận kết quả là “không bị thu hồi”. Trạng thái đúng là không thể xác định theo yêu cầu freshness hiện tại; ứng dụng phải xử lý theo chính sách.

## 13. Xóa cache, thay CA và thay đổi phạm vi

Cache cần được vô hiệu hóa hoặc xây dựng lại khi có thay đổi làm mất tính tương thích:

- CA thay khóa hoặc thay chứng chỉ CA.
- Trust anchor thay đổi.
- CRL Distribution Point thay đổi.
- IDP hoặc phạm vi CRL thay đổi.
- Base CRL mới thay thế base cũ.
- Chính sách thu hồi thay đổi.
- Phát hiện cache bị hỏng hoặc có dấu hiệu rollback.
- Chứng chỉ CA ký CRL bị thu hồi hoặc không còn được tin cậy.

Khi có base CRL mới, các Delta CRL gắn với base cũ không tự động tương thích với base mới. Cần lấy delta có tham chiếu phù hợp hoặc chờ bản delta mới được phát hành. Không ghép delta cũ vào base mới chỉ vì issuer giống nhau.

Khi CA thay khóa, CRL mới có thể được ký bằng khóa khác. Bên xác minh phải xác minh chuỗi tin cậy của khóa ký CRL theo chính sách, cập nhật metadata cache và xử lý các CRL cũ trong đúng phạm vi.

Không nên xóa toàn bộ cache một cách tùy tiện nếu việc đó khiến hệ thống không thể xác minh trạng thái trong khi nguồn phân phối đang lỗi. Cần có kế hoạch chuyển đổi nguyên tử và phương án phục hồi.

## 14. Phân biệt CRL với OCSP

CRL và Online Certificate Status Protocol (OCSP) là hai cách phổ biến để cung cấp thông tin trạng thái chứng chỉ.

| Tiêu chí | CRL | OCSP |
|---|---|---|
| Mô hình | Danh sách trạng thái theo lô | Truy vấn trạng thái cho một chứng chỉ |
| Dữ liệu tải | Có thể chứa nhiều entry | Thường là phản hồi cho một hoặc một nhóm truy vấn |
| Cache | Cache CRL và Delta CRL theo issuer/phạm vi | Cache phản hồi theo chứng chỉ, responder và thời hạn |
| Tần suất cập nhật | Theo lịch phát hành CRL và delta | Theo phản hồi và chính sách responder |
| Quy mô dữ liệu | CRL đầy đủ có thể lớn | Có thể giảm dữ liệu khi chỉ cần một trạng thái |
| Phụ thuộc mạng | Có thể tải trước và dùng cache đến giới hạn | Thường cần truy vấn responder, trừ khi có cache hoặc cơ chế stapling |
| Phạm vi riêng tư | Tải CRL có thể tiết lộ ít hơn việc hỏi trạng thái từng chứng chỉ | Truy vấn có thể tiết lộ chứng chỉ mà bên xác minh quan tâm cho responder |

OCSP không làm CRL lỗi thời trong mọi kiến trúc. Tổ chức có thể dùng CRL, Delta CRL, OCSP hoặc kết hợp theo chính sách. Dù chọn cơ chế nào, bên xác minh vẫn phải xác thực nguồn trạng thái và xử lý trường hợp không có dữ liệu mới.

## 15. Ví dụ vận hành CRL và Delta CRL

Giả sử CA phát hành CRL đầy đủ số 500 lúc 08:00. Bản này có ba chứng chỉ bị thu hồi. Sau đó có thêm hai sự kiện thu hồi và một chứng chỉ đang ở trạng thái certificateHold được gỡ giữ theo quy trình.

CA phát hành Delta CRL số 503, tham chiếu base phù hợp số 500. Bên xác minh thực hiện:

1. Đã có base CRL 500 trong cache và chữ ký vẫn hợp lệ theo thời hạn.
2. Tải Delta CRL 503 từ nguồn được chỉ định.
3. Xác minh chữ ký, issuer, AKI, IDP, thời gian và quan hệ CRL Number.
4. Áp dụng hai entry thu hồi mới.
5. Xử lý entry removeFromCRL theo quy tắc cho chứng chỉ được gỡ certificateHold.
6. Tạo trạng thái kết hợp và công bố cache mới.
7. Khi cần kiểm tra một chứng chỉ, tra cứu serial trong trạng thái kết hợp đúng issuer và phạm vi.

Sau đó CA phát hành base CRL 510. Bên xác minh không tiếp tục dùng Delta CRL 503 như thể nó là delta của base 510. Nó phải xác minh base mới và lấy delta phù hợp với base mới nếu có.

Nếu Delta CRL 503 bị lỗi chữ ký hoặc đã quá hạn, bên xác minh không áp dụng delta. Nếu base 500 vẫn còn hợp lệ, có thể dùng base theo chính sách nhưng phải nhận biết trạng thái đó chưa bao gồm các thay đổi được công bố trong delta. Với thao tác yêu cầu freshness cao, cần lấy dữ liệu mới hoặc từ chối theo chính sách.

## 16. Ma trận kiểm thử CRL, Delta CRL và cache

Kiểm thử nên bao gồm cấu trúc, chữ ký, phạm vi, freshness và hành vi khi lỗi.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| CRL hợp lệ | Chữ ký đúng, issuer và phạm vi phù hợp, còn thời hạn | Dùng được cho phạm vi được công bố |
| Serial có trong CRL | Chứng chỉ nằm trong entry thu hồi | Đánh dấu revoked theo chính sách |
| Serial không có trong CRL đúng phạm vi | CRL đầy đủ và phù hợp | Không thấy entry thu hồi trong dữ liệu đó; tiếp tục các kiểm tra khác |
| CRL sai chữ ký | Dữ liệu bị sửa hoặc khóa ký không đúng | Từ chối CRL |
| CRL sai issuer | CRL thuộc CA khác | Không dùng cho chứng chỉ đang kiểm tra |
| CRL sai IDP | CRL không bao phủ loại chứng chỉ hoặc lý do cần thiết | Không kết luận trạng thái từ CRL đó |
| CRL hết Next Update | Dữ liệu đã stale | Xử lý theo freshness policy; không coi là trạng thái mới |
| CRL Number giảm | Cache nhận bản cũ hơn trong cùng phạm vi | Phát hiện rollback và không ghi đè bản mới |
| Delta không có base | Chỉ có Delta CRL | Không dùng delta như CRL đầy đủ |
| Delta tham chiếu base không tương thích | Issuer, IDP hoặc quan hệ số phiên bản không phù hợp | Từ chối kết hợp |
| Delta hợp lệ | Base và delta tương thích, chữ ký và thời hạn đạt | Tạo trạng thái kết hợp |
| removeFromCRL hợp lệ | Entry trước đó là certificateHold và delta có chỉ thị phù hợp | Áp dụng theo quy tắc tiêu chuẩn |
| Delta hết hạn | Base còn hạn nhưng delta stale | Không áp dụng delta; đánh giá base theo chính sách |
| Base mới được phát hành | Cache vẫn giữ delta của base cũ | Loại quan hệ delta cũ và lấy delta phù hợp |
| CRL không truy cập được | Nguồn phân phối mất kết nối | Áp dụng fail-closed hoặc soft-fail có giới hạn |
| Thay CA hoặc khóa ký | CRL mới có issuer/AKI khác theo chuyển đổi | Cập nhật trust và cache theo kế hoạch |
| Indirect CRL | Entry có certificateIssuer phù hợp | Xác định đúng issuer của từng entry |
| Cache bị hỏng | Metadata hoặc dữ liệu kết hợp không nhất quán | Loại cache lỗi, xây dựng lại từ CRL đã xác minh |

Ngoài các ca trên, cần kiểm thử nhiều bên xác minh dùng cache riêng, đồng hồ lệch, nguồn CRL trả dữ liệu chậm, CRL kích thước lớn và việc cập nhật đồng thời. Kết quả kiểm thử cần ghi lại issuer, phạm vi, CRL Number, thisUpdate, nextUpdate, base/delta được dùng và quyết định cuối cùng.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Coi Delta CRL là danh sách đầy đủ | Có thể bỏ sót entry vẫn còn trong base | Luôn ghép với base CRL tương thích |
| Ghép delta với base bất kỳ cùng issuer | Tạo trạng thái sai do phạm vi hoặc phiên bản không khớp | Kiểm tra IDP, AKI, Delta CRL Indicator và quan hệ số |
| Cache chỉ theo URL | Có thể dùng nhầm issuer hoặc partition | Cache theo issuer, khóa, scope và loại CRL |
| Không kiểm tra chữ ký CRL | Dữ liệu giả hoặc bị sửa có thể ảnh hưởng quyết định | Xác minh chữ ký và quyền ký CRL |
| Chỉ kiểm tra thời gian tải | CRL cũ có thể được tải lại từ cache trung gian | Kiểm tra thisUpdate, nextUpdate và CRL Number |
| Dùng CRL hết hạn vô thời hạn khi mất mạng | Có thể chấp nhận chứng chỉ đã bị thu hồi | Quy định freshness và stale policy |
| Coi không có entry là chắc chắn không bị thu hồi | CRL có thể sai phạm vi hoặc không đầy đủ | Xác minh CRL bao phủ chứng chỉ |
| Ghi đè cache tốt trước khi kiểm tra bản mới | Cache có thể rơi vào trạng thái không nhất quán | Xác minh trong vùng tạm và cập nhật nguyên tử |
| Không xử lý thay đổi CA hoặc base | Delta cũ bị áp dụng nhầm | Quản lý phiên bản và quan hệ base/delta |
| Coi lỗi lấy CRL là trạng thái good | Bỏ qua trạng thái không xác định | Phân biệt good, revoked và unknown/unavailable trong chính sách |

## 18. Checklist thiết kế và vận hành

Trước khi đưa CRL, Delta CRL và cache vào sử dụng, hãy xác nhận:

1. Đã xác định issuer và phạm vi CRL cần kiểm tra cho từng loại chứng chỉ.
2. CRL được lấy từ nguồn phù hợp và chữ ký được xác minh bằng khóa có quyền ký CRL.
3. AKI, IDP, CRL Number và các extension quan trọng được kiểm tra.
4. This Update và Next Update được dùng để đánh giá freshness.
5. Cache được định danh theo issuer, khóa ký, phạm vi và loại CRL.
6. Delta CRL luôn được kết hợp với base CRL tương thích.
7. Delta CRL Indicator và quan hệ số phiên bản được kiểm tra theo tiêu chuẩn.
8. removeFromCRL chỉ được xử lý theo đúng ngữ nghĩa và điều kiện áp dụng.
9. Cache được cập nhật nguyên tử sau khi xác minh thành công.
10. Có cơ chế phát hiện rollback và dữ liệu stale.
11. Chính sách khi không lấy được CRL mới được xác định theo mức rủi ro.
12. Thay CA, thay khóa hoặc thay base CRL kích hoạt quy trình cập nhật cache.
13. Có giám sát thời điểm làm mới, lỗi phân phối và chênh lệch phiên bản.
14. Kiểm thử bao gồm chữ ký sai, sai phạm vi, delta thiếu base, cache stale và nguồn không sẵn sàng.
15. Hồ sơ và log không chứa khóa riêng, bí mật truy cập hoặc dữ liệu nhạy cảm không cần thiết.

## Kết luận

CRL cung cấp danh sách thu hồi đã ký cho một issuer và phạm vi xác định. Delta CRL giảm lượng dữ liệu truyền bằng cách mô tả thay đổi kể từ một base CRL, nhưng không thể được sử dụng độc lập như danh sách đầy đủ. Cache giúp tăng hiệu năng và khả năng phục vụ, nhưng chỉ an toàn khi dữ liệu được xác minh, gắn đúng issuer và phạm vi, theo dõi phiên bản và tuân thủ thời hạn.

Một thiết kế đáng tin cậy phải kết hợp kiểm tra chữ ký, issuer, AKI, IDP, CRL Number, thisUpdate và nextUpdate; ghép base với delta tương thích; cập nhật cache nguyên tử; và xác định rõ hành vi khi dữ liệu stale hoặc nguồn không sẵn sàng. Nhờ đó, quyết định trạng thái thu hồi có thể vừa hiệu quả vừa giữ được giới hạn tin cậy cần thiết.
