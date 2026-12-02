# CSS, tài nguyên tĩnh và bộ nhớ đệm giao diện

Một thay đổi giao diện Keycloak đi qua nhiều bước: file được đóng gói, máy chủ tìm đúng theme, HTML tham chiếu tài nguyên, trình duyệt tải CSS và CSS tác động lên phần tử. Bộ nhớ đệm có thể xuất hiện tại nhiều bước trong chuỗi này. Vì vậy, nhìn thấy giao diện cũ chưa đủ để kết luận trình duyệt đang giữ cache.

Bài học trình bày cách tổ chức CSS và tài nguyên tĩnh, giữ đúng kế thừa, phân biệt các tầng cache và chẩn đoán theo bằng chứng. Ví dụ sử dụng theme giả định `minhhoa` cho một hệ thống danh tính dùng chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng tích hợp.

## 1. Hiểu đường đi từ file CSS đến giao diện

Có thể hình dung đường đi của một thay đổi như sau:

```mermaid
flowchart LR
    A[Gói theme đã triển khai] --> B[Keycloak chọn theme và tạo HTML]
    B --> C[HTML tham chiếu CSS, ảnh, font]
    C --> D[Proxy hoặc CDN nếu có]
    D --> E[Trình duyệt và cache cục bộ]
    E --> F[Phân tích CSS và tính kiểu hiển thị]
```

Mỗi bước có kiểu lỗi khác nhau:

| Hiện tượng | Câu hỏi cần kiểm tra trước |
| --- | --- |
| Không có yêu cầu tải file mới | HTML có tham chiếu file đó không? Đúng theme và đúng loại chưa? |
| Yêu cầu trả về 404 | Tài nguyên có tồn tại ở đúng đường dẫn, đúng node và đúng gói không? |
| Yêu cầu thành công nhưng nhận HTML | Có chuyển hướng, trang lỗi hoặc quy tắc proxy bắt nhầm đường dẫn không? |
| Nhận đúng CSS mới nhưng trang chưa đổi | Selector có khớp và khai báo có thắng trong cascade không? |
| Nhận CSS cũ từ một số lần tải | Cache hay phiên bản triển khai giữa các node có khác nhau không? |
| Trang đổi nhưng ảnh nền vẫn cũ | CSS và ảnh có được quản lý phiên bản riêng không? |

Cách suy nghĩ này giúp tránh lặp một chuỗi thao tác thiếu định hướng như xóa cache, restart rồi chỉnh CSS tiếp. Hãy xác định bước nào không đúng trước khi chọn biện pháp xử lý.

## 2. Đặt tài nguyên vào đúng loại theme

Một cấu trúc minh họa:

```text
themes/
└── minhhoa/
    └── login/
        ├── theme.properties
        └── resources/
            ├── css/
            │   └── brand-r17.css
            ├── img/
            │   └── background-r17.webp
            └── fonts/
                └── brand-regular.woff2
```

Trong cấu trúc này, `minhhoa` là tên theme, `login` là loại theme và `resources` chứa tài nguyên của loại đó. Cần có file thật tương ứng với các tham chiếu trong CSS; cây thư mục chỉ mô tả cách tổ chức, không tự tạo ảnh hoặc font.

Một gói có thể cung cấp nhiều loại theme. Không giả định tài nguyên đặt trong login tự xuất hiện trong account hoặc email. Cần xác định từng nơi sử dụng, cách kế thừa hoặc cơ chế tài nguyên chung phù hợp.

