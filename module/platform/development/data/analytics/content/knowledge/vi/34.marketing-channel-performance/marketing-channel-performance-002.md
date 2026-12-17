# Chuẩn hóa UTM và ánh xạ nguồn chưa xác định vào danh mục kênh

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **UTM source, medium, campaign, content, term**, mã click quảng cáo, referrer, landing session và **nhãn marketing channel**; tránh đánh đồng chúng thành một cột.
2. Xây dựng **hợp đồng dữ liệu và danh mục kênh có phiên bản**, quy định rõ tên chuẩn, alias đã phê duyệt, điều kiện ưu tiên và cách giải quyết tín hiệu xung đột.
3. Chuẩn hóa chuỗi UTM có **khoảng trắng, chữ hoa/thường, alias, giá trị placeholder, URL encoding** mà vẫn bảo tồn raw value và audit trail.
4. Ánh xạ những trường hợp **không có nguồn**, **chưa phân loại**, **không hợp lệ**, **direct candidate**, **referral**, hoặc **đã biết paid nhưng không rõ network** bằng quy tắc thận trọng, có lý do và confidence.
5. Tính **tỷ lệ Unknown theo phiên và chuyển đổi**, coverage của tagging, ảnh hưởng của taxonomy đến conversion/CAC/ROAS; phân biệt **data quality** với hiệu quả marketing.
6. Tạo pipeline tái lập bằng **Python/pandas** hoặc **R/base R**, có data fixture, assertions, kiểm tra bất biến, xử lý raw UTM và hàng đợi review nguồn mới.
7. Nhận diện các lỗi **source vs channel, session vs user, last-touch attribution, referrer loss, click-ID ambiguity, self-referral, case collision, join explosion, data leakage và backfill không có version**.
8. Thiết kế quy trình quản trị: **owner của taxonomy, mapping registry, ngày hiệu lực, test cases, kiểm toán Unknown, release/version và đo ổn định KPI**.

Trong chương **Hiệu quả kênh marketing** của module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, nhằm đưa ra khuyến nghị có căn cứ. Việc chuẩn hóa UTM là bước nền cho phân tích kênh: **một báo cáo có công thức đúng vẫn có thể sai nếu nguồn truy cập bị gán nhầm**.

> **Nguyên tắc xuyên suốt:** Chuẩn hóa không có nghĩa là suy đoán. Nếu bằng chứng không đủ, hãy giữ **Unknown có lý do**, thay vì ép Unknown thành Direct hoặc Paid Search chỉ để dashboard đẹp hơn.

**Phạm vi:** Tất cả phiên, conversion, tên chiến dịch và số liệu trong bài là **dữ liệu giả định hoàn toàn để dạy phương pháp**, không phải kết quả vận hành hay cấu trúc kỹ thuật đã được xác nhận của bất kỳ doanh nghiệp cụ thể nào.

## 1. Vấn đề: cùng một nguồn có nhiều cách ghi, còn Unknown không phải Direct

Một hệ thống nhận các landing URLs như:

~~~text
https://demo.example/landing?utm_source=google&utm_medium=cpc&utm_campaign=rent_oct
https://demo.example/landing?utm_source=%20Google%20&utm_medium=CPC&utm_campaign=rent_oct
https://demo.example/landing?utm_source=GOOGLE&utm_medium=ppc&utm_campaign=rent_oct
~~~

Nếu nhóm đo lường chỉ GROUP BY các giá trị raw, chúng sẽ thành **ba tổ hợp source/medium khác nhau** dù quy ước campaign của tổ chức đều muốn xếp chúng vào **Google / CPC / Paid Search**.

Ngược lại, một phiên không có UTM không nhất thiết là Direct: có thể đến từ referrer, được gắn auto-tagging, hoặc mất tham số qua redirect. Và một phiên có **gclid** không tự chứng minh đó là **Paid Search**, vì Google Ads có nhiều loại quảng cáo, campaign và network.

### 1.1. Tách các khái niệm trước khi viết code

| Trường | Nó trả lời gì? | Ví dụ | Không nên suy ra |
| --- | --- | --- | --- |
| **utm_source** | Ai/nguồn chiến dịch do bên gắn URL khai báo? | google, facebook, newsletter | Chắc chắn là kênh Paid Search |
| **utm_medium** | Phương thức phân phối do người gắn URL khai báo? | cpc, social, email, referral | Nguồn hoặc campaign thực đã được kiểm toán |
| **utm_campaign** | Nhãn chiến dịch | rent_oct | Chiến dịch thực sự có spend hay tăng trưởng |
| **utm_content** | Biến thể nội dung/link | banner_a | Một impression/click đã được xác minh |
| **utm_term** | Từ khóa/đối tượng theo quy ước | generic_keyword | Search query thực hoặc đặc điểm cá nhân |
| **Click ID** | Token do nền tảng quảng cáo cấp để hỗ trợ tracking | gclid, msclkid | Luôn biết đúng channel hay campaign type |
| **Referrer** | Website/URL trước trang landing theo browser | www.google.com | Chắc chắn referrer đầy đủ, đáng tin hoặc organic |
| **Canonical source** | Giá trị nguồn sau chuẩn hóa theo registry | instagram | Nhãn channel |
| **Canonical medium** | Giá trị phương thức sau alias/chuẩn hóa | paid_social | Chắc chắn paid campaign có hiệu quả |
| **Channel** | Nhóm reporting do taxonomy nội bộ định nghĩa | Paid Social | Một trường UTM do nền tảng tự xác nhận |
| **Attribution model** | Quy tắc gán outcome/conversion cho touchpoint | session entry, last non-direct | Có thể thay thế bằng chỉ GROUP BY UTM |

**Canonical source và channel khác nhau.** Google có thể được khai báo cùng medium **cpc** hoặc **organic**; Facebook có thể là **paid_social** hoặc **social**. Không ánh xạ **utm_source=google → Paid Search** cho mọi phiên.

### 1.2. Tại sao phải giữ UTM raw?

Các trường nên có cả:

- **utm_source_raw, utm_medium_raw**: giá trị như nhận được, có kiểm soát dữ liệu cá nhân.
- **utm_source_normalized, utm_medium_normalized**: xử lý ký tự/case/alias đã phê duyệt.
- **channel_id**: kênh báo cáo sau chạy rule.
- **classification_status / reason_code**: vì sao chọn nhãn hoặc chưa chọn được.
- **rule_id / taxonomy_version / classified_at**: quy tắc nào tạo kết quả.

Nếu ghi đè raw thành canonical và chỉ giữ channel, bạn sẽ không thể phân biệt **lỗi tagging mới**, **đổi rule** hay **người dùng thực sự đổi kênh**. Tuy nhiên raw URL có thể chứa query nhạy cảm; lưu có chọn lọc/redact theo chính sách riêng tư, không lưu tràn lan toàn bộ URL hoặc click IDs.

### 1.3. “Unknown” không được sửa bằng áp đặt 100% coverage

Khi marketing hỏi “Tại sao Unknown 20%?”, câu trả lời tốt là: xác định **nhóm lý do có thể sửa** như missing medium, source mới chưa duyệt, internal self-referral, lost UTM qua redirect, placeholder do hệ thống xuất dữ liệu; rồi ưu tiên xử lý.

Một thao tác **COALESCE(channel,'Direct')** làm tỷ lệ Unknown giảm về 0% nhưng **không cải thiện tracking**; nó chỉ chuyển sai số vào Direct.

## 2. Thiết kế taxonomy: danh mục kênh phải loại trừ nhau

### 2.1. Danh mục của bài học

Ví dụ sử dụng **chín nhãn kênh**. Đây là **quy tắc minh họa được định nghĩa cho bài**, không khẳng định giống taxonomy mặc định của bất kỳ nền tảng analytics nào.

| channel_id | Tên hiển thị | Điều kiện báo cáo điển hình | Cảnh báo |
| --- | --- | --- | --- |
| **paid_search** | Paid Search | Search source được duyệt + medium paid-search tương thích | Không suy từ gclid một mình |
| **organic_search** | Organic Search | Search source + organic medium; hoặc search referrer khi không có UTM | Referrer suy luận có độ tin cậy thấp hơn |
| **paid_social** | Paid Social | Social source được duyệt + paid-social medium hoặc cpc theo convention | Phải biết source; cpc đơn lẻ chưa đủ |
| **organic_social** | Organic Social | Social source + social medium; hoặc referrer social có rule rõ | Không mặc nhiên coi mọi social referral là organic thật |
| **email** | Email | Medium email/newsletter đã chuẩn hóa | Source có thể chưa biết dù channel là Email |
| **referral** | Referral | Partner source + referral medium; hoặc external non-search/non-social referrer | Loại internal/self referral, spam |
| **direct** | Direct candidate | Không có campaign tags, click ID hay referrer usable | Là quan sát thiếu tín hiệu, không khẳng định người gõ URL |
| **paid_unclassified** | Paid — chưa biết loại | Auto-tag click ID cho biết paid platform nhưng chưa biết network | Nên enrich bằng ads data nếu được phép |
| **unknown** | Chưa xác định | Tag không đủ, tuple không hợp lệ, self-referral không giải quyết... | Giữ reason_code, không tự gán Direct |

**Lưu ý phân tầng taxonomy:** Nếu doanh nghiệp có Display, Video, Shopping, Affiliate, SMS, Push, Cross-network, AI search, QR/offline, cần **thêm nhóm theo data contract thực tế** chứ không ép những loại ấy vào chín nhãn ví dụ này. Một taxonomy đầy đủ phải định nghĩa **phạm vi, thứ tự ưu tiên và điều kiện loại trừ nhau**.

### 2.2. Mapping theo **source × medium**, không chỉ source

| Source đã chuẩn | Medium đã chuẩn | Channel |
| --- | --- | --- |
| google, bing | cpc, ppc đã quy về cpc | **paid_search** |
| google, bing | organic | **organic_search** |
| facebook, instagram, tiktok | paid_social hoặc cpc | **paid_social** |
| facebook, instagram, tiktok | social | **organic_social** |
| newsletter, crm, mailchimp, hoặc source thiếu | email | **email** |
| partner_a, blog_xyz | referral | **referral** |
| mystery | cpc | **unknown**, cần xác thực source |
| google | thiếu medium | **unknown**, chưa biết paid hay organic |
| facebook | boosted (chưa duyệt) | **unknown**, không tự coi paid |

**Tại sao email có thể map khi source thiếu?** Vì một quy tắc nghiệp vụ của ví dụ cho phép **medium=email** xác định channel-level Email, nhưng giữ **source=unknown** và **confidence thấp hơn**. Nếu tổ chức cần source bắt buộc để phân loại, hãy thay rule này và version taxonomy; không âm thầm sửa số lịch sử.

### 2.3. Registry alias có kiểm duyệt

| Field | Giá trị sau làm sạch | Canonical | Giải thích |
| --- | --- | --- | --- |
| source | google | google | Đúng canonical |
| source | fb | facebook | Alias được duyệt |
| source | ig | instagram | Alias được duyệt |
| medium | ppc | cpc | Alias quy ước trả tiền/click |
| medium | paidsocial | paid_social | Alias được duyệt |
| medium | e-mail | email | Alias được duyệt |
| medium | newsletter | email | Quy ước medium được duyệt |
| medium | boosted | **chưa duyệt** | Không tự map sang paid_social |
| source | mystery | **chưa xác nhận source** | Raw có giá trị nhưng registry không biết |
| source/medium | (not set) | **missing placeholder** | Không dùng làm source thật |

**Không tự dùng fuzzy matching không kiểm soát** để “sửa mọi lỗi chính tả”: facebook và fakebook, google và googlesheets, partner A và partner B có thể là các thực thể khác nhau. Fuzzy suggestions chỉ để đưa vào **review queue**, không auto-publish khi chưa được phê duyệt.

### 2.4. Schema cho một dòng mapping registry

Một bảng registry có thể gồm:

| Cột | Ý nghĩa |
| --- | --- |
| **field_name** | source, medium, campaign, referrer_domain |
| **raw_clean_value** | Giá trị sau case/space/Unicode cleanup, chưa alias |
| **canonical_value** | Giá trị chuẩn được duyệt |
| **match_type** | exact, approved_alias, approved_domain_rule |
| **rule_id** | Định danh rule bất biến |
| **priority** | Thứ tự nếu nhiều rule match |
| **valid_from / valid_to** | Hiệu lực mapping |
| **owner / approved_by** | Ai chịu trách nhiệm |
| **taxonomy_version** | Bản quy tắc báo cáo |
| **rationale / source_evidence** | Lý do và bằng chứng phê duyệt |
| **status** | draft, approved, deprecated |

Quy tắc **không được mâu thuẫn**: cùng một tuple không nên match hai channel với cùng priority. Nếu xung đột, pipeline phải **đánh cờ lỗi**, không chọn ngẫu nhiên rule đứng trước trong database.

## 3. Chuẩn hóa từng tham số UTM: làm sạch đúng nhưng không xóa dấu vết

### 3.1. Chuỗi thao tác nên có thứ tự

Một pipeline thực tế:

1. **Capture** campaign tags ở landing entry, trước redirect/routing làm mất query.
2. **Parse** query bằng bộ parser URL đáng tin, có policy cho duplicate keys.
3. **Chọn whitelist tham số**: utm_source, utm_medium, utm_campaign, utm_content, utm_term và click-ID type cần thiết.
4. **Giới hạn chiều dài, loại ký tự điều khiển**, xử lý UTF-8 và invalid encoding.
5. **Unicode normalization** theo chính sách (thường NFC), **trim khoảng trắng, casefold** với những trường định danh không phân biệt case.
6. **Chuẩn hóa missing/placeholder**: rỗng, chuỗi whitespace, (not set), null từ hệ thống xuất; phân biệt giá trị thực và chữ “null” là placeholder theo contract.
7. **Tra alias registry đã approved** cho source/medium; campaign/content/term có chính sách khác.
8. **Ánh xạ source × medium → channel**, sau khi áp dụng precedence và fallback hợp lệ.
9. **Lưu status/confidence/rule_id/version** để kiểm toán và quản trị thay đổi.
10. **QA** coverage, Unknown reason, rules conflict, cross-platform cost reconciliations.

### 3.2. Không giải mã URL hai lần

Ví dụ truy vấn:

~~~text
?utm_source=%20Google%20&utm_medium=CPC
~~~

Bộ parser URL chuẩn thường đã **percent-decode** chuỗi một lần:

~~~text
utm_source_raw = " Google "
utm_medium_raw = "CPC"
~~~

Sau trim/case:

~~~text
utm_source_clean = "google"
utm_medium_clean = "cpc"
~~~

Nếu percent-decode lần thứ hai một cách mù quáng, chuỗi chứa dấu **%25** hoặc các ký tự encoded khác có thể biến nghĩa ngoài ý muốn. Tương tự, ký tự **+** trong query form encoding thường đại diện cho space; cần dùng parser nhất quán, không tự thay ký tự trong toàn URL.

### 3.3. Chữ hoa/thường và campaign name

Source/medium trong taxonomy ví dụ được xem là **không phân biệt chữ hoa**:

~~~text
" Google " -> "google"
"GOOGLE"   -> "google"
" CPC "    -> "cpc"
"ppc"      -> "cpc"  (qua approved alias)
~~~

**Không tự lower/casefold tất cả các campaign IDs, coupon codes hoặc URL paths** nếu hệ thống nguồn phân biệt case. Với **utm_campaign**, có thể tách:

- **campaign_raw**: nguyên gốc.
- **campaign_clean**: chỉ trim/Unicode normalize theo policy.
- **campaign_canonical**: registry mapping **chỉ khi được phê duyệt**.
- **campaign_id**: ID chuẩn từ ads platform nếu join được đúng tài khoản/campaign/time.

Ví dụ “Sale-A” và “sale-a” có thể là cùng chiến dịch theo một hệ thống, nhưng là hai ID khác nhau theo hệ thống khác; không được khẳng định chúng giống nhau chỉ vì muốn dashboard gọn.

### 3.4. Placeholder và missing không phải giá trị marketing

Giả sử:

~~~text
utm_source_raw="(not set)"
utm_medium_raw="(not set)"
~~~

Nếu exporter ghi placeholder đó vào URL capture thay vì null, chúng ta phải gắn **invalid_placeholder**. Nhưng nếu **không có bất kỳ tham số UTM nào**, đó là tình huống **no_campaign_tags**, khác một landing URL **có thẻ nhưng ghi giá trị sai**.

Sự khác biệt này quyết định workflow:

- **Không có UTM và không referrer** → direct candidate, nhưng vẫn cảnh báo referrer loss.
- **Có UTM placeholder** → unknown_bad_tags, cần sửa tagging/export.
- **Có utm_source=google nhưng thiếu medium** → unknown_partial_utm.
- **Có email medium, thiếu source** → email_channel với source_unknown được phép theo contract của ví dụ.

Không dùng một biểu thức COALESCE chung để xóa bốn lý do trên.

### 3.5. Duplicate UTM parameters

Ví dụ:

~~~text
?utm_source=google&utm_source=facebook&utm_medium=cpc
~~~

Một parser trả **first value**, parser khác trả **last value**, còn parser trả danh sách. Chọn không có chính sách có thể dẫn đến **gán Paid Search hay Paid Social ngẫu nhiên**. Đối với các khóa quyết định channel, cách an toàn là:

- Phát hiện **duplicate key** sau chuẩn hóa tên tham số.
- Nếu các giá trị khác nhau, **quarantine/unknown_conflicting_tags** thay vì chọn bất kỳ.
- Nếu trùng nhau, dedup theo rule được công bố.
- Lưu **tag_quality flag** và thống kê tần suất lỗi, ưu tiên sửa link từ nguồn.

**Nên kiểm tra các keys đổi case**, ví dụ utm_source và UTM_SOURCE nếu parser chuẩn hóa tên keys khác nhau.

## 4. Quy tắc ưu tiên nguồn tín hiệu (precedence)

Một session có thể có **UTM, click ID và referrer** đồng thời. Thứ tự phải có hợp đồng, không dựa vào các if/else rời rạc của nhiều nhóm phân tích.

### 4.1. Thứ tự trong fixture

1. **Kiểm tra tags bị xung đột hoặc thiếu hợp lệ.** Nếu một UTM quyết định nguồn/kênh đã xuất hiện mà không đủ bộ rule, gắn **Unknown có reason**, không tự gán referrer hoặc click ID thay thế.
2. **UTM hợp lệ và đủ điều kiện registry.** Dùng source × medium hoặc approved medium-only rule; gắn provenance **explicit_utm**.
3. **Không có campaign tags nhưng có click ID đáng tin.** Ghi paid platform được suy từ loại ID; nếu chưa biết network thì gắn **paid_unclassified**, không tự suy Paid Search.
4. **Không có UTM/click ID, có referrer hợp lệ.** Phân loại organic search/social hoặc referral theo domain rules; gắn provenance **referrer_inferred**.
5. **Referrer nội bộ/self.** Gắn **unknown_self_referral** để kiểm tra session boundary/cross-domain; không tự đẩy vào Direct.
6. **Không có UTM/click ID/referrer.** Gắn **direct_candidate** theo quy tắc entry phiên của fixture, kèm cảnh báo không xác nhận “người tự gõ URL”.

**Quy tắc này không phải chuẩn bắt buộc cho mọi tổ chức.** Có công ty chọn ads-platform join ưu tiên hơn UTM nếu có bằng chứng click-ID xác thực và UTM bị lỗi. Điều cần giữ là **priority minh bạch, exceptions có review, và không che conflict**.

### 4.2. Click ID không xác định network/campaign type

Một session chỉ có **gclid** cho biết có dấu hiệu auto-tagging của Google Ads, nhưng không thể từ gclid đơn độc kết luận lượt này là **Search** thay vì Shopping, Display, Video hoặc loại campaign khác. Ở ví dụ, nó vào:

~~~text
source = google (inferred)
medium = paid_unknown (inferred)
channel = paid_unclassified
reason = clickid_network_unknown
~~~

Nếu đối soát hợp lệ với quảng cáo qua **click ID + account + thời gian + consent**, có thể cập nhật thành một channel chi tiết ở **taxonomy version mới** với audit trail. Không giữ nguyên một nhãn Paid Search giả chỉ vì dễ làm dashboard.

Tương tự **msclkid**, **fbclid** và các identifier khác không nhất thiết có cùng semantics, điều kiện đáng tin hoặc cấp độ campaign. Không xây quy tắc “mọi click ID đều là Paid Search”.

### 4.3. Referrer là dữ liệu phụ trợ, không phải nguồn hoàn chỉnh

Referrer có thể bị mất hoặc biến đổi do:

- Browser privacy/security policy.
- Chuyển app→browser, webview, deep link.
- Cross-domain payment/SSO.
- Redirect/short link làm mất UTM.
- Tracking prevention/consent.
- Bot/spam hoặc referrer giả.

Một referrer **www.google.com** không có UTM được gắn **organic_search_inferred** theo quy tắc demo, nhưng trong thực tế paid click có thể mất click ID. Cần xem đó là **suy luận**, không phải ground truth.

Với referrer **app.example.com** (own domain của tình huống), nên kiểm tra **self-referral**: trình duyệt quay lại từ auth/payment, cross-domain hoặc session boundary, thay vì gọi đó là referral chất lượng. Production cần **internal domain registry theo hiệu lực và public suffix parsing**; code demo chỉ dùng các host cụ thể và suffix đã định trước.

### 4.4. Attribution không giống channel classification

**Phân loại session entry channel** trả lời: “Phiên này được gắn nhãn gì từ tín hiệu ở entry?”.

**Attribution** trả lời: “Một conversion được gán cho touchpoint/marketing investment nào trong chuỗi lịch sử?”.

Chỉ với một bảng session-level, chưa thể tự tạo **last non-direct user attribution**, multi-touch hoặc incrementality. User có thể đến từ Paid Search lần đầu, rồi quay lại Direct để mua. Nếu dashboard gán purchase vào **entry session** khác với gán theo **last eligible non-direct**, kết quả sẽ khác. Đó là **khác mô hình phân bổ outcome**, không phải lỗi chuẩn hóa UTM.

## 5. Case study: 30 landing sessions với UTM không đồng nhất

Giả sử một nền tảng thử nghiệm thu hút người dùng tìm thuê bằng Google, Bing, social, email và đối tác. Chúng ta có **30 sessions** trong **01–07/10/2026 UTC**, mỗi session có một landing entry và một cờ **qualified_conversion** trong cùng session. Dữ liệu, nhãn đúng và quy tắc phân loại đều là **fixture học tập**, không phải dữ liệu thực.

**Hợp đồng đếm:**

- **Grain = session_id**; S01 đến S30, mỗi session đúng một dòng.
- **utm_source_raw, utm_medium_raw** ở entry session, không lấy UTM của một pageview sau đó để ghi lại lịch sử.
- **referrer_host** ở entry, sau khi parse/strip URL với nguồn đáng tin.
- **click_id_type** chỉ cho biết loại click ID phát hiện, **không lưu token thật** trong báo cáo.
- **qualified_conversion ∈ {0,1}**: có ≥1 qualified conversion trong phiên. Một session có hai conversion vẫn chỉ đóng góp 1 session converted.
- **channel** là kết quả của taxonomy **DEMO-CHANNEL-v1**, không phải nhãn có sẵn từ marketing platform.
- Không có thiếu entry session hay duplicate trong fixture. Với dữ liệu thật phải chứng minh qua data QA, không suy giả định từ một bảng trống.

### 5.1. Định dạng các trường rỗng trong bảng

Ký hiệu **—** là không có giá trị tại entry (null/blank theo fixture); không phải chuỗi cần gắn vào URL. Giá trị **“(not set)”** trong S21 là **raw placeholder thực sự**, vì vậy khác dấu —. Những giá trị có dấu cách trước/sau được chú thích riêng.

| Session | utm_source raw | utm_medium raw | Referrer host | Click ID type | Converted? |
| --- | --- | --- | --- | --- | ---: |
| **S01** | google | cpc | — | — | **1** |
| **S02** | “ Google ” (có khoảng trắng) | “ CPC ” (có khoảng trắng) | — | — | 0 |
| **S03** | GOOGLE | ppc | — | — | 0 |
| **S04** | bing | cpc | — | — | **1** |
| **S05** | google | organic | — | — | **1** |
| **S06** | bing | “ Organic ” (có khoảng trắng) | — | — | 0 |
| **S07** | google | — | www.google.com | — | 0 |
| **S08** | Facebook | paid_social | — | — | 0 |
| **S09** | IG | paidsocial | — | — | **1** |
| **S10** | Instagram | social | — | — | 0 |
| **S11** | facebook | social | — | — | 0 |
| **S12** | tiktok | social | — | — | 0 |
| **S13** | NEWSLETTER | email | — | — | **1** |
| **S14** | CRM | e-mail | — | — | 0 |
| **S15** | — | email | — | — | 0 |
| **S16** | partner_a | referral | — | — | 0 |
| **S17** | blog_xyz | referral | — | — | **1** |
| **S18** | — | — | example.org | — | 0 |
| **S19** | — | — | www.google.com | — | 0 |
| **S20** | — | — | — | — | **1** |
| **S21** | (not set) | (not set) | — | — | 0 |
| **S22** | ig | cpc | — | — | 0 |
| **S23** | google | — | — | — | 0 |
| **S24** | mystery | cpc | — | — | **1** |
| **S25** | google | cpc | — | gclid | 0 |
| **S26** | — | — | — | gclid | 0 |
| **S27** | — | — | app.example.com | — | 0 |
| **S28** | mailchimp | newsletter | — | — | **1** |
| **S29** | fb | boosted | — | — | 0 |
| **S30** | facebook | paidsocial | — | — | 0 |
| **Tổng** | **30 entry sessions** | | | | **9** |

**Đối soát:** Có **25 sessions chứa ít nhất một raw UTM value không rỗng**, **1 session click-ID-only**, **3 sessions referrer-only**, và **1 session không tín hiệu entry**. Các sessions referrer-only là S18, S19 và S27; session click-only là S26. S02 và S06 có khoảng trắng bao ngoài cần trim.

### 5.2. Mapping được mong đợi sau chuẩn hóa

| Session | Canonical source / medium | channel_id | Lý do hoặc provenance |
| --- | --- | --- | --- |
| **S01** | google / cpc | **paid_search** | explicit_utm |
| **S02** | google / cpc | **paid_search** | trim + casefold |
| **S03** | google / cpc | **paid_search** | ppc → cpc |
| **S04** | bing / cpc | **paid_search** | explicit_utm |
| **S05** | google / organic | **organic_search** | explicit_utm |
| **S06** | bing / organic | **organic_search** | trim + casefold |
| **S07** | google / missing | **unknown** | incomplete_utm; không dùng referrer đè |
| **S08** | facebook / paid_social | **paid_social** | explicit_utm |
| **S09** | instagram / paid_social | **paid_social** | IG, paidsocial alias |
| **S10** | instagram / social | **organic_social** | explicit_utm |
| **S11** | facebook / social | **organic_social** | explicit_utm |
| **S12** | tiktok / social | **organic_social** | explicit_utm |
| **S13** | newsletter / email | **email** | explicit_utm |
| **S14** | crm / email | **email** | e-mail alias |
| **S15** | missing / email | **email** | medium_only; source_unknown |
| **S16** | partner_a / referral | **referral** | approved partner |
| **S17** | blog_xyz / referral | **referral** | approved partner |
| **S18** | inferred example.org / missing | **referral** | referrer_inferred |
| **S19** | inferred google / missing | **organic_search** | referrer_inferred |
| **S20** | missing / missing | **direct** | direct_candidate, không đủ tín hiệu |
| **S21** | missing placeholder / missing placeholder | **unknown** | invalid_placeholder |
| **S22** | instagram / cpc | **paid_social** | social source + cpc convention |
| **S23** | google / missing | **unknown** | missing_medium |
| **S24** | mystery / cpc | **unknown** | unmapped_source |
| **S25** | google / cpc | **paid_search** | valid UTM takes precedence over gclid |
| **S26** | inferred google / paid_unknown | **paid_unclassified** | clickid_network_unknown |
| **S27** | inferred own domain / missing | **unknown** | self_referral |
| **S28** | mailchimp / email | **email** | newsletter medium alias |
| **S29** | facebook / boosted | **unknown** | unapproved_medium |
| **S30** | facebook / paid_social | **paid_social** | paidsocial alias |

**Hai bài học ở đây:**

1. **S07 và S23** có source google nhưng thiếu medium ⇒ **không gán Paid Search hay Organic Search**; riêng S07 có referrer google vẫn không override explicit incomplete UTM theo policy demo.
2. **S26** có **gclid nhưng không UTM** ⇒ biết có dấu hiệu Google Ads trả phí, **chưa đủ để kết luận Paid Search**. Nhóm **paid_unclassified** minh bạch hơn và nên được đưa vào danh sách enrichment.

### 5.3. Tổng hợp theo channel sau ánh xạ

| Channel | Sessions | Qualified conversions | Session conversion rate |
| --- | ---: | ---: | ---: |
| **paid_search** | **5** | **2** | **40,00%** |
| **organic_search** | **3** | **1** | **33,33%** |
| **paid_social** | **4** | **1** | **25,00%** |
| **organic_social** | **3** | **0** | **0,00%** |
| **email** | **4** | **2** | **50,00%** |
| **referral** | **3** | **1** | **33,33%** |
| **direct** | **1** | **1** | **100,00%** |
| **paid_unclassified** | **1** | **0** | **0,00%** |
| **unknown** | **6** | **1** | **16,67%** |
| **Tổng** | **30** | **9** | **30,00%** |

Các tỷ lệ chỉ là **mô tả trong bộ dữ liệu 30 phiên giả định**, không đủ chứng minh channel nào “tốt nhất”. Direct 100% chỉ có **1 phiên**, ví dụ điển hình cho thấy **phần trăm không có n gây hiểu lầm**.

### 5.4. Dashboard data quality trước khi so performance

Một số tỷ lệ có thể kiểm tra:

\[
\mathrm{UnknownChannelShare}
=\frac{6}{30}=\boxed{20{,}00\%}.
\]

\[
\mathrm{KnownChannelCoverage}
=\frac{24}{30}=\boxed{80{,}00\%}.
\]

\[
\mathrm{AnyRawUTMShare}
=\frac{25}{30}\approx\boxed{83{,}33\%}.
\]

\[
\mathrm{ClassifiedAmongRawTagged}
=\frac{20}{25}=\boxed{80{,}00\%}.
\]

**Giải thích khác biệt:** 25 sessions có raw UTM, trong đó 20 được xác định kênh bằng UTM rule, 5 có lỗi/thiếu tuple; 1 session self-referrer không có UTM cũng vào Unknown ⇒ **6 Unknown toàn bộ**.

Trong 30 phiên, **9** conversion:

- **Unknown conversions**: **1** (S24).
- **Known conversions**: **8** trên **24** sessions đã xác định channel.
- **Conversion rate nếu chỉ xem Known**: \(8/24=\boxed{33{,}33\%}\).
- **Overall conversion rate đúng toàn tập**: \(9/30=\boxed{30{,}00\%}\).

Nếu dashboard âm thầm **loại Unknown**, rate chung tăng từ 30% lên 33,33% **không phải do marketing cải thiện**; đó là thay đổi **population được báo cáo**. Unknown có thể khác các kênh biết được; không suy Unknown là missing-at-random.