Hướng dẫn Keycloak quy định stylesheet đặt trong `<THEME TYPE>/resources/css`, ảnh trong `resources/img` và danh sách stylesheet được khai báo bằng thuộc tính `styles`. Các mục trong danh sách được phân cách bằng khoảng trắng. [Keycloak: Working with themes](https://www.keycloak.org/ui-customization/themes#_add_a_stylesheet_to_a_theme)

Nên đặt tên file để phân biệt tài nguyên riêng với tài nguyên cha. Nếu cần bổ sung nhận diện, một tên như `brand-r17.css` thường dễ theo dõi hơn việc đặt lại tên `styles.css` rồi vô tình thay nội dung cùng đường dẫn của cha. Việc thay thế có thể là chủ đích, nhưng cần được nhận biết và ghi lại.

Cũng cần giữ đúng chữ hoa, chữ thường của tên file và đường dẫn. Một dự án tạo tài nguyên trên hệ thống file ít nhạy với hoa/thường có thể chỉ lộ lỗi sau khi chuyển sang môi trường triển khai khác.

## 3. Giữ kế thừa và thứ tự CSS một cách có chủ đích

Khai báo `styles` ở theme con không phải lời yêu cầu tự động nối thêm một file vào mọi stylesheet của cha. Khi thiết lập danh sách mới, cần giữ các stylesheet cha cần dùng rồi đặt file tùy biến vào vị trí thích hợp.

Ví dụ sau dành cho môi trường có login theme cha `keycloak.v2` và cấu trúc tài nguyên tương ứng:

```properties
# themes/minhhoa/login/theme.properties
parent=keycloak.v2
styles=css/styles.css css/brand-r17.css
```

Trong nguồn Keycloak bản 26.4.7, `keycloak.v2` dùng stylesheet `css/styles.css`; ví dụ trên giữ nó trước file bổ sung. Đây là ví dụ gắn với một bản nguồn cụ thể để minh họa, không phải khẳng định tên cha và file CSS đúng với mọi bản. [Cấu hình login theme keycloak.v2 tại bản 26.4.7](https://raw.githubusercontent.com/keycloak/keycloak/26.4.7/themes/src/main/resources/theme/keycloak.v2/login/theme.properties)

Khi đổi theme cha hoặc nâng cấp, cần xem lại các phụ thuộc đó. Sao chép danh sách CSS từ một bài hướng dẫn dành cho theme khác có thể làm mất bố cục, mất font hoặc thay đổi thứ tự áp dụng.

Một file bổ sung đơn giản có thể chứa:

```css
/* brand-r17.css: ví dụ khai báo riêng của theme */
body {
  font-family: system-ui, sans-serif;
  background-image: url("../img/background-r17.webp");
}

:focus-visible {
  outline: 3px solid #005a9c;
  outline-offset: 3px;
}
```

Ví dụ chỉ minh họa cú pháp và quan hệ đường dẫn. Cần xem kết quả thực tế để biết ảnh nền có bị phần tử khác che không, font có được thừa kế vào điều khiển không và đường viền focus có đủ rõ trên các nền đang dùng không.

Đặt file tùy biến sau file cha giúp xử lý một số trường hợp, nhưng không bảo đảm mọi quy tắc đều thắng. Cascade còn xét các yếu tố như mức ưu tiên, layer và độ đặc hiệu; thứ tự xuất hiện chỉ giải quyết khi các điều kiện trước đó phù hợp. Hãy xem phần kiểu hiển thị đã tính toán trong công cụ trình duyệt trước khi tăng độ đặc hiệu hoặc thêm `!important`. [W3C: CSS Cascading and Inheritance](https://www.w3.org/TR/css-cascade-5/#cascade-sort)

Không nên sửa trực tiếp theme đi kèm bản phân phối chỉ để thử nhanh. Nếu thay đổi không nằm trong gói riêng có phiên bản, việc đối chiếu và tái hiện sau này sẽ khó khăn hơn, đặc biệt khi các node không còn cùng nội dung.

## 4. Phân biệt đường dẫn trong CSS, trang web và email

Trong một stylesheet bên ngoài, URL tương đối của ảnh hoặc font được hiểu theo URL của stylesheet đó. Với cấu trúc ở trên, `../img/background-r17.webp` đi từ thư mục `css` sang thư mục `img` cùng cấp.

Đây là lý do cần kiểm tra URL tài nguyên cuối cùng trong Network thay vì chỉ nhìn đường dẫn trong mã nguồn. Một file CSS có thể tải được nhưng vẫn tham chiếu ảnh sai. Tương tự, đổi vị trí CSS mà không đổi URL tương đối có thể làm hỏng các tài nguyên phụ thuộc.

Trong template web của Keycloak, các biến tài nguyên giúp tạo đường dẫn phù hợp bối cảnh. Với email, phải dùng địa chỉ đầy đủ vì trình đọc thư không có cùng ngữ cảnh đường dẫn như trang web. Hướng dẫn chính thức minh họa ảnh trong thư bằng `url.resourcesUrl` hoặc `url.resourcesCommonUrl`. [Hướng dẫn tài nguyên ảnh trong theme của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/guides/ui-customization/themes.adoc)

Ví dụ trong template email phù hợp:

```html
<img src="${url.resourcesUrl}/img/logo.png" alt="Tên dịch vụ">
```

Đây là biểu thức trong template được máy chủ xử lý, không phải đoạn HTML tĩnh để chép nguyên vào một hệ thống gửi thư bất kỳ.

Hãy tránh hard-code đường dẫn tài nguyên lấy từ một lần truy cập cụ thể. Các phần của URL có thể phụ thuộc đường dẫn triển khai, loại theme hoặc cơ chế phiên bản. Bản sao từ tab Network hữu ích để chẩn đoán, nhưng không tự trở thành cách tham chiếu ổn định trong source.

Với font, ảnh và script bên ngoài, cần tính tới cả việc tải thất bại và giới hạn chính sách trình duyệt. Một yêu cầu bị chặn bởi CSP không được sửa bằng cách xóa cache. Thêm nguồn ngoài chỉ để có hiệu ứng giống trang chủ cũng làm tăng phụ thuộc của trang đăng nhập.

## 5. Tách các tầng bộ nhớ đệm

“Cache giao diện” không phải một kho duy nhất. Một kiến trúc có thể có các tầng sau; proxy hoặc CDN chỉ có mặt nếu môi trường thực sự sử dụng chúng.

| Tầng | Thứ có thể được giữ lại | Khi nào cần nghi ngờ |
| --- | --- | --- |
| Cache theme của Keycloak | Thông tin theme đã được nạp hoặc phân giải | File cấu hình theme đã đổi nhưng kết quả tạo trang chưa phản ánh |
| Cache template của Keycloak | Template phục vụ quá trình render | Cấu trúc trang đã đổi trong nguồn nhưng HTML trả về vẫn như cũ |
| Cache tài nguyên nén trên máy chủ | Bản tài nguyên đã được nén để phục vụ | Nội dung nguồn và nội dung phục vụ không khớp sau thay gói |
| Cache proxy hoặc CDN | Phản hồi HTTP theo quy tắc được cấu hình | Một lớp trung gian tiếp tục trả phiên bản cũ |
| Cache trình duyệt | Tài nguyên đã tải hoặc được xác nhận còn hợp lệ | Máy này nhận nội dung khác máy khác với cùng đường đi máy chủ |

Đây là bản đồ chẩn đoán, không phải khẳng định mọi cache đều cùng cơ chế hoặc cùng vòng đời. Cần đối chiếu bản Keycloak và hạ tầng đang dùng để biết cách cấu hình thực tế.

Cũng cần phân biệt cache theme với cache phiên, người dùng hoặc dữ liệu nghiệp vụ. Việc logo vẫn cũ không tự tạo ra lý do để xóa phiên đăng nhập của mọi người. Chọn biện pháp có phạm vi đúng với thành phần đã được xác định lỗi.

Một lần tải lại mạnh có thể giúp kiểm tra cache trình duyệt, nhưng không thay thế việc triển khai đúng gói trên máy chủ. Khởi động lại một node cũng không làm mọi trình duyệt hoặc mọi lớp trung gian quên bản CSS đã nhận trước đó.

## 6. Đọc cache HTTP qua header và trạng thái phản hồi

Khi chẩn đoán, hãy xem cả nội dung và header của phản hồi. Một vài khái niệm HTTP cần phân biệt:

| Chỉ thị | Ý nghĩa khái quát |
| --- | --- |
| `max-age` | Khoảng thời gian phản hồi được coi là mới theo quy tắc cache |
| `no-cache` | Cho phép lưu nhưng phải xác thực lại trước khi dùng theo quy tắc áp dụng |
| `no-store` | Yêu cầu không lưu phản hồi vào cache |
| `private` | Giới hạn việc lưu ở cache riêng; không phải lệnh cấm mọi cache |

Tên `no-cache` dễ gây hiểu nhầm nếu được đọc thành “không lưu”. Các quy tắc cụ thể thuộc chuẩn HTTP caching. [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)

Một phản hồi có điều kiện có thể dùng `ETag` hoặc thời gian sửa đổi để xác định nội dung còn hợp lệ. Khi nhận `304 Not Modified`, trình duyệt có thể dùng lại phần nội dung đã giữ; đây không phải một phản hồi mang toàn bộ CSS mới. Cần kiểm tra yêu cầu có điều kiện và bản nội dung đang được dùng, thay vì xem 304 là lỗi tải. [RFC 9110: Conditional Requests và 304](https://www.rfc-editor.org/rfc/rfc9110.html#name-304-not-modified)

Ví dụ sau chỉ minh họa header của một tài nguyên tĩnh do một hệ thống giả định phục vụ, không phải cam kết header mặc định của Keycloak:

```http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=3600
ETag: "brand-r17-a1b2"
```

Nếu nội dung tại cùng URL bị thay trong thời gian cache còn mới, một số bên có thể tiếp tục dùng bản đã lưu mà chưa hỏi máy chủ. Bởi vậy, thiết kế URL và chính sách cache phải được xem xét cùng nhau.

Chỉ thị `immutable` mô tả tài nguyên không thay đổi trong thời gian còn mới. Nó phù hợp khi hệ thống thực sự giữ cam kết đó, thường được phối hợp với địa chỉ có phiên bản hoặc dấu vân tay nội dung. Gắn `immutable` rồi tiếp tục thay bytes tại cùng URL sẽ làm hỏng giả định của chiến lược phát hành. [RFC 8246: HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246.html)

Không áp dụng một quy tắc cache công khai cho toàn bộ máy chủ danh tính chỉ vì muốn CSS tải nhanh hơn. Trang HTML theo giao dịch và phản hồi chứa dữ liệu tài khoản cần được xem xét riêng; hiệu năng tài nguyên tĩnh không phải lý do để bỏ qua đặc điểm của các phản hồi khác.

## 7. Dùng cấu hình phát triển đúng mục đích

Khi phát triển theme cục bộ, có thể tạm tắt các cache liên quan để dễ quan sát thay đổi. Hướng dẫn Keycloak hiện công bố các tùy chọn `static-max-age`, `cache-themes` và `cache-templates` dưới nhóm theme. Cú pháp cần được đối chiếu với phiên bản cài đặt. [Hướng dẫn tạo theme của Red Hat build of Keycloak 26.6](https://docs.redhat.com/en/documentation/red_hat_build_of_keycloak/26.6/html/ui_customization_guide/themes-)

Ví dụ trên Windows, chạy từ thư mục cài đặt trong môi trường phát triển đã được chuẩn bị:

```powershell
.\bin\kc.bat start-dev --spi-theme--static-max-age=-1 --spi-theme--cache-themes=false --spi-theme--cache-templates=false
```

Lệnh minh họa không được thực thi trong bài học. Nó không phải cấu hình production hoàn chỉnh và không thay thế các tham số môi trường khác.

Ba tùy chọn phục vụ các mục tiêu khác nhau: giảm việc tài nguyên tĩnh được coi là còn mới, tránh giữ theme và tránh giữ template để thuận tiện chỉnh sửa. Không suy ra rằng chỉ tắt cache template là mọi CSS trong trình duyệt sẽ được tải lại.

Khi kết thúc phát triển, bỏ các override phục vụ chỉnh sửa và dùng cấu hình cache phù hợp môi trường vận hành. Nên ghi các giá trị hiệu lực vào hồ sơ triển khai, thay vì dựa vào trí nhớ về việc lần trước đã khởi động máy chủ bằng lệnh nào.

Trong kiểm tra, tùy chọn Disable cache của công cụ trình duyệt có thể giúp cô lập một tầng. Tuy nhiên, công cụ này chỉ hỗ trợ chẩn đoán tại phiên làm việc đang xét, không chứng minh người dùng thật sẽ thấy bản mới với chính sách cache bình thường.

## 8. Phát hành tài nguyên với phiên bản rõ ràng

Giả sử bản R17 đổi cả CSS và ảnh nền. Một cách tổ chức minh họa là:

```text
R16: brand-r16.css  -> background-r16.webp
R17: brand-r17.css  -> background-r17.webp
```

HTML của R17 phải tham chiếu CSS R17, và CSS R17 phải tham chiếu ảnh tương ứng. Chỉ đổi tên CSS nhưng giữ cùng URL cho một ảnh đã thay nội dung có thể khiến phần trang mới vẫn dùng ảnh cũ.

Một hệ thống build có thể tạo tên theo hash nội dung, chẳng hạn `brand.a1b2c3.css`. Giá trị cụ thể phải do quy trình build sinh và phải khớp với tham chiếu thực tế; đặt thủ công một chuỗi trông giống hash không tạo ra bảo đảm rằng nội dung bất biến.

Trong các bản hỗ trợ, thuộc tính `contentHashPattern` mô tả những đường dẫn có hash nội dung. Nó không tự đổi tên file hoặc tự tính lại mọi tham chiếu. Khi dùng cơ chế này, phải kiểm tra ý nghĩa và hỗ trợ của bản máy chủ mục tiêu. [Thuộc tính theme trong tài liệu Keycloak](https://www.keycloak.org/ui-customization/themes#_theme_properties)

Trong một cụm nhiều node, cùng tên theme chưa đủ. Cần cùng bản gói và tài nguyên tương thích ở mọi nơi có thể nhận yêu cầu. Một tình huống lỗi điển hình:

1. Node A đã tạo HTML tham chiếu `brand-r17.css`.
2. Yêu cầu CSS tiếp theo được đưa tới node B.
3. Node B mới có R16 nên trả 404 cho file R17.

Cache trình duyệt không phải nguyên nhân gốc của chuỗi này. Cần sửa tính nhất quán triển khai hoặc thiết kế phân phối tài nguyên phù hợp. Gắn người dùng vào một node có thể che một số biểu hiện, nhưng không chứng minh gói trên toàn cụm đã đúng.

Kế hoạch phát hành cũng cần tính tới các trang đang mở và email đã gửi. Không xóa tài nguyên cũ ngay khi đổi cấu hình nếu những nội dung đó vẫn có thể tham chiếu tới nó. Khi quay về bản trước, phải quay về cả gói và các lựa chọn cấu hình tương ứng.

## 9. Chẩn đoán giao diện cũ theo một trình tự ngắn

Hãy dùng một thay đổi có thể nhận biết rõ, ví dụ tên file CSS và một khai báo kiểm soát được. Sau đó đi theo trình tự sau:

**Bước 1: xác định đúng bối cảnh.** Ghi realm, loại theme, ứng dụng dẫn tới màn hình và node hoặc phiên bản gói nếu có thể quan sát. Một màn hình account và một màn hình login không dùng chung mọi cấu hình. Cũng cần kiểm tra lựa chọn của client nếu môi trường có ghi đè login theme.

**Bước 2: xem HTML và yêu cầu mạng.** Tìm file CSS cần dùng trong danh sách yêu cầu. Nếu không có tham chiếu, hãy kiểm tra cấu hình theme và danh sách stylesheet trước khi đi vào cache ảnh.

**Bước 3: xác nhận phản hồi thật.** Xem URL, mã trạng thái, Content-Type và nội dung. Một mã 200 với trang HTML lỗi không phải một stylesheet hợp lệ. Với 404, đối chiếu file, hoa/thường, đường dẫn và phiên bản gói.

**Bước 4: so nội dung với gói đã triển khai.** Dùng dấu nhận diện hoặc checksum trong quy trình của hệ thống, không chỉ nhìn thời gian sửa file. Nếu bytes mới đã tới trình duyệt thì chuyển sang kiểm tra CSS; nếu bytes cũ thì khoanh vùng tầng đang phục vụ chúng.

**Bước 5: kiểm tra kiểu hiển thị.** Xem phần tử đích, quy tắc khớp, khai báo bị gạch và giá trị cuối. Có thể file đã đúng nhưng selector thuộc cấu trúc cũ, một quy tắc khác thắng hoặc ảnh nằm trên một lớp khác.

**Bước 6: cô lập cache có căn cứ.** So sánh lần tải bình thường với lần chẩn đoán bỏ cache trình duyệt; kiểm tra lớp trung gian nếu có; so phản hồi giữa các node theo cơ chế vận hành được phép. Chọn biện pháp ở tầng đã tìm thấy bằng chứng.

**Bước 7: kiểm tra lại dưới điều kiện bình thường.** Bỏ các thiết lập chỉ dùng để chẩn đoán rồi đi qua hành trình thật. Mục tiêu là người dùng nhận bản đúng mà không cần một thao tác đặc biệt trên trình duyệt.

Khi lưu HAR, ảnh hoặc báo cáo, cần che cookie, token, thông tin biểu mẫu và URL chứa dữ liệu tác vụ nhạy cảm. Chẩn đoán CSS thường không cần công bố những dữ liệu đó.

## 10. Xử lý cache trên máy chủ với phạm vi rõ ràng

Tài liệu Keycloak đề cập thư mục `data/tmp/kc-gzip-cache` cho cache tài nguyên nén và việc làm sạch nó trong một số tình huống triển khai lại theme. Đây là một cache cụ thể, không phải hướng dẫn xóa toàn bộ thư mục dữ liệu máy chủ. [Keycloak: Creating a theme](https://www.keycloak.org/ui-customization/themes#_creating_a_theme)

Nếu cần thao tác với cache này, quy trình vận hành phải xác định đúng thư mục cài đặt, node và thời điểm an toàn. Không thực hiện một lệnh xóa đệ quy từ một đường dẫn suy đoán, và không đưa thao tác làm sạch cache vào mỗi lần xử lý giao diện mà chưa biết nó có liên quan hay không.

Với cụm nhiều node, hãy phân biệt “đã làm sạch trên node A” với “toàn hệ thống không còn tài nguyên cũ”. Lớp trung gian và trình duyệt vẫn có vòng đời riêng. Thông tin cần ghi lại là thành phần nào đã được tác động và bằng chứng nào cho thấy nguyên nhân đã được xử lý.

Sau xử lý, quan sát cả tài nguyên và chức năng: trang có tải đủ CSS, ảnh, font hay không; các bước lỗi và MFA còn dùng được hay không; các console có đủ tài nguyên cần thiết hay không. Tối ưu cache chỉ có ý nghĩa khi giao diện vẫn hoạt động đúng.

## 11. Bài tập và tiêu chí hoàn thành

Giả sử nhóm triển khai cập nhật `brand.css` tại cùng đường dẫn trên hai node. Máy người phát triển thấy màu mới khi bật Disable cache, một số người dùng vẫn thấy màu cũ. Đồng thời, ở vài lần tải xuất hiện 404 cho ảnh nền mới.

Hãy lập một giả thuyết riêng cho từng hiện tượng, thay vì gọi tất cả là “cache trình duyệt”. Cần kiểm tra header và bytes của CSS, phiên bản gói trên từng node, URL ảnh từ CSS và cách phân phối yêu cầu giữa các node. Việc Disable cache làm một máy nhìn thấy màu mới chưa giải thích được lỗi thiếu ảnh ở node khác.

Một phương án hoàn chỉnh nên bao gồm:

| Đầu ra | Nội dung cần có |
| --- | --- |
| Bản đồ tài nguyên | HTML tham chiếu CSS nào, CSS tham chiếu ảnh/font nào |
| Bằng chứng HTTP | Trạng thái, header liên quan và dấu nhận diện nội dung đã che dữ liệu nhạy cảm |
| Bản đồ triển khai | Node nào đang dùng gói nào và tài nguyên có đủ không |
| Biện pháp sửa | Đúng tầng gây lỗi, giải thích được hiện tượng quan sát |
| Kiểm tra sau sửa | Tải bình thường, nhiều node, hành trình xác thực và khả năng quay về |

Người học hoàn thành bài khi phân biệt được ba câu hỏi: tài nguyên có được yêu cầu không, nội dung nhận được có đúng phiên bản không, và quy tắc CSS có thực sự được áp dụng không. Từ đó có thể dùng cache để cải thiện hiệu năng mà vẫn phát hành giao diện có thể tái hiện, chẩn đoán và khôi phục.