### 5.5. Tách nguyên nhân Unknown để sửa có mục tiêu

| Unknown reason | Session | Số phiên | Hướng kiểm tra |
| --- | --- | ---: | --- |
| **incomplete_utm / missing_medium** | S07, S23 | **2** | Rule bắt buộc utm_source và utm_medium khi tag paid/organic; sửa link generator |
| **invalid_placeholder** | S21 | **1** | Tìm nơi exporter/copy-link chèn (not set) |
| **unmapped_source** | S24 | **1** | Review owner/campaign metadata, không auto-map mystery |
| **self_referral** | S27 | **1** | Cross-domain tracking, session boundary, redirect |
| **unapproved_medium** | S29 | **1** | Xác minh nghĩa boosted, thêm alias có phê duyệt |
| **Tổng** | **6 session** | **6** | **Không tự đẩy vào Direct** |

**Ưu tiên review:** Nếu Unknown có conversions, spend hoặc traffic lớn, cần điều tra trước vì có thể làm lệch quyết định budget. Nhưng không dùng conversion outcome để **bịa mapping**; mapping phải dựa trên evidence về nguồn traffic.

## 6. UTM normalization khác attribution, cost matching và incrementality

### 6.1. Conversion rate trong bảng chỉ theo **entry session**

Ở fixture:

\[
\mathrm{SessionCVR}_c
=\frac{\text{số session thuộc channel c có ≥1 conversion}}
{\text{số session entry thuộc channel c}}.
\]

Đây là conversion trong **cùng session**. Nếu conversion xảy ra sau 7 ngày, phải quyết định user attribution window, cross-device identity và conversion eligibility; session table không tự giải quyết được.

Một người có ba sessions Paid Search→Email→Direct và chuyển đổi trong Direct có thể được quy theo **entry session Direct** hoặc theo một **last non-direct** model ra Email. Cả hai có mục đích khác và không được tráo bảng channel classification thành bảng MTA.

### 6.2. CAC và ROAS cần nhiều hơn UTM

Sau khi nhãn channel tin cậy, **CAC/ROAS** có thể cần:

- **Spend** từ ad platform, đúng account, campaign, currency, time zone, refund/credit policy.
- **Conversion outcome** ở đúng grain và attribution window.
- **Revenue** net/gross theo contract, trong cửa sổ đủ thời gian.
- **Cost allocation** khi campaign/network không match một–một với UTM.
- **Incrementality** nếu muốn biết quảng cáo **gây ra** thêm bao nhiêu conversions, thay vì attribution tổng quan.

Không thể lấy 5 paid_search sessions trong fixture rồi bịa spend hoặc CAC. **S26 gclid-only không đủ loại network** nên không gán spend vào Paid Search dựa trên click ID đơn lẻ.

### 6.3. Tại sao Unknown quan trọng với phân tích kinh tế?

Nếu một chiến dịch tiêu nhiều tiền nhưng UTM bị mất, sessions paid có thể rơi vào **Direct** hoặc **Unknown**:

- **Paid Search CAC** có thể trông xấu vì thiếu conversions được gán, hoặc ngược lại trông tốt do thiếu visits.
- **Email retention** có thể bị thổi phồng nếu email link không tag và user quay lại Direct.
- **Referral** có thể nhận nhầm internal payment portal traffic.

Trong báo cáo cần có **tỷ lệ Unknown, missing tags, cost-to-session join coverage, pending attribution**. Không chỉ báo ROAS một con số rồi giấu coverage.

### 6.4. Các câu hỏi đúng khi Unknown tăng

1. Unknown tăng do **những source/medium tuple nào** (counts, trend và conversions)?
2. Có liên quan **campaign mới, app version, link shortener, redirect, consent banner** không?
3. Có tăng **clickid_network_unknown** vì ads campaign type không đồng bộ?
4. Có tăng self-referral vì thay đổi **auth/payment cross-domain**?
5. Registry alias mới có **effective date, owner và test** không?
6. Thay đổi sau cập nhật là do **người dùng/marketing đổi hành vi** hay do **định nghĩa kênh đổi**?

Khi mapping được sửa, nên báo **trước/sau correction theo taxonomy version**, tránh dùng chuỗi thời gian với hai định nghĩa mà không có nhãn gãy.

## 7. Thực hành Python: dựng 30 entry sessions

Phần sau dùng **Python 3, pandas, NumPy** và standard library. Các khối code được thiết kế để chạy **theo thứ tự** trong một notebook/session; dữ liệu tạo ngay tại chỗ. Không cần đăng nhập vào công cụ marketing, không gọi API thực và không có token click ID nhạy cảm.

### 7.1. Dữ liệu raw đúng như bảng

~~~python
import pandas as pd
import numpy as np
import unicodedata

# One row = one landing session.
# Fields:
# session_id, source_raw, medium_raw, referrer_host, click_id_type, converted.
session_spec = [
    ("S01", "google",     "cpc",        None,             None,    1),
    ("S02", " Google ",   " CPC ",      None,             None,    0),
    ("S03", "GOOGLE",     "ppc",        None,             None,    0),
    ("S04", "bing",       "cpc",        None,             None,    1),
    ("S05", "google",     "organic",    None,             None,    1),
    ("S06", "bing",       " Organic ",  None,             None,    0),
    ("S07", "google",     None,         "www.google.com", None,    0),
    ("S08", "Facebook",   "paid_social",None,             None,    0),
    ("S09", "IG",         "paidsocial", None,             None,    1),
    ("S10", "Instagram",  "social",     None,             None,    0),
    ("S11", "facebook",   "social",     None,             None,    0),
    ("S12", "tiktok",     "social",     None,             None,    0),
    ("S13", "NEWSLETTER", "email",      None,             None,    1),
    ("S14", "CRM",        "e-mail",     None,             None,    0),
    ("S15", None,         "email",     None,             None,    0),
    ("S16", "partner_a",  "referral",  None,             None,    0),
    ("S17", "blog_xyz",   "referral",  None,             None,    1),
    ("S18", None,         None,        "example.org",    None,    0),
    ("S19", None,         None,        "www.google.com", None,    0),
    ("S20", None,         None,        None,             None,    1),
    ("S21", "(not set)",  "(not set)", None,             None,    0),
    ("S22", "ig",         "cpc",        None,             None,    0),
    ("S23", "google",     None,         None,             None,    0),
    ("S24", "mystery",    "cpc",        None,             None,    1),
    ("S25", "google",     "cpc",        None,             "gclid", 0),
    ("S26", None,         None,        None,             "gclid", 0),
    ("S27", None,         None,        "app.example.com",None,    0),
    ("S28", "mailchimp",  "newsletter",None,             None,    1),
    ("S29", "fb",         "boosted",    None,             None,    0),
    ("S30", "facebook",   "paidsocial",None,             None,    0),
]

df = pd.DataFrame(
    session_spec,
    columns=[
        "session_id", "utm_source_raw", "utm_medium_raw",
        "referrer_host", "click_id_type", "converted"
    ],
)

df["landing_at_utc"] = (
    pd.Timestamp("2026-10-01T00:00:00Z") +
    pd.to_timedelta(np.arange(len(df))*4, unit="h")
)
df["taxonomy_version"] = "DEMO-CHANNEL-v1"

assert len(df) == 30
assert df["session_id"].is_unique
assert df["converted"].isin([0, 1]).all()
assert int(df["converted"].sum()) == 9
assert df["landing_at_utc"].ge(
    pd.Timestamp("2026-10-01T00:00:00Z")
).all()
assert df["landing_at_utc"].lt(
    pd.Timestamp("2026-10-08T00:00:00Z")
).all()
print(df.head(7).to_string(index=False))
~~~

**Khóa đếm:** 30 sessions = 30 rows; **9** là số phiên có cờ conversion=1, không nhất thiết là 9 user hoặc 9 orders. Không dùng COUNT(*) từ một join event nhiều-nhiều để đo số sessions.

### 7.2. Chuẩn hóa raw strings, giữ alias được duyệt

~~~python
PLACEHOLDERS = {
    "", "(not set)", "not set", "(none)", "none",
    "null", "n/a", "undefined",
}

SOURCE_ALIASES = {
    "fb": "facebook",
    "ig": "instagram",
}

MEDIUM_ALIASES = {
    "ppc": "cpc",
    "paidsocial": "paid_social",
    "e-mail": "email",
    "newsletter": "email",
}

SEARCH_SOURCES = {"google", "bing"}
SOCIAL_SOURCES = {"facebook", "instagram", "tiktok"}
EMAIL_SOURCES = {"newsletter", "crm", "mailchimp"}
PARTNER_SOURCES = {"partner_a", "blog_xyz"}
APPROVED_SOURCES = (
    SEARCH_SOURCES | SOCIAL_SOURCES |
    EMAIL_SOURCES | PARTNER_SOURCES
)
APPROVED_MEDIA = {
    "cpc", "organic", "paid_social", "social", "email",
    "referral",
}

def clean_identifier(value):
    """NFC + trim + casefold cho source/medium/referrer demo."""
    if value is None or pd.isna(value):
        return None
    text = unicodedata.normalize(
        "NFC", str(value)
    ).strip().casefold()
    text = " ".join(text.split())
    if text in PLACEHOLDERS:
        return None
    return text

def canonical_source(raw):
    cleaned = clean_identifier(raw)
    if cleaned is None:
        return None
    return SOURCE_ALIASES.get(cleaned, cleaned)

def canonical_medium(raw):
    cleaned = clean_identifier(raw)
    if cleaned is None:
        return None
    return MEDIUM_ALIASES.get(cleaned, cleaned)

def raw_param_present(value):
    """Có chuỗi UTM thật trong input; placeholder vẫn là raw signal."""
    if value is None or pd.isna(value):
        return False
    return str(value).strip() != ""

df["source_normalized"] = df["utm_source_raw"].map(
    canonical_source
)
df["medium_normalized"] = df["utm_medium_raw"].map(
    canonical_medium
)
df["has_raw_utm"] = df.apply(
    lambda r: (
        raw_param_present(r["utm_source_raw"]) or
        raw_param_present(r["utm_medium_raw"])
    ),
    axis=1,
)

assert int(df["has_raw_utm"].sum()) == 25
assert df.loc[
    df["session_id"].eq("S02"), "source_normalized"
].iloc[0] == "google"
assert df.loc[
    df["session_id"].eq("S03"), "medium_normalized"
].iloc[0] == "cpc"
assert df.loc[
    df["session_id"].eq("S09"), "source_normalized"
].iloc[0] == "instagram"
assert df.loc[
    df["session_id"].eq("S14"), "medium_normalized"
].iloc[0] == "email"
assert df.loc[
    df["session_id"].eq("S21"), "source_normalized"
].isna().all()
~~~

**Điểm cần nhớ:** S21 có **has_raw_utm=True** nhưng normalized source/medium đều missing do placeholder. Nếu chỉ xét normalized fields để quyết định Direct, bạn sẽ **đánh mất bằng chứng lỗi tagging** và phân loại nhầm.

### 7.3. Nhận diện host referrer an toàn trong phạm vi demo

~~~python
def domain_is(host, known_domain):
    """Exact host hoặc subdomain thực; không match evilgoogle.com."""
    if host is None:
        return False
    return (
        host == known_domain or
        host.endswith("." + known_domain)
    )

def referrer_kind(host_raw):
    host = clean_identifier(host_raw)
    if host is None:
        return "none"

    # Trong fixture, app.example.com là own domain.
    if domain_is(host, "app.example.com"):
        return "self"
    if any(domain_is(host, d) for d in ["google.com", "bing.com"]):
        return "search"
    if any(domain_is(host, d) for d in [
        "facebook.com", "instagram.com", "tiktok.com"
    ]):
        return "social"
    return "external"

assert referrer_kind("www.google.com") == "search"
assert referrer_kind("example.org") == "external"
assert referrer_kind("app.example.com") == "self"
assert referrer_kind(None) == "none"
assert not domain_is("evilgoogle.com", "google.com")
~~~

**Giới hạn:** Đây là domain suffix rule **minh họa trên các host đã parse**. Production phải chuẩn hóa IDNA, phân biệt eTLD+1 bằng **Public Suffix List**, bảo vệ khỏi spoof/homograph và dùng registry host nội bộ/cross-domain. Không dùng đoạn này như bộ phân loại domain internet đầy đủ.

## 8. Thực hành Python: bộ phân loại có lý do rõ ràng

### 8.1. Một hàm trả cả channel, reason và provenance

~~~python
def classify_entry(row):
    src = canonical_source(row["utm_source_raw"])
    med = canonical_medium(row["utm_medium_raw"])
    has_tag = bool(row["has_raw_utm"])
    click_kind = clean_identifier(row["click_id_type"])
    host = clean_identifier(row["referrer_host"])

    def result(channel, reason, evidence,
               source=src, medium=med):
        return {
            "channel": channel,
            "reason_code": reason,
            "evidence": evidence,
            "source_for_reporting": source,
            "medium_for_reporting": medium,
            "taxonomy_version_applied": "DEMO-CHANNEL-v1",
        }

    # 1) Raw UTM có mặt: không tự fallback click ID/referrer
    # nếu tuple không đủ chuẩn theo taxonomy.
    if has_tag:
        # Medium-only email được duyệt, source vẫn missing.
        if med == "email" and (
            src is None or src in EMAIL_SOURCES
        ):
            if src is None:
                return result(
                    "email", "missing_email_source_allowed",
                    "utm_medium_only"
                )
            return result(
                "email", "approved_source_medium", "utm_rule"
            )

        if src in SEARCH_SOURCES and med == "cpc":
            return result(
                "paid_search", "approved_source_medium", "utm_rule"
            )
        if src in SEARCH_SOURCES and med == "organic":
            return result(
                "organic_search", "approved_source_medium", "utm_rule"
            )
        if src in SOCIAL_SOURCES and med in {
            "paid_social", "cpc"
        }:
            return result(
                "paid_social", "approved_source_medium", "utm_rule"
            )
        if src in SOCIAL_SOURCES and med == "social":
            return result(
                "organic_social", "approved_source_medium", "utm_rule"
            )
        if src in PARTNER_SOURCES and med == "referral":
            return result(
                "referral", "approved_source_medium", "utm_rule"
            )

        # Reason codes có thứ tự kiểm tra, không đoán nhãn.
        if src is None and med is None:
            return result(
                "unknown", "invalid_placeholder", "bad_utm"
            )
        if med is None:
            reason = (
                "incomplete_utm" if host is not None
                else "missing_medium"
            )
            return result("unknown", reason, "bad_utm")
        if src is None:
            return result(
                "unknown", "missing_source", "bad_utm"
            )
        if src not in APPROVED_SOURCES:
            return result(
                "unknown", "unmapped_source", "bad_utm"
            )
        if med not in APPROVED_MEDIA:
            return result(
                "unknown", "unapproved_medium", "bad_utm"
            )
        return result(
            "unknown", "incompatible_source_medium", "bad_utm"
        )

    # 2) Không có campaign tags: click ID cho biết platform,
    # không tự chứng minh network/campaign type.
    if click_kind == "gclid":
        return result(
            "paid_unclassified", "clickid_network_unknown",
            "clickid_inferred",
            source="google", medium="paid_unknown"
        )
    if click_kind is not None:
        return result(
            "unknown", "unverified_clickid_type",
            "clickid_unverified"
        )

    # 3) Không UTM/click ID: dùng referrer nếu có.
    kind = referrer_kind(host)
    if kind == "self":
        return result(
            "unknown", "self_referral", "internal_referrer",
            source=host
        )
    if kind == "search":
        source = (
            "google" if domain_is(host, "google.com")
            else "bing"
        )
        return result(
            "organic_search", "search_referrer_heuristic",
            "referrer_inferred", source=source
        )
    if kind == "social":
        return result(
            "organic_social", "social_referrer_heuristic",
            "referrer_inferred", source=host
        )
    if kind == "external":
        return result(
            "referral", "external_referrer_heuristic",
            "referrer_inferred", source=host
        )

    # 4) Không có tín hiệu: chỉ là direct candidate.
    return result(
        "direct", "direct_candidate", "no_entry_signal"
    )

classified = pd.DataFrame(
    [classify_entry(row) for _, row in df.iterrows()]
)
assert len(classified) == len(df)
df = pd.concat([df.reset_index(drop=True), classified], axis=1)

print(df[[
    "session_id", "source_normalized", "medium_normalized",
    "channel", "reason_code", "evidence",
]].to_string(index=False))
~~~

**Lưu ý quan trọng:** Kết quả **evidence=utm_rule** thể hiện **quy tắc trên tag do campaign khai báo**, không khẳng định một nền tảng quảng cáo đã xác nhận đó là paid traffic. Ngược lại referrer_inferred và clickid_inferred là **suy luận từ một tín hiệu khác** với độ mạnh yếu khác nhau.

### 8.2. Test từng session để phát hiện nhãn sai

~~~python
EXPECTED_CHANNEL = {
    "S01": "paid_search",
    "S02": "paid_search",
    "S03": "paid_search",
    "S04": "paid_search",
    "S05": "organic_search",
    "S06": "organic_search",
    "S07": "unknown",
    "S08": "paid_social",
    "S09": "paid_social",
    "S10": "organic_social",
    "S11": "organic_social",
    "S12": "organic_social",
    "S13": "email",
    "S14": "email",
    "S15": "email",
    "S16": "referral",
    "S17": "referral",
    "S18": "referral",
    "S19": "organic_search",
    "S20": "direct",
    "S21": "unknown",
    "S22": "paid_social",
    "S23": "unknown",
    "S24": "unknown",
    "S25": "paid_search",
    "S26": "paid_unclassified",
    "S27": "unknown",
    "S28": "email",
    "S29": "unknown",
    "S30": "paid_social",
}

actual = df.set_index("session_id")["channel"].to_dict()
assert actual == EXPECTED_CHANNEL

reasons = df.set_index("session_id")["reason_code"]
assert reasons["S07"] == "incomplete_utm"
assert reasons["S21"] == "invalid_placeholder"
assert reasons["S23"] == "missing_medium"
assert reasons["S24"] == "unmapped_source"
assert reasons["S26"] == "clickid_network_unknown"
assert reasons["S27"] == "self_referral"
assert reasons["S29"] == "unapproved_medium"
assert df.loc[
    df["session_id"].eq("S15"), "evidence"
].iloc[0] == "utm_medium_only"
assert df.loc[
    df["session_id"].eq("S25"), "evidence"
].iloc[0] == "utm_rule"  # UTM hợp lệ ưu tiên trước gclid.
~~~

**Không chỉ test channel tổng:** Một thay đổi rule có thể chuyển S07 từ Unknown sang Organic Search mà vẫn giữ tỷ lệ Unknown tổng nếu một phiên khác đổi chiều. Vì vậy unit tests **theo từng representative case** là cần thiết.

### 8.3. So sánh bảng channel và conversions

~~~python
channel_report = (
    df.groupby("channel", dropna=False)
    .agg(
        sessions=("session_id", "nunique"),
        conversions=("converted", "sum"),
    )
    .sort_index()
)
channel_report["session_cvr"] = (
    channel_report["conversions"] /
    channel_report["sessions"]
)
channel_report["session_share"] = (
    channel_report["sessions"] / len(df)
)
print(channel_report.round(4))

EXPECTED_COUNTS = {
    "paid_search": (5, 2),
    "organic_search": (3, 1),
    "paid_social": (4, 1),
    "organic_social": (3, 0),
    "email": (4, 2),
    "referral": (3, 1),
    "direct": (1, 1),
    "paid_unclassified": (1, 0),
    "unknown": (6, 1),
}
for channel, (sessions, conversions) in EXPECTED_COUNTS.items():
    assert channel_report.loc[channel, "sessions"] == sessions
    assert channel_report.loc[channel, "conversions"] == conversions

assert int(channel_report["sessions"].sum()) == 30
assert int(channel_report["conversions"].sum()) == 9
assert np.isclose(df["converted"].mean(), 9/30)
assert np.isclose(
    channel_report.loc["unknown", "session_cvr"], 1/6
)
~~~

### 8.4. QA về coverage và attribution ambiguity

~~~python
raw_utm_count = int(df["has_raw_utm"].sum())
classified_via_utm = int(
    df["evidence"].isin(["utm_rule", "utm_medium_only"]).sum()
)
unknown_count = int(df["channel"].eq("unknown").sum())
known_count = len(df) - unknown_count
click_only = int(
    (~df["has_raw_utm"] &
     df["click_id_type"].notna()).sum()
)
referrer_only = int(
    (~df["has_raw_utm"] &
     df["click_id_type"].isna() &
     df["referrer_host"].notna()).sum()
)
no_signal = int(
    (~df["has_raw_utm"] &
     df["click_id_type"].isna() &
     df["referrer_host"].isna()).sum()
)

assert raw_utm_count == 25
assert classified_via_utm == 20
assert unknown_count == 6
assert known_count == 24
assert click_only == 1
assert referrer_only == 3
assert no_signal == 1
assert raw_utm_count + click_only + referrer_only + no_signal == 30

known = df.loc[df["channel"].ne("unknown")]
unknown = df.loc[df["channel"].eq("unknown")]
assert int(known["converted"].sum()) == 8
assert int(unknown["converted"].sum()) == 1
assert np.isclose(known["converted"].mean(), 8/24)

coverage = {
    "any_raw_utm_share": raw_utm_count / len(df),
    "resolved_among_raw_utm": classified_via_utm/raw_utm_count,
    "known_channel_coverage": known_count/len(df),
    "unknown_channel_share": unknown_count/len(df),
    "overall_session_cvr": df["converted"].mean(),
    "known_only_session_cvr": known["converted"].mean(),
}
print(pd.Series(coverage).round(5))
~~~

**Mẫu số khác nhau:** **20/25** là tỷ lệ mapping giải quyết được trên session **đã có raw tags**; **24/30** là coverage của tất cả channel; **9/30** là conversion toàn cohort. Không lấy 20/25 thay cho 24/30, cũng không coi “classifiable” đồng nghĩa “measured conversion”.

## 9. Thực hành Python: parse URL an toàn và phát hiện UTM bị xung đột

Dữ liệu ở mục 7 giả định collector đã tách **raw source/medium**. Trên một landing URL thực tế, cần parser đúng. Ví dụ sau minh họa với **standard library**, không lưu click-ID value và **không trả toàn bộ URL** vào kết quả.

### 9.1. Parse một lần và giữ các khóa cho phép

~~~python
from urllib.parse import urlsplit, parse_qsl
from collections import defaultdict

UTM_KEYS = {
    "utm_source", "utm_medium", "utm_campaign",
    "utm_content", "utm_term",
}
CLICK_KEYS = {"gclid", "msclkid", "fbclid"}

def parse_campaign_tags(url):
    """
    Demo: nhận URL landing, trả UTM raw, click_id_type
    và danh sách conflicted keys; không trả click ID token.
    Production phải xét chính sách URL length/PII/consent.
    """
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("Landing URL phải là chuỗi <=2048 ký tự")
    query = urlsplit(url).query

    # parse_qsl percent-decode MỘT lần và xử lý + form-encoding.
    pairs = parse_qsl(
        query, keep_blank_values=True,
        encoding="utf-8", errors="replace",
        max_num_fields=50,
    )

    values = defaultdict(list)
    click_types = set()
    for key, value in pairs:
        clean_key = key.strip().casefold()
        if clean_key in UTM_KEYS:
            # Không ghi toàn query string vào output.
            values[clean_key].append(value)
        elif clean_key in CLICK_KEYS and value.strip():
            # Chỉ ghi nhận loại token, không log token thật.
            click_types.add(clean_key)

    def equivalent_text(x):
        # Chỉ so duplicate key; chưa áp alias giữa các systems.
        return unicodedata.normalize(
            "NFC", x
        ).strip().casefold()

    conflicting = [
        key for key, observed in values.items()
        if len({equivalent_text(v) for v in observed}) > 1
    ]
    if len(click_types) > 1:
        conflicting.append("multiple_click_id_types")

    out = {
        key: (observed[0] if observed else None)
        for key in UTM_KEYS
        for observed in [values.get(key, [])]
    }
    # Tách key present (kể cả giá trị rỗng) khỏi hoàn toàn không có key.
    out["utm_keys_present"] = any(
        len(values.get(key, [])) > 0 for key in UTM_KEYS
    )
    out["click_id_type"] = (
        next(iter(click_types)) if len(click_types) == 1
        else None
    )
    out["conflicting_keys"] = sorted(conflicting)
    out["bad_encoding"] = any(
        "\ufffd" in item
        for observed in values.values()
        for item in observed
    )
    return out

p1 = parse_campaign_tags(
    "https://demo.example/landing"
    "?utm_source=%20Google%20&utm_medium=CPC"
    "&utm_campaign=rent_oct"
)
assert p1["utm_source"] == " Google "
assert p1["utm_medium"] == "CPC"
assert canonical_source(p1["utm_source"]) == "google"
assert canonical_medium(p1["utm_medium"]) == "cpc"
assert p1["conflicting_keys"] == []

p2 = parse_campaign_tags(
    "https://demo.example/landing"
    "?utm_source=google&utm_source=facebook&utm_medium=cpc"
)
assert p2["conflicting_keys"] == ["utm_source"]

p3 = parse_campaign_tags(
    "https://demo.example/landing?gclid=DO_NOT_LOG_TOKEN"
)
assert p3["click_id_type"] == "gclid"
assert "DO_NOT_LOG_TOKEN" not in str(p3)
~~~

**Điểm bảo mật:** Demo trả những trường UTM raw có thể vẫn chứa thông tin người dùng **nếu người tạo link đã gắn PII trái quy định vào campaign/term**. Trong production cần **PII detection/redaction, giới hạn retention, quyền truy cập, consent** trước khi lưu/hiển thị raw values. Không dùng log URL hoặc click token làm tài liệu debugging công khai.

### 9.2. Duplicate key chưa được giải quyết không được đưa vào classifier bình thường

~~~python
def safe_classification_from_url(url):
    parsed = parse_campaign_tags(url)
    if parsed["conflicting_keys"] or parsed["bad_encoding"]:
        return {
            "channel": "unknown",
            "reason_code": (
                "conflicting_duplicate_tags"
                if parsed["conflicting_keys"]
                else "invalid_url_encoding"
            ),
            "evidence": "quarantined_url",
        }

    row = {
        "utm_source_raw": parsed["utm_source"],
        "utm_medium_raw": parsed["utm_medium"],
        "referrer_host": None,
        "click_id_type": parsed["click_id_type"],
    }
    # URL layer biết key đã hiện diện kể cả value rỗng.
    # Không biến ?utm_source=&utm_medium= thành Direct.
    row["has_raw_utm"] = parsed["utm_keys_present"]
    return classify_entry(row)

conflict = safe_classification_from_url(
    "https://demo.example/landing"
    "?utm_source=google&utm_source=facebook&utm_medium=cpc"
)
assert conflict["channel"] == "unknown"
assert conflict["reason_code"] == "conflicting_duplicate_tags"

valid = safe_classification_from_url(
    "https://demo.example/landing"
    "?utm_source=GOOGLE&utm_medium=ppc"
)
assert valid["channel"] == "paid_search"

empty_tags = safe_classification_from_url(
    "https://demo.example/landing?utm_source=&utm_medium="
)
assert empty_tags["channel"] == "unknown"
assert empty_tags["reason_code"] == "invalid_placeholder"
~~~

**Trường hợp bất đồng giữa UTM và click ID:** Nếu URL có **utm_source=facebook&utm_medium=paid_social&gclid=...**, policy demo sẽ đọc UTM hợp lệ trước. Nhưng đây là **mâu thuẫn tín hiệu cần giám sát** và có thể phải quarantine hoặc ưu tiên nguồn xác thực theo policy khác, không tự dùng ví dụ này làm quy tắc vĩnh viễn.

### 9.3. URL decoding, Unicode và ký tự lạ

Các điểm kiểm tra bổ sung cho production:

- **Percent encoding bị lỗi**, ký tự thay thế U+FFFD ⇒ gắn invalid encoding, không normalize một cách im lặng.
- **Casefold** cho source/medium phù hợp; campaign IDs có thể case-sensitive.
- **Unicode NFC** không giải quyết tất cả confusables/homograph; cần whitelist nếu source giá trị quản trị.
- **Space/tab/control characters** trong tags nên có giới hạn; cách xử lý lỗi phải được kiểm toán.
- **Duplicate UTM keys** ngay cả khi khác chữ hoa key.
- **Query string quá dài/field count quá lớn** cần giới hạn để tránh lỗi/abuse.
- **Consent và data minimization**: không thu thêm token/PII chỉ để tăng channel coverage.

## 10. Hàng đợi Unknown: phân loại lý do và review theo bằng chứng

### 10.1. Dựng review queue từ kết quả đã phân loại

~~~python
review = (
    df.loc[
        df["channel"].isin(["unknown", "paid_unclassified"]),
        [
            "session_id", "utm_source_raw", "utm_medium_raw",
            "source_normalized", "medium_normalized",
            "referrer_host", "click_id_type",
            "reason_code", "channel", "converted",
        ],
    ]
    .copy()
)

assert len(review) == 7
assert review["channel"].value_counts().to_dict() == {
    "unknown": 6,
    "paid_unclassified": 1,
}

reason_queue = (
    review.groupby(["channel", "reason_code"], dropna=False)
    .agg(
        sessions=("session_id", "nunique"),
        converted_sessions=("converted", "sum"),
    )
    .reset_index()
    .sort_values(
        ["sessions", "converted_sessions"],
        ascending=[False, False],
    )
)
print(reason_queue.to_string(index=False))
~~~

**Không đưa click-ID token vào review queue**. Ở đây chỉ có **loại click ID**. Nếu cần join với ads platform, token có thể phải được xử lý trong luồng bảo mật riêng, có quyền và thời hạn dữ liệu đúng chính sách.

### 10.2. Tách ba loại xử lý thay vì một lệnh fill Unknown

**Loại A — Sửa UTM generator/tagging**

- S07, S23: source đã rõ nhưng medium thiếu ⇒ sửa quy ước **required fields** cho campaign links.
- S21: “(not set)” được copy như raw tag ⇒ sửa exporter/template.
- S29: “boosted” không có mapping được phê duyệt ⇒ làm rõ paid social hay tên riêng khác, rồi tạo approved alias/rule nếu có bằng chứng.

**Loại B — Enrichment và registry**

- S24 mystery/cpc: tra campaign owner, ad account, click metadata hoặc provenance được phép; nếu xác nhận là một source cụ thể, ghi mapping có hiệu lực. Nếu không đủ evidence, **giữ Unknown**.
- S26 gclid-only: join ads metadata đã xác thực để biết campaign/network, hoặc giữ **Paid Unclassified**.
- S18, S19: referrer heuristic đã gắn được channel, nhưng **confidence thấp**; báo provenance riêng nếu dashboard cần độ chặt.

**Loại C — Instrumentation/sessionization**

- S27 self-referral: kiểm tra cross-domain measurement, payment/SSO redirect, self-referrer exclusion, session_id continuity.
- S20 direct candidate: không có tín hiệu; kiểm tra tỷ lệ tăng theo browser/consent/app version trước khi coi đây là thay đổi direct traffic thực.

### 10.3. Điều kiện phê duyệt một mapping mới

Để đổi một tuple Unknown thành channel, nên có:

1. **Bằng chứng**: link generator owner, campaign registry, ads account/campaign metadata hoặc tài liệu partner.
2. **Exact match/constraint**: không dùng alias quá rộng khiến source lạ bị hút vào một nhãn.
3. **Thời điểm áp dụng**: valid_from/to, tránh đổi lịch sử trước khi campaign tồn tại.
4. **Rule priority/overlap test**: không chồng rule khác.
5. **Ảnh hưởng dự kiến**: sessions, conversions, revenue và cost attribution trước/sau.
6. **Approval**: người phụ trách taxonomy và marketing source owner.
7. **Audit trail**: taxonomy_version mới, changelog, test case và rollback.

**Không phê duyệt chỉ vì conversion của nguồn Unknown có vẻ cao.** Outcome không phải bằng chứng source là paid/organic.

### 10.4. Ưu tiên bằng rủi ro quyết định, không chỉ số Unknown

Một đội có thể đặt một **review priority score** như:

\[
\mathrm{Priority}
=w_1(\text{sessions affected})
+w_2(\text{converted sessions affected})
+w_3(\text{cost/revenue exposure})
+w_4(\text{freshness risk}).
\]

Đây chỉ là **khung quản lý công việc**, các trọng số \(w_i\) phải được định nghĩa, chuẩn hóa thang và **không dùng làm xác suất nguồn**. Một Unknown có ít sessions nhưng spend rất lớn có thể cần được điều tra trước Unknown nhiều sessions nhưng không ảnh hưởng quyết định nào.

Ví dụ từ fixture: S24 là **một Unknown có conversion**, nên cần ưu tiên xác minh provenance của nguồn mystery; không được tự gán S24 vào kênh có CVR cao để cải thiện báo cáo.

## 11. Giám sát thay đổi taxonomy và chuỗi thời gian

### 11.1. Chỉ số vận hành đo chất lượng UTM

| Chỉ số | Công thức/ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **Raw tagging coverage** | Sessions có raw UTM / all eligible sessions | Cao không đồng nghĩa tag đúng |
| **Tag validation rate** | Sessions raw UTM hợp lệ / raw-tagged sessions | Cần phát hiện duplicate/conflict |
| **Channel classification coverage** | Sessions không Unknown / all sessions | Không tự ép Unknown để tăng |
| **Unknown source share** | Sessions có source missing/unapproved / all sessions | Có thể channel vẫn known theo medium-only |
| **Unknown channel share** | Sessions channel Unknown / all sessions | Không bằng source missing share |
| **Direct candidate share** | Sessions không còn tín hiệu entry / all sessions | Tăng đột ngột có thể do mất referrer/UTM |
| **Click-ID-only rate** | Sessions có click ID, không UTM / all sessions | Cần join network/campaign an toàn |
| **Self-referral rate** | Sessions referrer internal / all sessions | Kiểm tra cross-domain/sessionization |
| **Cost-match coverage** | Spend/click matched theo định nghĩa / total eligible spend/click | Không suy từ tỷ lệ session đơn lẻ |
| **Rule conflict count** | Entries match nhiều rule cùng priority hoặc duplicate UTM conflict | Phải quarantine thay vì random |

### 11.2. Chất lượng theo phân khúc kỹ thuật

Unknown share nên cắt theo:

- **Ngày/giờ, marketing launch, campaign owner**.
- **Device/app version/browser**, consent state hợp lệ.
- **Landing URL path, redirect chain** đã sanitize.
- **Country/region** nếu phù hợp chính sách riêng tư và có cỡ mẫu.
- **UTM source raw/normalized, medium raw/normalized**.
- **Rule version và collection schema version**.

Tuy nhiên, ô nhỏ cần **minimum cell size/suppression** để tránh lộ dữ liệu cá nhân. Hãy ưu tiên **counts và trend**, không dùng những bảng có n=1 để khẳng định lỗi chỉ ở một người dùng.

### 11.3. Taxonomy change không phải tăng trưởng channel

Giả sử một tuần Unknown 1.000 sessions, tuần sau đổi registry alias để ánh xạ 400 phiên lịch sử sang Paid Social. Khi tái tính:

- Unknown lịch sử giảm 400.
- Paid Social lịch sử tăng 400.
- **Tổng sessions/conversions thực tế không đổi**.
- Chênh trong báo cáo là **classification change**, không phải Paid Social tăng trưởng thực.

Vì vậy cần có **snapshot/version of classification**. Hai lựa chọn:

1. **As-reported history:** giữ nhãn theo taxonomy version đã phát hành khi báo.
2. **Restated history:** tái phân loại toàn bộ lịch sử với version mới và công bố rõ restatement.

Nếu dashboard cho phép chọn version, người dùng phải thấy **đây là phiên bản kết quả**, không phải thêm conversion mới. Không âm thầm patch bảng cũ rồi bỏ dấu vết.

### 11.4. Quy tắc Unknown reason là một taxonomy khác

Unknown channel có thể được chia thành các reason_code **không chồng nhau**. Ví dụ:

- invalid_placeholder.
- missing_medium.
- incomplete_utm.
- missing_source.
- unmapped_source.
- unapproved_medium.
- incompatible_source_medium.
- conflicting_duplicate_tags.
- unverified_clickid_type.
- self_referral.
- invalid_url_encoding.

Reason code cần **thứ tự ưu tiên nhất quán** khi một entry có nhiều lỗi; có thể lưu nhiều quality flags kèm một **primary_reason** để tổng hợp không double-count. Không chỉ group by Unknown rồi mất thông tin nguyên nhân.

## 12. Thực hành R: dựng lại 30 phiên và chuẩn hóa alias

Phần R dưới dùng **base R**, có thể chạy độc lập với Python. Tất cả raw strings đã được parser trích thành trường **utm_source_raw**, **utm_medium_raw**, **referrer_host** trong fixture; R code không giả vờ là trình URL parser production. Các ký tự trong ví dụ là ASCII. Đối với Unicode phức tạp, production cần áp dụng cùng chuẩn **NFC** bằng thư viện Unicode/ICU được duyệt để tránh Python/R khác nhau.

### 12.1. Dữ liệu và khóa duy nhất

~~~r
source_raw <- c(
  "google", " Google ", "GOOGLE", "bing", "google",
  "bing", "google", "Facebook", "IG", "Instagram",
  "facebook", "tiktok", "NEWSLETTER", "CRM", NA_character_,
  "partner_a", "blog_xyz", NA_character_, NA_character_,
  NA_character_, "(not set)", "ig", "google", "mystery",
  "google", NA_character_, NA_character_, "mailchimp",
  "fb", "facebook"
)

medium_raw <- c(
  "cpc", " CPC ", "ppc", "cpc", "organic",
  " Organic ", NA_character_, "paid_social", "paidsocial",
  "social", "social", "social", "email", "e-mail", "email",
  "referral", "referral", NA_character_, NA_character_,
  NA_character_, "(not set)", "cpc", NA_character_,
  "cpc", "cpc", NA_character_, NA_character_,
  "newsletter", "boosted", "paidsocial"
)

ref_host <- rep(NA_character_, 30)
ref_host[c(7, 19)] <- "www.google.com"
ref_host[18] <- "example.org"
ref_host[27] <- "app.example.com"

click_id_type <- rep(NA_character_, 30)
click_id_type[c(25, 26)] <- "gclid"

converted_ids <- c(1, 4, 5, 9, 13, 17, 20, 24, 28)
sessions <- data.frame(
  session_id = sprintf("S%02d", 1:30),
  utm_source_raw = source_raw,
  utm_medium_raw = medium_raw,
  referrer_host = ref_host,
  click_id_type = click_id_type,
  converted = as.integer(1:30 %in% converted_ids),
  stringsAsFactors = FALSE
)
sessions$landing_at_utc <- as.POSIXct(
  "2026-10-01 00:00:00", tz = "UTC"
) + (seq_len(nrow(sessions)) - 1L)*4*3600
sessions$taxonomy_version <- "DEMO-CHANNEL-v1"

stopifnot(
  length(source_raw) == 30L,
  length(medium_raw) == 30L,
  nrow(sessions) == 30L,
  !anyDuplicated(sessions$session_id),
  sum(sessions$converted) == 9L,
  all(sessions$landing_at_utc <
      as.POSIXct("2026-10-08 00:00:00", tz = "UTC"))
)
print(head(sessions, 7))
~~~

**Đối soát:** Các conversions ở S01, S04, S05, S09, S13, S17, S20, S24 và S28. Mỗi conversion là **cờ 0/1 theo session**, không phải số order hay số khách hàng.

### 12.2. Chuẩn hóa source/medium và flag raw UTM

~~~r
PLACEHOLDERS <- c(
  "", "(not set)", "not set", "(none)", "none",
  "null", "n/a", "undefined"
)
SOURCE_ALIAS <- c(fb = "facebook", ig = "instagram")
MEDIUM_ALIAS <- c(
  ppc = "cpc",
  paidsocial = "paid_social",
  "e-mail" = "email",
  newsletter = "email"
)

SEARCH_SOURCES <- c("google", "bing")
SOCIAL_SOURCES <- c("facebook", "instagram", "tiktok")
EMAIL_SOURCES <- c("newsletter", "crm", "mailchimp")
PARTNER_SOURCES <- c("partner_a", "blog_xyz")
APPROVED_SOURCES <- c(
  SEARCH_SOURCES, SOCIAL_SOURCES,
  EMAIL_SOURCES, PARTNER_SOURCES
)
APPROVED_MEDIA <- c(
  "cpc", "organic", "paid_social", "social",
  "email", "referral"
)

clean_value <- function(value) {
  if (length(value) == 0L || is.na(value)) {
    return(NA_character_)
  }
  cleaned <- tolower(trimws(as.character(value)))
  cleaned <- gsub("\\s+", " ", cleaned, perl = TRUE)
  if (cleaned %in% PLACEHOLDERS) {
    return(NA_character_)
  }
  cleaned
}

canonical_with_alias <- function(value, aliases) {
  cleaned <- clean_value(value)
  if (is.na(cleaned)) {
    return(NA_character_)
  }
  if (cleaned %in% names(aliases)) {
    return(unname(aliases[[cleaned]]))
  }
  cleaned
}

source_canonical <- function(value) {
  canonical_with_alias(value, SOURCE_ALIAS)
}
medium_canonical <- function(value) {
  canonical_with_alias(value, MEDIUM_ALIAS)
}
has_raw_value <- function(value) {
  !is.na(value) && nzchar(trimws(as.character(value)))
}

sessions$source_normalized <- vapply(
  sessions$utm_source_raw,
  source_canonical, character(1)
)
sessions$medium_normalized <- vapply(
  sessions$utm_medium_raw,
  medium_canonical, character(1)
)
sessions$has_raw_utm <- vapply(
  seq_len(nrow(sessions)),
  function(i) {
    has_raw_value(sessions$utm_source_raw[i]) ||
      has_raw_value(sessions$utm_medium_raw[i])
  }, logical(1)
)

stopifnot(
  sum(sessions$has_raw_utm) == 25L,
  sessions$source_normalized[2] == "google",
  sessions$medium_normalized[3] == "cpc",
  sessions$source_normalized[9] == "instagram",
  sessions$medium_normalized[14] == "email",
  is.na(sessions$source_normalized[21])
)
~~~

**Bẫy:** S21 có raw **(not set)** nên **has_raw_utm=TRUE** trong khi normalized source/medium là NA. Không suy tất cả normalized NA đều là **Direct**, vì raw placeholder cung cấp chứng cứ lỗi tagging.

### 12.3. Domain matching đơn giản cho host đã parse

~~~r
domain_is <- function(host, domain) {
  if (is.na(host)) {
    return(FALSE)
  }
  identical(host, domain) ||
    endsWith(host, paste0(".", domain))
}

ref_kind <- function(host_raw) {
  host <- clean_value(host_raw)
  if (is.na(host)) {
    return("none")
  }
  if (domain_is(host, "app.example.com")) {
    return("self")
  }
  if (any(vapply(
    c("google.com", "bing.com"),
    function(x) domain_is(host, x), logical(1)
  ))) {
    return("search")
  }
  if (any(vapply(
    c("facebook.com", "instagram.com", "tiktok.com"),
    function(x) domain_is(host, x), logical(1)
  ))) {
    return("social")
  }
  "external"
}

stopifnot(
  ref_kind("www.google.com") == "search",
  ref_kind("example.org") == "external",
  ref_kind("app.example.com") == "self",
  !domain_is("evilgoogle.com", "google.com")
)
~~~

Đây chỉ là rule **exact/suffix** dành cho domain fixture, không thay public suffix/IDNA/redirect handling trong production.

## 13. Thực hành R: classifier có evidence và reason

### 13.1. Rule ưu tiên giống Python

~~~r
classify_one <- function(src_raw, med_raw, ref_raw, click_raw) {
  s <- source_canonical(src_raw)
  m <- medium_canonical(med_raw)
  h <- clean_value(ref_raw)
  k <- clean_value(click_raw)
  tagged <- has_raw_value(src_raw) || has_raw_value(med_raw)

  finish <- function(
    channel, reason, evidence,
    source_out = s, medium_out = m
  ) {
    data.frame(
      channel = channel,
      reason_code = reason,
      evidence = evidence,
      source_for_reporting = source_out,
      medium_for_reporting = medium_out,
      stringsAsFactors = FALSE
    )
  }

  # 1. Explicit UTM first.
  if (tagged) {
    if (identical(m, "email") &&
        (is.na(s) || s %in% EMAIL_SOURCES)) {
      if (is.na(s)) {
        return(finish(
          "email", "missing_email_source_allowed",
          "utm_medium_only"
        ))
      }
      return(finish(
        "email", "approved_source_medium", "utm_rule"
      ))
    }

    if (s %in% SEARCH_SOURCES && identical(m, "cpc")) {
      return(finish(
        "paid_search", "approved_source_medium", "utm_rule"
      ))
    }
    if (s %in% SEARCH_SOURCES && identical(m, "organic")) {
      return(finish(
        "organic_search", "approved_source_medium", "utm_rule"
      ))
    }
    if (s %in% SOCIAL_SOURCES &&
        m %in% c("paid_social", "cpc")) {
      return(finish(
        "paid_social", "approved_source_medium", "utm_rule"
      ))
    }
    if (s %in% SOCIAL_SOURCES && identical(m, "social")) {
      return(finish(
        "organic_social", "approved_source_medium", "utm_rule"
      ))
    }
    if (s %in% PARTNER_SOURCES && identical(m, "referral")) {
      return(finish(
        "referral", "approved_source_medium", "utm_rule"
      ))
    }

    if (is.na(s) && is.na(m)) {
      return(finish(
        "unknown", "invalid_placeholder", "bad_utm"
      ))
    }
    if (is.na(m)) {
      reason <- if (!is.na(h)) {
        "incomplete_utm"
      } else {
        "missing_medium"
      }
      return(finish("unknown", reason, "bad_utm"))
    }
    if (is.na(s)) {
      return(finish(
        "unknown", "missing_source", "bad_utm"
      ))
    }
    if (!(s %in% APPROVED_SOURCES)) {
      return(finish(
        "unknown", "unmapped_source", "bad_utm"
      ))
    }
    if (!(m %in% APPROVED_MEDIA)) {
      return(finish(
        "unknown", "unapproved_medium", "bad_utm"
      ))
    }
    return(finish(
      "unknown", "incompatible_source_medium", "bad_utm"
    ))
  }

  # 2. Click ID without UTM.
  if (identical(k, "gclid")) {
    return(finish(
      "paid_unclassified", "clickid_network_unknown",
      "clickid_inferred", "google", "paid_unknown"
    ))
  }
  if (!is.na(k)) {
    return(finish(
      "unknown", "unverified_clickid_type",
      "clickid_unverified"
    ))
  }

  # 3. Referrer without UTM/click ID.
  kind <- ref_kind(h)
  if (identical(kind, "self")) {
    return(finish(
      "unknown", "self_referral", "internal_referrer",
      h
    ))
  }
  if (identical(kind, "search")) {
    search_source <- if (
      domain_is(h, "google.com")
    ) "google" else "bing"
    return(finish(
      "organic_search", "search_referrer_heuristic",
      "referrer_inferred", search_source
    ))
  }
  if (identical(kind, "social")) {
    return(finish(
      "organic_social", "social_referrer_heuristic",
      "referrer_inferred", h
    ))
  }
  if (identical(kind, "external")) {
    return(finish(
      "referral", "external_referrer_heuristic",
      "referrer_inferred", h
    ))
  }

  # 4. No signals: Direct candidate (không phải ground truth).
  finish("direct", "direct_candidate", "no_entry_signal")
}

classified_rows <- lapply(
  seq_len(nrow(sessions)),
  function(i) classify_one(
    sessions$utm_source_raw[i],
    sessions$utm_medium_raw[i],
    sessions$referrer_host[i],
    sessions$click_id_type[i]
  )
)
classified <- do.call(rbind, classified_rows)
rownames(classified) <- NULL
sessions <- cbind(sessions, classified)
print(sessions[, c(
  "session_id", "channel", "reason_code", "evidence"
)])
~~~

### 13.2. Test đầy đủ 30 phiên

~~~r
expected_channel <- c(
  "paid_search", "paid_search", "paid_search",
  "paid_search", "organic_search", "organic_search",
  "unknown", "paid_social", "paid_social",
  "organic_social", "organic_social", "organic_social",
  "email", "email", "email", "referral", "referral",
  "referral", "organic_search", "direct", "unknown",
  "paid_social", "unknown", "unknown",
  "paid_search", "paid_unclassified", "unknown",
  "email", "unknown", "paid_social"
)

stopifnot(
  length(expected_channel) == 30L,
  identical(as.character(sessions$channel), expected_channel),
  sessions$reason_code[7] == "incomplete_utm",
  sessions$reason_code[21] == "invalid_placeholder",
  sessions$reason_code[23] == "missing_medium",
  sessions$reason_code[24] == "unmapped_source",
  sessions$reason_code[26] == "clickid_network_unknown",
  sessions$reason_code[27] == "self_referral",
  sessions$reason_code[29] == "unapproved_medium",
  sessions$evidence[15] == "utm_medium_only",
  sessions$evidence[25] == "utm_rule"
)
~~~

**Giải thích:** Ở S26 chỉ có gclid ⇒ Paid Unclassified, không tự Paid Search. Ở S07 có source google thiếu medium, referrer google cũng không override UTM không đủ. Ở S21 placeholder khác missing thuần. Ở S29 medium boosted chưa được duyệt, dù source fb alias được duyệt.

### 13.3. Channel summary và chất lượng đo lường

~~~r
channels <- sort(unique(sessions$channel))

summarize_channel <- function(channel) {
  part <- sessions[sessions$channel == channel, ]
  data.frame(
    channel = channel,
    sessions = nrow(part),
    conversions = sum(part$converted),
    session_cvr = mean(part$converted),
    stringsAsFactors = FALSE
  )
}

channel_report <- do.call(
  rbind, lapply(channels, summarize_channel)
)
rownames(channel_report) <- NULL
print(channel_report)

expected_n <- c(
  direct = 1L,
  email = 4L,
  organic_search = 3L,
  organic_social = 3L,
  paid_search = 5L,
  paid_social = 4L,
  paid_unclassified = 1L,
  referral = 3L,
  unknown = 6L
)
expected_conv <- c(
  direct = 1L,
  email = 2L,
  organic_search = 1L,
  organic_social = 0L,
  paid_search = 2L,
  paid_social = 1L,
  paid_unclassified = 0L,
  referral = 1L,
  unknown = 1L
)

for (i in seq_len(nrow(channel_report))) {
  channel <- channel_report$channel[i]
  stopifnot(
    channel_report$sessions[i] == expected_n[[channel]],
    channel_report$conversions[i] == expected_conv[[channel]]
  )
}
stopifnot(
  sum(channel_report$sessions) == 30L,
  sum(channel_report$conversions) == 9L,
  sum(sessions$channel == "unknown") == 6L
)

raw_tagged <- sum(sessions$has_raw_utm)
resolved_from_utm <- sum(
  sessions$evidence %in% c("utm_rule", "utm_medium_only")
)
known <- sessions[sessions$channel != "unknown", ]
unknown <- sessions[sessions$channel == "unknown", ]

stopifnot(
  raw_tagged == 25L,
  resolved_from_utm == 20L,
  nrow(known) == 24L,
  nrow(unknown) == 6L,
  sum(known$converted) == 8L,
  sum(unknown$converted) == 1L,
  abs(mean(sessions$converted) - 9/30) < 1e-12,
  abs(mean(known$converted) - 8/24) < 1e-12
)

print(c(
  raw_tag_coverage = raw_tagged / nrow(sessions),
  resolved_among_tagged = resolved_from_utm/raw_tagged,
  known_channel_coverage = nrow(known)/nrow(sessions),
  unknown_channel_share = nrow(unknown)/nrow(sessions),
  overall_session_cvr = mean(sessions$converted),
  known_only_session_cvr = mean(known$converted)
))
~~~

### 13.4. Tạo Unknown review queue

~~~r
review <- sessions[
  sessions$channel %in% c("unknown", "paid_unclassified"),
  c(
    "session_id", "utm_source_raw", "utm_medium_raw",
    "referrer_host", "click_id_type",
    "channel", "reason_code", "converted"
  )
]
stopifnot(nrow(review) == 7L)

reason_counts <- aggregate(
  rep(1L, nrow(review)),
  by = list(
    channel = review$channel,
    reason = review$reason_code
  ),
  FUN = sum
)
names(reason_counts)[3] <- "sessions"
print(reason_counts)
~~~

**Lưu ý R:** Biến **utm_source_raw** có thể là NA thực hoặc placeholder; **click_id_type** chỉ lưu loại token, không lưu giá trị. Trong production, việc đọc raw URLs và xử lý Unicode/IDNA phải dựa trên parser đã kiểm toán, không tự thay bằng split đơn giản.

## 14. Mẫu SQL báo cáo từ bảng session đã chuẩn hóa

SQL nên đọc từ một bảng **classified landing sessions** đã chuẩn hóa có **một dòng/session**, thay vì để mỗi dashboard tự viết CASE và danh sách alias khác nhau.

Ví dụ logical schema:

| Cột | Grain/ý nghĩa |
| --- | --- |
| **session_id** | Khóa duy nhất của một entry session |
| **landing_at_utc** | Mốc entry session |
| **utm_source_raw, utm_medium_raw** | Raw tags có kiểm soát quyền truy cập |
| **source_normalized, medium_normalized** | Raw sau normalization/alias |
| **channel_id, reason_code, evidence** | Kết quả classification |
| **taxonomy_version** | Phiên bản đã dùng |
| **converted_in_session** | Cờ 0/1 do pipeline conversion tạo riêng |

### 14.1. Kiểm tra uniqueness trước bất kỳ GROUP BY nào

~~~sql
-- Bảng classified_sessions có đúng 1 record/session/version?
SELECT
    taxonomy_version,
    session_id,
    COUNT(*) AS records_per_session
FROM classified_sessions
GROUP BY taxonomy_version, session_id
HAVING COUNT(*) > 1;
~~~

**Kỳ vọng:** Không có hàng nào với **records_per_session > 1** ở lớp serving table. Nếu có, phải điều tra snapshot/version/double-ingestion; không dùng một SUM conversion trên bảng duplicated rồi chỉ COUNT DISTINCT session để “chữa một nửa” lỗi.

### 14.2. Report kênh với mẫu số đúng

~~~sql
-- Giả định input đã unique theo session_id và taxonomy_version.
SELECT
    channel_id,
    COUNT(*) AS sessions,
    SUM(CASE
        WHEN converted_in_session = 1 THEN 1
        ELSE 0
    END) AS converted_sessions,
    1.0 * SUM(CASE
        WHEN converted_in_session = 1 THEN 1
        ELSE 0
    END) / NULLIF(COUNT(*), 0) AS session_cvr
FROM classified_sessions
WHERE taxonomy_version = 'DEMO-CHANNEL-v1'
  AND landing_at_utc >=
      TIMESTAMP '2026-10-01 00:00:00'
  AND landing_at_utc <
      TIMESTAMP '2026-10-08 00:00:00'
GROUP BY channel_id
ORDER BY sessions DESC, channel_id;
~~~

**Kỳ vọng fixture:** tổng sessions **30**, converted sessions **9**, Unknown **6** và Paid Unclassified **1**. Mỗi channel nêu rõ n; không chỉ dashboard phần trăm.

### 14.3. Audit Unknown theo source/medium và reason

~~~sql
SELECT
    reason_code,
    source_normalized,
    medium_normalized,
    COUNT(*) AS sessions,
    SUM(CASE
        WHEN converted_in_session = 1 THEN 1
        ELSE 0
    END) AS converted_sessions
FROM classified_sessions
WHERE taxonomy_version = 'DEMO-CHANNEL-v1'
  AND channel_id = 'unknown'
  AND landing_at_utc >=
      TIMESTAMP '2026-10-01 00:00:00'
  AND landing_at_utc <
      TIMESTAMP '2026-10-08 00:00:00'
GROUP BY reason_code, source_normalized, medium_normalized
ORDER BY sessions DESC, converted_sessions DESC;
~~~

**Không đưa raw full URLs, click IDs hoặc user-level PII vào bảng audit chia sẻ rộng.** Nếu cần drill-down để debug, có thể dùng bảng quyền truy cập hạn chế, aggregation/suppression theo chính sách.

### 14.4. Tránh nở dòng khi join conversion events

Nếu cùng một session có **hai conversion events hợp lệ**, JOIN raw session với raw conversion rồi SUM sẽ tạo hai hàng, làm tăng sessions hoặc conversions ngoài ý muốn.

~~~sql
WITH converted_by_session AS (
    SELECT
        session_id,
        MAX(CASE
            WHEN event_name = 'qualified_conversion' THEN 1
            ELSE 0
        END) AS converted_in_session
    FROM event_log
    WHERE event_at_utc >= TIMESTAMP '2026-10-01 00:00:00'
      AND event_at_utc <  TIMESTAMP '2026-10-08 00:00:00'
    GROUP BY session_id
)
SELECT
    s.channel_id,
    COUNT(*) AS sessions,
    SUM(COALESCE(c.converted_in_session, 0)) AS converted_sessions
FROM classified_sessions AS s
LEFT JOIN converted_by_session AS c
  ON s.session_id = c.session_id
WHERE s.taxonomy_version = 'DEMO-CHANNEL-v1'
  AND s.landing_at_utc >=
      TIMESTAMP '2026-10-01 00:00:00'
  AND s.landing_at_utc <
      TIMESTAMP '2026-10-08 00:00:00'
GROUP BY s.channel_id;
~~~

**Lưu ý:** Ở môi trường thật, cần ràng buộc **conversion thuộc cùng session và cửa sổ eligibility**. SQL trên minh họa aggregate trước JOIN, không phải khuôn mẫu thời gian đầy đủ cho attribution khác ngày; điều kiện conversion session interval có thể cần join dựa vào session start/end và server source of truth.

### 14.5. CASE ở mỗi dashboard là rủi ro governance

Nếu dashboard A viết **WHEN utm_medium='cpc' THEN 'paid_search'**, nó gán S22 **Instagram/cpc** nhầm thành Paid Search. Dashboard B lại dùng **WHEN utm_source IN social AND medium=cpc THEN paid_social** và tạo kết quả khác.

Nên có:

- **Một lớp mapping versioned** dùng chung.
- **Unit tests** theo UTM tuple, click ID, referrer và conflict.
- **Single source of truth** cho canonical source/medium và channel.
- **Một dashboard QA** hiển thị Unknown reasons và tag issues.
- **Changelog/reconciliation** khi mapping thay đổi.

## 15. Backfill và version: một mapping được sửa có thể đổi KPI lịch sử

### 15.1. Giả sử medium “boosted” được xác thực

Trong fixture **v1**, S29 có:

~~~text
utm_source_raw = fb
utm_medium_raw = boosted
source_normalized = facebook
medium_normalized = boosted
channel = unknown
reason = unapproved_medium
~~~

Giả sử **sau review** bộ phận phụ trách xác nhận rằng **boosted** chỉ trong tập link Facebook của tổ chức và kỳ phù hợp có nghĩa là **paid_social**. Có thể thêm rule **v2** có constraint:

~~~text
WHEN source_canonical = facebook
 AND medium_clean = boosted
 AND valid_from <= landing_at < valid_to
THEN medium_canonical = paid_social
     channel = paid_social
~~~

Đây là **kịch bản thử nghiệm thay đổi classification**, không khẳng định sự thật về S29. Không nên thêm alias boosted→paid_social ở mọi source vô điều kiện; cùng medium raw có thể được người khác sử dụng với nghĩa khác.

### 15.2. Reconciliation của một rule change giả định

Nếu **chỉ S29** dịch từ unknown sang paid_social, còn mọi session/conversion giữ nguyên:

| Metric | Taxonomy v1 | Taxonomy v2 giả định |
| --- | ---: | ---: |
| **paid_social sessions** | **4** | **5** |
| **paid_social conversions** | **1** | **1** |
| **paid_social session CVR** | **1/4=25,00%** | **1/5=20,00%** |
| **unknown sessions** | **6** | **5** |
| **unknown conversions** | **1** | **1** |
| **unknown session share** | **6/30=20,00%** | **5/30≈16,67%** |
| **overall sessions** | **30** | **30** |
| **overall conversions** | **9** | **9** |

**Không được kết luận Paid Social CVR giảm vì campaign xấu đi.** Cả tập visits/conversions giữ nguyên; chỉ có **một phiên không chuyển đổi** được chuyển nhãn nhờ taxonomy mới. Chênh là **measurement restatement**, không phải performance change.

### 15.3. Cần gì để quản trị migration?

Một migration checklist:

1. Owner xác nhận nghĩa source/medium và **ngày hiệu lực**.
2. Đối soát conversion/cost exposure bị ảnh hưởng.
3. Kiểm tra **không overlap** với rule hiện hành.
4. Chạy **golden tests**: S01–S30 đúng như v1; phiên bị đổi ở v2 có expected new label.
5. Sinh **comparison report** v1 vs v2 với counts và revenue/cost deltas.
6. Phê duyệt và publish taxonomy version mới, không update silent.
7. Quyết định hiển thị **as-reported** hay **restated history**, có chú thích gãy báo cáo.
8. Ghi rule owner, timestamp, confidence, rollback/version.

**Không cố biến Unknown về 0% bằng rule chung** vì điều đó phá hủy khả năng nhận ra mất tín hiệu nguồn trong tương lai.

## 16. Kế hoạch triển khai chuẩn hóa UTM trong tổ chức

### 16.1. Phase 1 — Audit hiện trạng

Thực hiện trên một kỳ **đủ trưởng thành** và thống nhất timezone:

- Số sessions, conversions và Unknown share ở cả source và channel.
- Top raw source/medium tuples có traffic và conversions lớn nhất.
- Số tags không chuẩn case/space, placeholder, missing medium, duplicate keys.
- Tỷ lệ click IDs không match campaign/network, self-referrals, missing referrer theo device/app version.
- Chi phí và outcome match coverage (nếu có dữ liệu và quyền phù hợp).
- Chất lượng event time, sessionization, consent và user identity.

Đầu ra: **baseline quality report** chứ chưa đổi taxonomy ngay.

### 16.2. Phase 2 — Định nghĩa channel taxonomy và UTM generator

Một **UTM link generator** nên:

1. Bắt buộc lựa chọn **source** từ registry (hoặc chọn “new source — requires approval”).
2. Bắt buộc lựa chọn **medium** tương thích với source và channel.
3. Tạo **campaign_id/campaign_name** theo convention có version, bảo toàn case nếu cần.
4. Ghi ai tạo link, campaign owner, approved_at/valid_from.
5. Tự động kiểm tra URL encode, duplicate keys, empty placeholders.
6. Chặn chèn **email, phone, tên người hoặc secrets** vào UTM.
7. Kiểm tra chuỗi redirect cuối cùng còn tags đúng không.
8. Có kịch bản link email/paid search/paid social/partner riêng.

**Không dựa vào nhân viên gõ tự do “Google”, “goog”, “GOOGle”** nếu công cụ có thể cung cấp lựa chọn canonical. Normalization khắc phục dữ liệu cũ; **governance ở lúc tạo link** giảm lỗi từ nguồn.

### 16.3. Phase 3 — Event capture và QA tự động

Một bộ kiểm tra acceptance có thể gồm:

| Test | Input | Kỳ vọng |
| --- | --- | --- |
| **Case/space** | Google / CPC có space | google/cpc → paid_search |
| **Alias** | IG / paidsocial | instagram/paid_social → paid_social |
| **Organic source** | google/organic | organic_search |
| **Medium thiếu** | google / blank | unknown_missing_medium |
| **Placeholder** | (not set)/(not set) | unknown_invalid_placeholder |
| **Click ID only** | gclid, không UTM | paid_unclassified |
| **Referrer external** | example.org, không UTM | referral_inferred |
| **Self referrer** | app.example.com | unknown_self_referral |
| **No entry signal** | Không UTM/click/referrer | direct_candidate |
| **Duplicate conflicting keys** | google và facebook cùng utm_source | unknown_conflicting_tags |
| **Paid social via CPC** | ig/cpc | paid_social, không paid_search |
| **Unknown paid source** | mystery/cpc | unknown_unmapped_source |

Một test suite phải chạy mỗi khi **taxonomy rules, parser, redirect system, sessionization hoặc SDK** đổi. Ngoài unit test, cần **end-to-end link QA** trên thực tế và xem event collector có giữ nguồn ban đầu hay không.

### 16.4. Phase 4 — Phát hành và theo dõi liên tục

- Hàng ngày: Unknown share, direct candidate share, duplicate/conflict tags, self-referrals.
- Hàng tuần: top unknown tuples, alias đề xuất, owners/action items.
- Khi campaign launch: test từng landing link và attribution callback.
- Khi release app/web: kiểm tra SDK/cross-domain và tag persistence.
- Hàng tháng: reconciliation ad-platform spend ↔ traffic, taxonomy drift và customer conversion quality.

Đặt **threshold cảnh báo** theo baseline và volume, không lạm dụng một ngưỡng chung. Ví dụ Unknown tăng từ 2% lên 5% có thể quan trọng ở 1 triệu sessions; từ 20% xuống 15% vẫn chưa đủ nếu nhóm Unknown mang toàn bộ nguồn quảng cáo lớn.

### 16.5. Phân quyền và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Marketing Ops** | Generator, campaign conventions, nguồn mới và owner |
| **Analytics/BI** | Taxonomy, metric contract, mappings, QA và impact assessment |
| **Data Engineering** | Pipeline, schema, event-time, snapshot/versioning và alerts |
| **Product/Engineering** | Redirect/SDK, landing capture, cross-domain, consent |
| **Privacy/Security** | Data minimization, click IDs, raw URL retention, quyền truy cập |
| **Finance/Growth** | Spend/cost conventions, ROAS/CAC reconciliation, review KPI |

Nếu không xác định ai được thêm alias mới, “Unknown mapping” có thể trở thành nơi mỗi dashboard tự ra một quyết định riêng.

## 17. Sai lầm phổ biến và cách phát hiện

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| **utm_source=google → Paid Search** | Google có organic và paid; source không đủ | Dựa trên **source × medium** hoặc bằng chứng platform hợp lệ |
| **utm_medium=cpc → Paid Search** | Instagram/cpc có thể là Paid Social | Xét nguồn/campaign type |
| **Có gclid → chắc chắn Paid Search** | Google Ads có nhiều network/campaign type | **Paid Unclassified** tới khi xác thực network |
| **utm_medium=email, source thiếu → Direct** | Có medium xác định email | Email theo approved medium-only rule, source vẫn missing |
| **Không có UTM → Direct** | Có thể có referrer hoặc click ID | Dùng precedence, phân biệt no signal và other signals |
| **Có placeholder “(not set)” → Direct** | Có bằng chứng tagging lỗi | Unknown/invalid_placeholder |
| **Google source nhưng medium thiếu + google referrer → Organic Search** | Referrer không chứng minh tuple explicit | Unknown/incomplete_utm theo policy ví dụ |
| **Mọi host chưa biết → External Referral** | Có thể là own domain hoặc spoof | Domain registry, cross-domain/self-referral QA |
| **Raw source nhiều biến thể case → nhiều kênh** | Chỉ khác kiểu ghi | NFC, trim, casefold, approved aliases |
| **Fuzzy matching tự động đối với source lạ** | Có thể map tên công ty/kênh sai | Suggest only, cần owner approval |
| **Dùng UTM campaign name để suy paid/organic** | Campaign label chưa xác thực network | Chỉ dùng source×medium hoặc ads join hợp lệ |
| **Ghi đè raw source thành canonical không audit** | Mất dấu vết quality change | Giữ raw có bảo mật, normalized và rule_version |
| **Chỉ chọn value đầu tiên khi duplicate UTM** | Các parser có thể khác nhau, source conflict | Quarantine conflicting duplicates |
| **Giải mã URL hai lần** | %25/+ có thể biến nghĩa | Parse/decode theo standard một lần, test |
| **Lưu toàn URL và click ID để debug** | Có thể chứa PII/secrets và gây lộ token | Data minimization, chỉ lưu loại token khi đủ |
| **COALESCE Unknown thành Direct** | Giấu đo lường kém, thổi phồng Direct | Unknown có reason và xử lý nguồn lỗi |
| **Loại Unknown khỏi báo cáo performance** | Mẫu số bị lựa chọn theo khả năng nhận diện | Báo overall và known-only riêng, kèm coverage |
| **Biểu đồ conversion chỉ có %** | Direct 1/1 sẽ trông mạnh nhất | Ghi **n sessions, n conversions, CI/caveats** |
| **Mỗi dashboard tự viết CASE rules** | Rule sai và lệch version giữa đội | Một classified table/versioned taxonomy |
| **Tái gán lịch sử mà không công bố version** | Trông như channel tăng trưởng/giảm CVR thật | As-reported/restated + change log |
| **Dùng sessions như users** | Một user có thể có nhiều sessions | Giữ grain; aggregate theo user khi cần |
| **JOIN conversion events trước khi aggregate** | Một session hai events sẽ nhân dòng | 1 row/session, MAX converted flag trước JOIN |
| **Channel CVR = causal performance** | Traffic tự chọn và mix khác nhau | Causal design/experiment khi đo incrementality |
| **ROAS từ UTM khi chưa match spend** | Cost theo campaign khác source/channel | Cost reconciliation, đồng bộ currency/time/network |
| **Sửa mapping theo conversion outcome** | Tự kéo conversions vào channel mong muốn | Evidence về source/traffic, không dùng outcome để bịa nhãn |
| **Chỉ chú ý Unknown sessions, bỏ Unknown cost/revenue** | Tổn thất ít sessions có thể có giá trị lớn | Theo dõi coverage cả events/outcomes/cost hợp lệ |
| **Nhìn paid social CVR giảm sau taxonomy v2 là campaign xấu** | Chỉ đổi nhãn S29, conversion không đổi | Báo taxonomy impact reconciliation |

## 18. Mẫu báo cáo cho nhà quản lý

### 18.1. Bảng scorecard cần có cả coverage lẫn performance

| Chỉ số | Bộ số giả định | Diễn giải |
| --- | ---: | --- |
| **Eligible entry sessions** | **30** | Tập ban đầu tại session grain |
| **Sessions có raw UTM** | **25/30 = 83,33%** | Có tag không bảo đảm tag hợp lệ |
| **Sessions được phân loại bằng UTM rule** | **20/25 = 80,00%** | Resolution trên các phiên có raw UTM |
| **Known channel coverage** | **24/30 = 80,00%** | Không thuộc Unknown |
| **Unknown channel share** | **6/30 = 20,00%** | Cần phân tích reason |
| **Paid Unclassified** | **1/30 = 3,33%** | Có dấu hiệu paid, không biết loại network |
| **Direct candidate** | **1/30 = 3,33%** | Không tìm thấy tín hiệu entry, không chứng minh true direct |
| **Qualified conversions** | **9/30 = 30,00%** | Session-level CVR toàn cohort |
| **Known-only CVR** | **8/24 = 33,33%** | Chỉ để thấy ảnh hưởng selection nếu bỏ Unknown |

**Đừng công bố Known-only CVR mà không công bố Unknown share.** Ở dữ liệu thật, Unknown có thể tập trung ở app/browser nhất định, campaign lớn hoặc chuyển đổi cao, nên phần Known không nhất thiết đại diện cho toàn tập.

### 18.2. Đo source missing khác channel unknown

Trong fixture, những sessions có **utm_source_normalized missing** gồm S15, S18, S19, S20, S21, S26 và S27: **7/30**. Tuy nhiên:

- S15 vẫn được phân loại **Email** từ medium hợp lệ.
- S18 là **Referral** theo external referrer.
- S19 là **Organic Search** theo search referrer.
- S20 là **Direct candidate**.
- S26 là **Paid Unclassified** theo click-ID type.
- S21 và S27 vẫn **Unknown**.

Vì vậy:

\[
\boxed{
\mathrm{MissingNormalizedUTMSourceShare}=7/30
\neq \mathrm{UnknownChannelShare}=6/30.
}
\]

Hai cột **source quality** và **channel coverage** đo những vấn đề khác nhau. Một channel có thể biết dù raw source không có; ngược lại có raw source rõ (mystery) nhưng **chưa thể xác thực channel**.

### 18.3. Đoạn executive summary mẫu

> “Trong 30 landing sessions giả định tuần 01–07/10/2026, có 9 phiên đạt qualified conversion (30%). Có 25 phiên mang raw UTM, nhưng chỉ 20 phiên được phân loại hợp lệ theo UTM rules (80% số phiên có raw tags). Sau khi xét click ID và referrer, có 24 phiên có channel xác định, tương đương 80% coverage; 6 phiên (20%) vẫn Unknown. Phần Unknown gồm 2 phiên thiếu medium, 1 placeholder, 1 source chưa được registry công nhận, 1 self-referral và 1 medium chưa duyệt. Một phiên gclid-only được giữ ở Paid Unclassified thay vì suy Paid Search. Tỷ lệ known-only CVR 8/24=33,33% cao hơn overall 9/30=30% chỉ do thay mẫu số, không phải hiệu quả marketing tăng. Đề nghị sửa link generator cho medium thiếu, audit cross-domain, review nguồn mới theo evidence và version taxonomy trước khi đánh giá lại kênh.”

Một báo cáo hữu ích phải có **cỡ mẫu, source coverage, reason breakdown, giới hạn và hành động kiểm chứng**. Không chỉ đưa biểu đồ màu của chín channels với tỷ lệ chuyển đổi.

### 18.4. Khi nào không nên báo channel ranking?

Không xếp hạng kênh theo 30-session fixture như quyết định chuyển ngân sách vì:

- Direct có 100% conversion nhưng chỉ **n=1**.
- Email 50% với **n=4**.
- Các phiên **không được phân ngẫu nhiên** vào channel, intent và marketing mix khác nhau.
- Chưa có **spend, cost, new customer, revenue, margin hoặc lifetime value**.
- Unknown share **20%** và paid network unknown còn 1 phiên.
- Conversion theo entry session khác attribution đến người mua và incrementality.

Quyết định phân bổ ngân sách cần **dữ liệu đủ kỳ và số lượng**, metric contract, nguồn cost đúng, cùng thiết kế causal phù hợp. Bảng phân loại UTM là bước đo lường, không phải “bằng chứng kênh nào sinh lợi”.

## 19. Checklist trước khi phát hành taxonomy và báo cáo

### 19.1. Capture, raw và chuẩn hóa

- [ ] **Một hàng/session entry** có session_id, landing_at và source-of-truth?
- [ ] Raw source/medium được capture **trước redirect** với quyền riêng tư phù hợp?
- [ ] URL parser có giới hạn input, percent-decode một lần, xử lý duplicate keys?
- [ ] Source/medium có **trim, casefold, Unicode normalization**, placeholder policy?
- [ ] Campaign IDs được bảo toàn theo case policy riêng, không tự lower mọi field?
- [ ] Approved aliases có owner, valid_from/to, rationale, version?
- [ ] Raw UTM không bị overwrite; token click-ID/PII không đưa vào dashboard?

### 19.2. Ánh xạ kênh và Unknown

- [ ] Taxonomy có channel_id rõ và **mutually exclusive** tại grain đã định?
- [ ] Mapping dựa trên **source × medium**, không chỉ một trường?
- [ ] Có **precedence** explicit UTM, incomplete UTM, click ID, referrer, direct candidate?
- [ ] Click ID gclid-only **không tự bằng Paid Search**?
- [ ] Email medium-only có approved exception và source_unknown rõ ràng?
- [ ] Internal/self-referrer không tự thành External Referral hoặc Direct?
- [ ] Unknown có **primary reason_code**, chất lượng/source registry status riêng?
- [ ] Có trạng thái **paid_unclassified** hoặc nhóm phù hợp cho paid platform chưa rõ network?
- [ ] Không có rule conflict cùng priority, không tự ánh xạ fuzzy alias chưa duyệt?
- [ ] **30-session fixture** vẫn ra 6 Unknown, 1 Paid Unclassified và 9 conversions?

### 19.3. QA số và KPI

- [ ] Counts by channel cộng bằng **all eligible sessions**?
- [ ] Conversions by channel cộng bằng overall converted sessions?
- [ ] Raw-tag coverage, UTM resolution và Known channel coverage có **mẫu số khác nhau** rõ?
- [ ] Số sessions với missing normalized source không bị đồng nhất với Unknown channel?
- [ ] Không loại Unknown khỏi mẫu số rồi quảng bá CVR known-only như overall?
- [ ] Bảng join conversion/cost giữ đúng **session/campaign/attribution grain**?
- [ ] Có dashboard **Unknown reasons, self-referrals, click-ID-only, direct candidates** theo thời gian?
- [ ] Cửa sổ thời gian, timezone, consent, identity và campaign link generator đã thống nhất?
- [ ] Không diễn giải CVR mô tả thành causal lift/incrementality?

### 19.4. Quy trình release

- [ ] Mapping mới được phê duyệt bằng evidence, không dựa vào outcome?
- [ ] Có taxonomy_version, effectivity, owner, test suite và rollback?
- [ ] Có comparison v1/v2 để biết cái gì đổi do **classification**?
- [ ] Có quyết định as-reported hay restated history, ghi rõ dashboard?
- [ ] Có audit/monitoring các lỗi quay trở lại sau SDK/web release?
- [ ] Marketing, Analytics, Engineering, Finance và Privacy biết trách nhiệm?

## 20. Bài tập thực hành

**Bài A–E** dùng đúng fixture **30 sessions S01–S30, 9 qualified conversions** và taxonomy DEMO-CHANNEL-v1 ở mục 5. **Bài F–H** là các tình huống độc lập; không cộng số liệu phụ vào kết quả 30 phiên chính.

### Bài A — Chuẩn hóa source, medium và giữ raw

Với các cặp raw:

| Ví dụ | Source raw | Medium raw |
| --- | --- | --- |
| A1 | “ Google ” (có khoảng trắng) | “ CPC ” (có khoảng trắng) |
| A2 | GOOGLE | ppc |
| A3 | IG | paidsocial |
| A4 | CRM | e-mail |
| A5 | fb | boosted |
| A6 | (not set) | (not set) |

1. Chuẩn hóa source và medium cho A1–A6 theo approved aliases của bài.
2. Gán channel tương ứng nếu đủ evidence.
3. A5 có thể tự gán Paid Social vì “boosted” nghe giống quảng cáo không?
4. A6 có nên coi là Direct không?
5. Tại sao phải giữ cả raw value, canonical value và rule version?

### Bài B — Nhãn kênh cần phân biệt Unknown, Direct và Paid Unclassified

Gắn channel và reason cho những sessions:

1. **S07:** source google, medium thiếu, referrer www.google.com.
2. **S15:** medium email hợp lệ, source thiếu.
3. **S20:** không UTM, click ID hay referrer.
4. **S21:** UTM source/medium đều là literal placeholder.
5. **S23:** source google, medium thiếu, referrer cũng thiếu.
6. **S24:** source mystery, medium cpc.
7. **S25:** google/cpc, đồng thời có gclid.
8. **S26:** không UTM, chỉ có gclid.
9. **S27:** không UTM, chỉ có own-domain referrer.
10. **S29:** fb/boosted.

Chỉ rõ **ba trường hợp nào không được suy Paid Search dù có nhắc đến Google hoặc advertising**.

### Bài C — Tính coverage và conversion theo đúng mẫu số

Trong fixture có:

- 30 sessions tổng, 9 sessions chuyển đổi.
- 25 sessions có ít nhất một raw UTM value.
- 20 sessions được UTM rule giải quyết thành một channel.
- 6 sessions Unknown, trong đó 1 có conversion.
- 1 session Paid Unclassified.

1. Tính **raw UTM coverage**.
2. Tính **UTM resolution rate among tagged sessions**.
3. Tính **known channel coverage** và **Unknown share**.
4. Tính **overall session CVR**.
5. Tính **known-only session CVR** nếu loại 6 Unknown.
6. Vì sao hai tỷ lệ CVR khác nhau không chứng minh campaign cải thiện?
7. Tính tỷ lệ phiên click-ID-only trên tổng sessions.

### Bài D — Chọn mẫu số source missing và channel missing

Trong bộ số, **utm_source_normalized missing** ở S15, S18, S19, S20, S21, S26, S27.

1. Tính tỷ lệ **missing normalized UTM source** trên 30 sessions.
2. Tính tỷ lệ **Unknown channel**.
3. Vì sao S15 có source missing nhưng channel là Email?
4. Vì sao S18/S19 được suy kênh qua referrer mặc dù UTM source không có?
5. S26 có nên được gán Paid Search chỉ để giảm tỷ lệ “chưa xác định” không?
6. Nếu muốn giám sát chất lượng nguồn, nên báo những KPI nào song song?

### Bài E — Taxonomy v2 có làm hiệu quả Paid Social đi xuống?

Giả sử sau review có bằng chứng đáng tin và được phê duyệt một rule **chỉ đổi S29** từ Unknown sang Paid Social, S29 **không có conversion**. Các session còn lại giữ nguyên.

1. Tính **Paid Social sessions** và **CVR** trước thay đổi v1.
2. Tính Paid Social sessions và CVR ở v2 giả định.
3. Tính Unknown sessions/Unknown share ở v2.
4. Tổng sessions/conversions có thay đổi không?
5. Có được viết “Paid Social vừa yếu đi từ 25% còn 20%” không?
6. Những metadata nào cần có để dashboard so hai phiên bản mà không gây hiểu nhầm?

### Bài F — URL parsing và quyền riêng tư (tình huống độc lập)

Ba URLs:

~~~text
F1: https://demo.example/?utm_source=%20Google%20&utm_medium=CPC
F2: https://demo.example/?utm_source=google&utm_source=facebook&utm_medium=cpc
F3: https://demo.example/?gclid=SECRET_CLICK_TOKEN
~~~

1. Sau một lần percent-decoding đúng, source F1 là gì? Canonical của nó là gì?
2. F1 thuộc channel gì nếu dùng registry bài?
3. F2 có lỗi nào? Có nên lấy source đầu hoặc cuối tùy tiện không?
4. F3 thuộc channel gì trong taxonomy của bài? Vì sao không tự coi Paid Search?
5. Có nên ghi nguyên F3 vào bảng BI công khai hoặc application error logs không?
6. Nêu ít nhất ba biện pháp kiểm soát cho URL parser/UTM capture.

### Bài G — Attribution và grain (tình huống độc lập)

Một user A có ba phiên: Paid Search, Email, Direct. User A chuyển đổi trong phiên **Direct**. Một user B có một phiên Organic Search, không chuyển đổi. Đây là một trường hợp **khác hẳn fixture 30 phiên**.

1. Tỷ lệ sessions converted / sessions ở toàn bộ bốn phiên là bao nhiêu?
2. Tỷ lệ users có conversion / users là bao nhiêu?
3. Nếu dùng **entry-session channel**, conversion của A được báo ở kênh nào?
4. Nếu dùng quy tắc **last eligible non-direct** có cửa sổ hợp lệ, A có thể được gán cho kênh nào?
5. Vì sao cả hai phép attribution có thể khác mà không nhất thiết do UTM normalization sai?
6. Nếu một session có hai conversion events, tại sao JOIN raw events rồi COUNT(*) có thể làm sai session CVR?
7. Muốn kết luận Email **gây** conversion của A, cần loại bằng chứng/thiết kế nào bổ sung?

### Bài H — Xây kế hoạch QA trước chiến dịch mới

Một chiến dịch quảng cáo mới có 15 link do nhiều nhóm tự tạo. Một số link dùng “boosted”, “ppc”, viết sai case, có duplicate utm_source; một redirect sang cổng đăng nhập khác domain; người quản lý muốn “chỉ giữ Paid Search, Paid Social và Direct, không cho phép Unknown”.

1. Chỉ ra ít nhất **sáu rủi ro** về phân loại, instrumentation, diễn giải hoặc privacy.
2. Đề xuất **UTM generator contract** cho các link mới.
3. Xác định thứ tự classification signals và trường hợp cần Unknown.
4. Nêu **một rule mới được phép** và **một rule không nên cho phép**.
5. Lập danh sách **5 acceptance tests** trước khi launch.
6. Nêu KPI chất lượng theo dõi hàng ngày và cách báo version khi mapping thay đổi.
7. Vì sao không thể xem “Unknown=0%” là bằng chứng hệ thống marketing hoàn hảo?

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** A1 **google/cpc → paid_search**; A2 **google/ppc → google/cpc → paid_search**; A3 **IG/paidsocial → instagram/paid_social → paid_social**; A4 **CRM/e-mail → crm/email → email**; A5 **fb/boosted → facebook/boosted → unknown**, reason **unapproved_medium**. A6 raw literal “(not set)” còn tồn tại như bằng chứng, normalized cả source/medium đều missing ⇒ **unknown/invalid_placeholder**, không phải Direct. “Boosted” chưa được registry phê duyệt nên không tự đoán, và raw + canonical + version giúp truy vết lỗi, rollback và so báo cáo trước/sau cập nhật.

**Bài B.** S07 **unknown/incomplete_utm**; S15 **email/missing_email_source_allowed**; S20 **direct/direct_candidate**; S21 **unknown/invalid_placeholder**; S23 **unknown/missing_medium**; S24 **unknown/unmapped_source**; S25 **paid_search/approved_source_medium** (UTM hợp lệ ưu tiên trước gclid); S26 **paid_unclassified/clickid_network_unknown**; S27 **unknown/self_referral**; S29 **unknown/unapproved_medium**. Không suy Paid Search ở **S07, S23, S26** dù có dấu hiệu Google; S24 còn có cpc nhưng source mystery cũng không được suy Paid Search. S25 đủ cả source google và medium cpc nên theo convention demo được gán Paid Search.

**Bài C.** Raw UTM coverage \(25/30\approx83{,}33\%\). UTM resolution among tagged \(20/25=80\%\). Known channel coverage \(24/30=80\%\); Unknown share \(6/30=20\%\). Overall CVR \(9/30=30\%\). Known-only CVR \(8/24\approx33{,}33\%\). Khác biệt là **loại 6 sessions Unknown khỏi population**, trong đó 1 chuyển đổi; không có evidence campaign cải thiện. Click-ID-only share \(1/30\approx3{,}33\%\). Cần ghi rõ **paid_unclassified** là một nhãn đã xác định phạm vi paid nhưng chưa phân loại network; nếu định nghĩa “known” nghiêm ngặt hơn yêu cầu biết network, phải tạo thêm quality dimension riêng thay vì âm thầm đổi mẫu số.

**Bài D.** Missing normalized UTM source \(7/30\approx23{,}33\%\), khác Unknown channel \(6/30=20\%\). S15 được Email theo approved medium-only rule dù source raw thiếu. S18 external referrer example.org ⇒ Referral inferred; S19 search referrer www.google.com ⇒ Organic Search inferred, đều có độ tin cậy khác explicit tags. S26 gclid-only ⇒ **Paid Unclassified**, không tự Paid Search. Nên báo song song **raw tag coverage, normalized source missing share, unknown channel share, direct candidate share, paid-unclassified share, self-referrer rate, rule conflict count**.

**Bài E.** v1 Paid Social **4 sessions**, **1 conversion**, CVR **1/4=25%**. v2 nếu S29 được xác nhận paid social: **5 sessions**, **1 conversion**, CVR **1/5=20%**. Unknown **5 sessions/30≈16,67%**, vẫn có **1 conversion**. Total **30 sessions, 9 conversions** không đổi. Không được nói campaign vừa kém đi vì chỉ **một rule classification thay đổi**, không có data-generating behavior thay đổi. Cần **taxonomy_version, effective dates, rule_id, approval, as-reported/restated history, impact report**.

**Bài F.** F1 raw source sau parse **“ Google ”** (có space), canonical **google** và medium **cpc** ⇒ **paid_search**. F2 có **utm_source lặp với hai giá trị xung đột**; nên quarantine **unknown/conflicting_duplicate_tags**, không lấy first/last tùy parser. F3 chỉ có **gclid**, gắn **paid_unclassified** vì Google Ads có nhiều network/campaign types. Không ghi click ID raw/token, full landing URL hay query string có thể chứa dữ liệu cá nhân vào BI/log công khai. Biện pháp: **parse/decode một lần, giới hạn URL length/fields, whitelist keys, duplicate detection, invalid UTF-8 check, PII redaction/data minimization, consent/retention, role-based access**.

**Bài G.** Có **4 sessions** (A ba, B một), **1 session converted**, session CVR **1/4=25%**. Có **2 users**, A là một người converted ⇒ user conversion **1/2=50%**. Theo entry session, conversion ở **Direct**; theo last eligible non-direct, nếu Email là touch đủ điều kiện gần nhất, có thể gán **Email**. Hai attribution models khác vì câu hỏi gán credit khác, không nhất thiết normalization sai. Nếu join một session với hai conversion events, COUNT(*) sẽ nhân dòng/sự kiện và thay denominator hoặc numerator; aggregate session conversion bằng **MAX(cờ)** trước join. Muốn kết luận Email gây conversion, cần **randomized holdout/experiment hoặc causal design hợp lệ**, quan sát chuỗi touchpoints chưa đủ.

**Bài H.** Rủi ro gồm: (1) source-only/medium-only mapping sai; (2) boosted chưa duyệt; (3) ppc alias chưa áp; (4) case/whitespace fragmentation; (5) duplicate source conflict; (6) redirect làm mất UTM; (7) cross-domain self-referral; (8) Unknown ép Direct làm báo cáo sai; (9) click-ID network ambiguity; (10) privacy từ raw query/click tokens; (11) version thay đổi chứ không phải campaign tăng trưởng; (12) wrong grain/cost attribution. Generator: **controlled source/medium dropdown**, campaign ID/owner, URL encoding, no PII, check duplicate, canonical link QA, validate landing redirect. Precedence: **UTM hợp lệ → click ID khi không UTM → referrer → direct candidate**; UTM thiếu/conflict phải Unknown có reason. Rule có thể cho phép **ppc→cpc** theo approved registry; không cho phép **mọi cpc→paid_search** hoặc **mọi Unknown→Direct**. Acceptance tests: google/ppc, IG/paid_social, missing medium, conflicting duplicates, redirect retention, gclid-only, self-referral, raw PII removal (chọn ít nhất năm). Theo dõi **Unknown/tag coverage, self-referral, direct candidate, click-ID-only, cost match và data cutoff**, công bố taxonomy version và v1/v2 delta. “Unknown=0%” có thể chỉ là kết quả của rule giả, không chứng minh tracking đầy đủ.

</details>

## 21. Ghi nhớ

- **UTM source, medium và marketing channel là ba khái niệm khác nhau**. Channel cần một taxonomy và quy tắc **source × medium**, không suy từ source hoặc cpc đơn lẻ.
- **Bảo tồn raw, làm sạch có kiểm soát và lưu rule/version**. Trim/casefold/Unicode normalization, placeholder policy và approved aliases giúp sửa fragmentation nhưng không cho phép đoán nguồn.
- **Unknown không phải Direct**. Trường hợp thiếu medium, source chưa duyệt, UTM xung đột hoặc self-referral nên giữ Unknown có **reason_code**. Không ép tỷ lệ Unknown về 0%.
- **Direct candidate** chỉ có nghĩa **không thấy tín hiệu entry**, có thể do browser/privacy/redirect làm mất referrer hoặc UTM; không chứng minh người dùng tự nhập URL.
- **gclid-only không đủ để khẳng định Paid Search**. Có thể biết dấu hiệu Google Ads nhưng chưa rõ network nên cần **Paid Unclassified** hoặc quy tắc enrichment đã xác thực.
- Trong fixture, **25/30 sessions có raw UTM, 20/25 mapping bằng UTM rule, 24/30 có known channel, 6/30 Unknown, 1/30 Paid Unclassified**. Đây là các đại lượng có mẫu số khác nhau.
- **9/30=30% overall session CVR**, nhưng **8/24≈33,33% known-only CVR**; bỏ Unknown không làm hoạt động marketing hiệu quả hơn.
- **Classifier phải có precedence và audit trail**: UTM hợp lệ; invalid explicit UTM; click-ID-only; external referrer; self-referrer; direct candidate.
- **Taxonomy change có thể đổi channel CVR mà hành vi không đổi**, nên cần effective dates, impact assessment và versioned history.
- **Channel classification không phải attribution hay incrementality**. Muốn phân bổ conversion, đo CAC/ROAS hoặc xác định hiệu ứng causal cần thêm contract, nguồn cost và thiết kế phù hợp.
- **Quyết định ngân sách chỉ đáng tin khi dữ liệu, denominator, quality coverage và cỡ mẫu đủ phù hợp**; pipeline UTM là nền tảng, không phải phép chứng minh kênh nào tốt nhất.

Trước khi chia sẻ hiệu quả kênh, hãy hỏi: **“Tỷ lệ chuyển đổi này đang dùng các phiên nào, nguồn nào được xác nhận từ UTM hay chỉ được suy luận, có bao nhiêu phiên chưa phân loại — và liệu một thay đổi taxonomy có đang bị hiểu nhầm thành thay đổi hiệu quả marketing không?”**








