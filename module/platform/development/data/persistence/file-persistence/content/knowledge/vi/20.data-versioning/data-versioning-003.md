# Thêm trường tùy chọn và xác định giá trị mặc định

Định dạng tệp thường phải sống lâu hơn một phiên bản chương trình. Một phiên bản mới có thể cần thêm trường như preferredLanguage, compressionEnabled hoặc retentionDays, trong khi các file đã được ghi từ phiên bản cũ vẫn phải đọc được. Cách an toàn là xác định trường mới có bắt buộc hay không, quy định giá trị mặc định khi trường vắng mặt và giữ nguyên ý nghĩa của dữ liệu đã tồn tại.

Một trường tùy chọn không đơn giản là một field Java có thể nhận null. Trong dữ liệu đã lưu, cần phân biệt ít nhất ba trạng thái: field không xuất hiện, field xuất hiện với giá trị null nếu format cho phép, và field xuất hiện với một giá trị cụ thể. Mỗi trạng thái có thể mang ý nghĩa nghiệp vụ khác nhau. Default chỉ được áp dụng theo quy tắc đã định nghĩa, không nên suy đoán từ giá trị rỗng hoặc từ môi trường hiện tại.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Thêm trường tùy chọn phải phối hợp với versioning, kiểm soát toàn vẹn, migration, ghi nguyên tử, backup và recovery để chương trình mới đọc được dữ liệu cũ mà không âm thầm thay đổi ý nghĩa của nó.

Sau bài học, người học có thể:

- Phân biệt field bắt buộc, field tùy chọn, field nullable và field vắng mặt.
- Định nghĩa default ổn định cho dữ liệu được ghi từ phiên bản cũ.
- Xác định tương thích reader/writer khi nâng cấp hoặc rollback chương trình.
- Thêm field vào JSON, record nhị phân hoặc định dạng có tag mà không phá dữ liệu cũ.
- Quyết định default được áp dụng khi đọc hay được materialize qua migration.
- Bảo toàn unknown fields khi một phiên bản cũ đọc rồi ghi lại file mới hơn.
- Viết Java code để phân biệt absent, null và value.
- Kiểm thử file cũ, file mới, field sai kiểu, default và migration.

## 1. Vì sao cần trường tùy chọn?

Giả sử phiên bản 1 lưu cấu hình:

    {
      "theme": "light",
      "notificationsEnabled": true
    }

Phiên bản 2 cần thêm preferredLanguage. Nếu bắt mọi file cũ phải có field mới, ứng dụng sẽ từ chối các file hợp lệ đã được ghi trước khi field tồn tại.

Một trường tùy chọn cho phép reader mới hiểu file cũ bằng cách áp dụng một default đã công bố:

    {
      "theme": "light",
      "notificationsEnabled": true
    }

Reader phiên bản 2 có thể hiểu file này như thể preferredLanguage mang giá trị "vi" nếu hợp đồng schema quy định đó là default cho field vắng mặt.

Điều quan trọng là default phải là một phần của hợp đồng dữ liệu. Nếu mỗi phiên bản chương trình tự chọn default khác nhau, cùng một file có thể mang ý nghĩa khác nhau sau mỗi lần nâng cấp.

## 2. Phân biệt required, optional, nullable và absent

Các khái niệm sau không đồng nghĩa:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Required field | File hợp lệ phải chứa field này |
| Optional field | File có thể không chứa field; reader có quy tắc xử lý khi vắng mặt |
| Nullable field | Field có thể xuất hiện với giá trị null nếu format cho phép |
| Absent field | Field hoàn toàn không có trong dữ liệu được lưu |
| Default value | Giá trị reader sử dụng khi điều kiện áp dụng default được thỏa mãn |

Ví dụ với preferredLanguage:

- Absent: file cũ chưa từng lưu lựa chọn ngôn ngữ; reader dùng default "vi".
- Present "en": người dùng đã chọn tiếng Anh; reader phải giữ "en".
- Present null: chỉ hợp lệ nếu schema quy định null có nghĩa rõ ràng, ví dụ “tự động chọn theo profile”. Nếu null không được phép, reader phải báo lỗi dữ liệu.

Không dùng null như một cách viết khác của “field vắng mặt” nếu format chưa định nghĩa như vậy.

## 3. Chọn ý nghĩa của default trước khi thêm field

Trước khi thay đổi schema, trả lời:

1. Khi đọc file cũ không có field, giá trị nào được sử dụng?
2. Default có ổn định trong suốt vòng đời của format không?
3. Default có phải giá trị hợp lệ cho mọi bản ghi cũ không?
4. Field có thể được người dùng chủ động đặt về null hoặc empty không?
5. Khi ghi lại file, có cần lưu default thành giá trị tường minh không?
6. Chương trình cũ có thể đọc file mới sau khi file đã được ghi lại không?

Ví dụ:

| Field | Default đề xuất | Lý do |
| --- | --- | --- |
| notificationsEnabled | true | Giữ hành vi mặc định cũ |
| retentionDays | 30 | Chính sách lưu giữ đã công bố |
| preferredLanguage | "vi" | Locale mặc định của ứng dụng |
| compressionEnabled | false | File cũ được ghi không nén |
| createdAt | Không tự tạo khi đọc | Không thể suy ra thời điểm gốc đáng tin cậy |

Không đặt default cho field chỉ vì cần một giá trị để code chạy. Một default sai có thể biến dữ liệu không đầy đủ thành dữ liệu trông hợp lệ và làm mất dấu lỗi.

## 4. Default phải ổn định và xác định

Default của dữ liệu bền vững nên deterministic: cùng một file cũ phải được diễn giải theo cùng một quy tắc ở mọi máy và mọi lần đọc.

Các default thường an toàn:

- Hằng số được công bố trong schema, ví dụ false, 30 hoặc "vi".
- Enum constant có ý nghĩa ổn định.
- Giá trị rỗng nếu schema quy định rõ empty có nghĩa là không có phần tử.
- Một default phụ thuộc vào field khác chỉ khi quy tắc đó được version hóa và không phụ thuộc trạng thái bên ngoài.

Tránh các default thay đổi theo thời gian hoặc môi trường:

- Instant.now() cho field createdAt bị thiếu.
- Random UUID mới mỗi lần đọc.
- Locale hoặc timezone lấy từ máy đang chạy.
- Giá trị đọc từ environment variable có thể đổi giữa các lần deploy.
- Giá trị lấy từ cấu hình remote không được lưu cùng dữ liệu.

Nếu cần ghi nhận thời điểm migration, tạo field migrationTimestamp trong bản ghi migration hoặc audit log. Không giả vờ đó là thời điểm tạo ban đầu của dữ liệu.

## 5. Default là một phần của schema contract

Giả sử schema version 2 quy định retentionDays vắng mặt nghĩa là 30. Sau đó phiên bản 3 muốn default mới là 90.

Nếu chỉ thay hằng số trong code, file cũ không có field có thể được diễn giải thành 30 ở phiên bản 2 nhưng thành 90 ở phiên bản 3. Điều đó thay đổi ý nghĩa dữ liệu mà không có thao tác ghi nào.

Có ba cách xử lý:

1. Giữ default cũ bất biến cho mọi file thuộc schema version cũ.
2. Tăng schema version và migration để ghi rõ giá trị mới vào file.
3. Dùng default theo schema version: ví dụ schema 2 thiếu field là 30, schema 3 thiếu field là 90.

Cách thứ ba chỉ an toàn nếu file mang schema version rõ ràng và reader hiểu chính xác quy tắc theo từng version. Không suy ra schema version từ ngày sửa file hoặc phiên bản ứng dụng đang chạy.

## 6. Default khi đọc và materialize khi ghi

Có hai chiến lược chính:

**Default lúc đọc (read-time default)**

- Giữ file cũ nguyên trạng.
- Reader phát hiện field absent và trả về default trong model.
- Không cần migration chỉ để thêm field.

Ưu điểm là ít ghi lại file và dễ rollback. Nhược điểm là file vẫn không chứa giá trị tường minh; các reader khác nhau phải cùng hiểu default.

**Materialize default khi migration/ghi (write-time materialization)**

- Reader cũ được parse theo schema tương ứng.
- Migration thêm field với default đã xác định.
- Ghi một file mới theo schema version mới.
- Publish file mới bằng atomic replace hoặc generation pointer.

Ưu điểm là trạng thái mới được lưu rõ ràng. Nhược điểm là phải ghi dữ liệu, cần backup và có thể làm chương trình cũ không đọc được file mới.

Không tự động rewrite mọi file chỉ vì reader phát hiện field absent. Chỉ migration khi có lý do và có transaction ghi an toàn.

## 7. Ví dụ schema JSON trước và sau khi thêm field

Schema version 1:

    {
      "schemaVersion": 1,
      "theme": "light",
      "notificationsEnabled": true
    }

Schema version 2 thêm field tùy chọn:

    {
      "schemaVersion": 2,
      "theme": "light",
      "notificationsEnabled": true,
      "preferredLanguage": "vi"
    }

File schema version 1 vẫn có thể hợp lệ khi reader version 2 mở nó. Reader dùng "vi" làm default nếu field absent theo contract của schema 1.

Khi ghi file schema version 2, writer có thể ghi field tường minh hoặc bỏ field nếu format quy định omission tương đương default. Chọn một canonical representation để giảm khác biệt không cần thiết giữa các file.

## 8. Không nhầm absent với empty

Một số field có giá trị rỗng hợp lệ:

- String "".
- List [].
- Map {}.
- Số 0.
- Boolean false.

Các giá trị này không đồng nghĩa với field absent.

Ví dụ notificationsEnabled:

| Dữ liệu | Diễn giải |
| --- | --- |
| Field absent | Dùng default theo schema, có thể là true |
| true | Bật thông báo |
| false | Người dùng chủ động tắt thông báo |
| null | Chỉ hợp lệ nếu schema định nghĩa riêng; nếu không thì lỗi |

Nếu code dùng Boolean.TRUE.equals(value) mà không kiểm tra presence, absent và explicit false có thể bị nhập làm một trạng thái. Điều đó có thể làm thay đổi lựa chọn của người dùng.

## 9. Phân biệt absent, null và value trong Java

Optional<T> hữu ích cho API, nhưng một Optional.empty() duy nhất không thể biểu diễn cả absent lẫn explicit null nếu format phân biệt hai trạng thái đó.

Một kiểu kết quả giải mã đơn giản:

    record DecodedField<T>(boolean present, T value) {}

Quy ước:

- present == false: field absent.
- present == true && value == null: field có mặt với null.
- present == true && value != null: field có giá trị.

Với Java 8 hoặc Java 11, thay record bằng một lớp immutable thông thường.

Hàm áp dụng default:

    static String resolveLanguage(DecodedField<String> field) {
        if (!field.present()) {
            return "vi";
        }
        if (field.value() == null) {
            throw new IllegalArgumentException(
                "preferredLanguage không cho phép null"
            );
        }
        return validateLanguage(field.value());
    }

Không dùng Optional.ofNullable() ngay ở tầng parse nếu cần giữ khác biệt giữa absent và explicit null. Hãy giữ presence information cho đến khi đã áp dụng schema policy.

## 10. Parse JSON với presence check

JSON object cho phép kiểm tra field có xuất hiện hay không. Ví dụ minh họa với một API JSON tree có phương thức has và get:

    JsonNode root = parseJson(bytes);

    String language;
    if (!root.has("preferredLanguage")) {
        language = "vi";
    } else {
        JsonNode node = root.get("preferredLanguage");
        if (node == null || node.isNull()) {
            throw new IOException(
                "preferredLanguage xuất hiện nhưng có null"
            );
        }
        if (!node.isTextual()) {
            throw new IOException(
                "preferredLanguage phải là string"
            );
        }
        language = validateLanguage(node.textValue());
    }

JsonNode là kiểu thường gặp trong Jackson; cần khai báo dependency và phiên bản tương ứng trong dự án. Với thư viện JSON khác, dùng API tương đương để phân biệt missing node và explicit null. Không giả định mọi thư viện có semantics giống nhau.

## 11. Thêm field trong định dạng nhị phân có tag

Định dạng TLV hoặc field-number có thể thêm field mới mà parser cũ bỏ qua:

    [field-id][wire-type][length][value]

Ví dụ:

    field 1: theme
    field 2: notificationsEnabled
    field 3: preferredLanguage

Parser cũ không biết field 3 có thể skip theo length nếu format quy định field không critical và parser hiểu framing. Parser mới nếu không thấy field 3 sẽ áp dụng default.

Quy tắc quan trọng:

- Field ID đã dùng không được tái sử dụng cho ý nghĩa khác.
- Wire type phải ổn định hoặc có migration.
- Unknown field phải được skip đúng length.
- Unknown critical field phải làm parser từ chối.
- Field length phải được kiểm tra trước khi cấp phát.

Không thêm field vào giữa một record positional không có length/version. Nếu parser cũ giả định byte thứ N là field X, chèn field mới vào giữa sẽ làm lệch toàn bộ các field phía sau.

## 12. Thêm field trong record positional

Nếu format dùng layout cố định:

    [version][id][status][amount]

Không tự ý sửa thành:

    [version][id][preferredLanguage][status][amount]

Parser cũ sẽ đọc preferredLanguage như status và diễn giải sai phần còn lại.

Các lựa chọn:

- Thêm field ở cuối và dùng version/header length để biết field có tồn tại.
- Chuyển sang TLV hoặc record có length.
- Tạo version format mới với parser riêng.
- Dùng extension area có kích thước và quy tắc rõ ràng.

Với record fixed-width, có thể dành trước reserved bytes nếu format ban đầu đã quy định chúng. Không tự chiếm reserved bytes khi contract chưa cho phép.

## 13. Ma trận tương thích reader và writer

Thêm field cần đánh giá cả chương trình mới và chương trình cũ:

| Writer | Reader | Kết quả cần xác định |
| --- | --- | --- |
| V1 không ghi field | V2 đọc | V2 áp dụng default |
| V2 ghi field với value | V2 đọc | Giữ value đã ghi |
| V2 ghi field absent | V2 đọc | Áp dụng default theo schema |
| V2 ghi field | V1 đọc | Chỉ an toàn nếu V1 có thể skip unknown field hoặc file được downgrade |
| V1 đọc file V2 rồi ghi lại | V2 đọc | Có nguy cơ mất unknown field nếu V1 không bảo toàn chúng |
| V2 migration file V1 | V1 backup/V2 đọc | File mới hợp lệ; bản cũ vẫn được giữ để rollback |

Backward compatibility thường nói về reader mới đọc file cũ. Forward compatibility nói về reader cũ xử lý file mới. Không mặc định rằng hỗ trợ backward cũng có nghĩa hỗ trợ forward.

## 14. Unknown fields và nguy cơ mất dữ liệu khi downgrade

Giả sử V2 ghi:

    {
      "theme": "dark",
      "preferredLanguage": "en"
    }

V1 không hiểu preferredLanguage. Nếu V1 parse vào model chỉ có theme, sau đó serialize lại, field mới có thể bị xóa.

Đây là destructive downgrade. Có ba cách:

1. Từ chối ghi file có version cao hơn reader.
2. Giữ lại unknown fields trong một extension map và ghi lại nguyên vẹn.
3. Chỉ cho phép downgrade qua một migration có chủ đích, có backup và cảnh báo field bị loại bỏ.

Nếu cần bảo toàn unknown fields, phải giữ cả tên/ID, wire type và raw encoded value khi cần. Parse rồi serialize lại theo model cũ có thể làm mất cách biểu diễn gốc hoặc metadata chưa biết.

## 15. Quy tắc ghi default và canonical representation

Nếu field có default là false, writer có thể:

- Luôn ghi false tường minh.
- Bỏ field khi giá trị bằng default.

Cả hai cách có thể hợp lệ nếu schema quy định. Tuy nhiên, writer và reader cần thống nhất:

- Omission có nghĩa là default.
- Explicit false vẫn là false.
- Explicit null có hợp lệ hay không.
- Có cần giữ presence để phân biệt “chưa chọn” và “đã chọn default” không.

Nếu nghiệp vụ cần biết người dùng có chủ động chọn giá trị hay chưa, chỉ lưu giá trị không đủ. Cần lưu thêm presence/selection marker hoặc biểu diễn ba trạng thái riêng.

Canonical representation giúp hash và diff ổn định. Ví dụ, nếu writer luôn materialize default, hai file có cùng ý nghĩa sẽ ít khác biệt do omission. Ngược lại, omission có thể tiết kiệm dung lượng nhưng cần reader hiểu đúng contract.

## 16. Default phụ thuộc field khác

Một số default có thể được suy ra từ field đã có:

- displayName mặc định từ username.
- compressionEnabled mặc định dựa trên format version.
- retentionDays mặc định theo loại record.

Quy tắc suy ra cần:

- Deterministic.
- Được ghi rõ trong schema version.
- Chỉ dùng dữ liệu đã validate.
- Không phụ thuộc biến môi trường không được lưu.
- Có thứ tự migration xác định nếu field nguồn cũng có thể vắng mặt.

Ví dụ:

    static String resolveDisplayName(
            DecodedField<String> displayName,
            String username) {
        if (displayName.present()) {
            if (displayName.value() == null) {
                throw new IllegalArgumentException(
                    "displayName không cho phép null"
                );
            }
            return displayName.value();
        }
        return username;
    }

Nếu username cũng absent, phải xử lý theo quy tắc required/default riêng. Không tạo chuỗi rỗng chỉ để tránh lỗi.

## 17. Default của collection và mutable object

Không chia sẻ một mutable default giữa nhiều object:

    // Không nên: nhiều record dùng chung cùng một list
    static final List<String> DEFAULT_TAGS = new ArrayList<>();

Thay vào đó, dùng immutable empty value hoặc tạo bản sao mới:

    static List<String> defaultTags() {
        return List.of();
    }

List.of() có từ Java 9. Với Java 8, dùng Collections.emptyList() cho collection không sửa được hoặc tạo new ArrayList<>() nếu model cần mutable list riêng.

Empty collection chỉ là default đúng nếu schema quy định “không có phần tử”. Nếu absent có nghĩa “chưa tải” còn empty có nghĩa “đã tải nhưng không có kết quả”, phải giữ hai trạng thái khác nhau.

## 18. Default không được che giấu corruption

Một field absent có thể hợp lệ trong schema cũ. Nhưng field bị thiếu do file bị cắt giữa chừng là corruption, không phải optional field.

Phải kiểm tra framing trước khi áp dụng default:

1. Xác minh file header và declared length.
2. Xác minh payload/record boundaries.
3. Xác minh checksum.
4. Parse danh sách field hiện diện.
5. Nếu record hoàn chỉnh nhưng không có optional field, áp dụng default.
6. Nếu record bị truncate hoặc checksum sai, từ chối record/file và đi vào recovery.

Không coi EOF bất ngờ là “field optional nên bỏ qua”. Chỉ omission nằm trong một record hoàn chỉnh mới được áp dụng default.

## 19. Migration schema khi muốn ghi default tường minh

Một migration có thể biến file schema 1 thành schema 2:

    schemaVersion: 1
    theme: light

Sau migration:

    schemaVersion: 2
    theme: light
    preferredLanguage: vi

Quy trình:

1. Đọc file cũ ở chế độ read-only.
2. Xác minh format version, length và checksum.
3. Parse theo schema 1.
4. Áp dụng default schema 1 đã định nghĩa.
5. Tạo model schema 2.
6. Ghi file tạm/generation mới.
7. Đọc lại và validate bằng parser schema 2.
8. Publish bằng atomic replace hoặc CURRENT pointer.
9. Giữ file cũ/backup theo retention.

Không sửa schemaVersion trong header rồi để nguyên payload cũ. Version mới chỉ được ghi sau khi nội dung đã được chuyển đổi đúng.

## 20. Ví dụ Java: migration bất biến

Ví dụ dùng model đơn giản:

    record SettingsV1(String theme, boolean notificationsEnabled) {}

    record SettingsV2(
        String theme,
        boolean notificationsEnabled,
        String preferredLanguage
    ) {}

    static SettingsV2 migrate(SettingsV1 old) {
        String language = "vi";
        return new SettingsV2(
            validateTheme(old.theme()),
            old.notificationsEnabled(),
            language
        );
    }

Hai khai báo record dùng cú pháp Java 16 trở lên. Với Java 8 hoặc Java 11, dùng các lớp immutable thông thường. Ví dụ giả định schema 1 không có field language và default schema 1 được cố định là "vi".

Migration không ghi trực tiếp vào file nguồn. Caller serialize SettingsV2 sang tệp tạm, force, validate rồi publish. Nếu migration thất bại, file V1 vẫn còn nguyên.

## 21. Thay đổi default mà không làm đổi dữ liệu cũ âm thầm

Giả sử default ban đầu của compressionEnabled là false, phiên bản sau muốn mặc định true.

Không nên đổi hằng số toàn cục rồi để mọi file thiếu field nhận true. Thay vào đó:

- Schema 1: absent nghĩa là false.
- Schema 2: writer ghi rõ true/false.
- Migration schema 1 sang 2 ghi compressionEnabled=false cho dữ liệu cũ.
- Các file schema 2 mới có thể dùng true làm giá trị UI mặc định cho record mới nếu đó là policy riêng.

Phân biệt default để diễn giải dữ liệu lịch sử với default cho bản ghi mới. Chúng có thể khác nhau nhưng phải được đặt tên và version hóa riêng.

## 22. Thêm field khi có nhiều writer cùng hoạt động

Trong giai đoạn rolling upgrade, V1 và V2 có thể cùng ghi vào một store. Cần xác định:

- V1 có bỏ qua field mới khi đọc không?
- V1 có bảo toàn unknown field khi ghi lại không?
- V2 có thể đọc file V1 đang được V1 cập nhật không?
- Có thời điểm nào V2 bắt đầu ghi format mà V1 không đọc được không?
- Rollback V2 có làm V1 ghi đè mất field mới không?

Một rollout an toàn thường chia giai đoạn:

1. Deploy reader tương thích trước, writer vẫn ghi format cũ.
2. Xác minh mọi reader đang chạy hiểu format mới hoặc giữ unknown fields.
3. Bật writer ghi field mới.
4. Theo dõi lỗi parse và migration.
5. Chỉ bỏ hỗ trợ format cũ sau khi dữ liệu đã được migrate và backup.

Nếu không thể đảm bảo compatibility trong rolling upgrade, dùng một maintenance window hoặc tách store/generation theo version.

## 23. Versioning record trong append-only log

Nếu field mới được thêm vào record log, mỗi record nên có type/version hoặc schema ID. Parser có thể chọn decoder theo version:

    recordType = 4
    recordVersion = 2
    payloadLength = 128

Record V1 không có field mới; decoder V2 áp dụng default V1. Record V2 chứa field tường minh. Không thay đổi cách diễn giải record V1 chỉ vì decoder mới có default khác.

Nếu log cần replay qua nhiều phiên bản, giữ decoder cho các version còn nằm trong retention hoặc chạy migration tạo log/generation mới. Truncate record cũ chỉ sau khi snapshot/checkpoint mới đã được publish bền vững và policy cho phép.

## 24. Versioning snapshot và manifest

Snapshot và manifest cũng cần schema version riêng. Thêm field như compressionAlgorithm, encryptionKeyId hoặc appliedThroughLsn phải có quy tắc default:

- Field absent trong snapshot cũ có nghĩa gì?
- Có thể suy ra từ format version không?
- Có field nào bắt buộc phải có từ một version nhất định?
- Nếu reader không hiểu field critical thì có được mở snapshot không?
- Migration snapshot có cần replay log lại hay không?

Không dùng default để bịa checkpoint. Nếu snapshot cũ không có applied position và không thể suy ra an toàn từ manifest/log, phải dùng recovery path phù hợp thay vì đoán.

## 25. Kiểm tra default trước khi ghi

Default chỉ giúp diễn giải file cũ; writer vẫn phải validate giá trị cuối cùng trước khi lưu:

- Kiểu dữ liệu đúng.
- Giá trị nằm trong miền cho phép.
- Enum được hỗ trợ.
- String đã chuẩn hóa theo quy tắc schema.
- Collection không vượt giới hạn.
- Các field có quan hệ với nhau thỏa invariant.

Ví dụ retentionDays phải nằm trong khoảng 1..3650. Nếu field absent và default là 30, kết quả 30 hợp lệ. Nếu file ghi explicit 0, không được thay bằng 30 trừ khi schema quy định 0 là sentinel.

## 26. Kiểm thử tương thích và default

Giữ golden fixtures được tạo bởi từng phiên bản:

| Fixture | Reader mới | Kết quả mong đợi |
| --- | --- | --- |
| V1 không có optional field | V2 | Dùng default V1 đã định nghĩa |
| V2 có field với giá trị | V2 | Giữ nguyên giá trị |
| V2 field absent | V2 | Dùng default V2 theo schema |
| V2 field explicit null | V2 | Chấp nhận hoặc reject theo contract |
| V2 field sai kiểu | V2 | Báo lỗi validation |
| V1 file bị truncate | V2 | Báo corruption, không dùng default |
| V1 record checksum sai | V2 | Từ chối record/file |
| V2 unknown field | V1 | Skip hoặc reject theo compatibility policy |
| V2 đọc rồi ghi lại bởi V1 | V2 | Unknown field phải được giữ hoặc thao tác bị từ chối |
| Migration V1 → V2 | V2 | Output hợp lệ, source không đổi |

Ngoài fixture, kiểm thử property:

- Đọc rồi ghi lại không làm thay đổi ý nghĩa field.
- Default không thay đổi giữa các lần đọc.
- Explicit false/zero/empty không bị thay bằng default.
- Unknown field được giữ nếu format yêu cầu.
- Migration lặp lại không tạo kết quả khác hoặc không chạy hai lần ngoài ý muốn.
- Crash trong lúc migration không làm mất file nguồn.

## 27. Kiểm thử migration và atomic publish

Chèn fault injection ở các điểm:

1. Sau khi đọc file nguồn.
2. Sau khi áp dụng default vào model.
3. Trong lúc serialize file mới.
4. Sau force file tạm.
5. Sau validation output.
6. Trước atomic replace/CURRENT update.
7. Sau publish nhưng trước cleanup.

Kết quả mong đợi:

- File nguồn vẫn đọc được nếu publish chưa commit.
- File tạm dở không được xem là file hiện hành.
- Pointer chỉ trỏ generation đã validate.
- Recovery có thể xác định migration đã commit hay chưa.
- Không có trường hợp schemaVersion mới nhưng payload vẫn theo layout cũ.

## 28. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi absent giống null | Mất ý nghĩa field | Giữ presence information |
| Coi absent giống false/0/empty | Mất lựa chọn explicit | Phân biệt absent và value |
| Đổi default toàn cục | File cũ đổi ý nghĩa khi đọc | Version hóa default hoặc migrate |
| Dùng current time làm default | Mỗi lần đọc có kết quả khác | Dùng default deterministic hoặc migration timestamp riêng |
| Deserialize trước kiểm tra framing | Có thể đọc file dở/hỏng | Validate length/checksum trước |
| Chèn field vào giữa positional record | Parser cũ lệch offset | Thêm ở cuối hoặc tạo format version mới |
| Tái sử dụng field ID | Reader cũ hiểu sai dữ liệu | Không tái sử dụng ID |
| Bỏ unknown field khi rewrite | Downgrade làm mất dữ liệu | Preserve raw fields hoặc từ chối ghi |
| Tự động rewrite khi đọc | Read path gây thay đổi dữ liệu | Tách migration thành thao tác rõ ràng |
| Đánh đồng default lịch sử với default bản ghi mới | Chính sách mới sửa nghĩa dữ liệu cũ | Định nghĩa riêng hai policy |

## 29. Checklist thêm một trường tùy chọn

- [ ] Xác định field là required, optional, nullable hay có ba trạng thái.
- [ ] Chọn field name/ID và wire type không xung đột.
- [ ] Định nghĩa ý nghĩa nghiệp vụ và miền giá trị.
- [ ] Chọn default deterministic, ổn định theo schema version.
- [ ] Quy định rõ absent, null, empty và explicit default.
- [ ] Xác định default áp dụng khi đọc hay qua migration.
- [ ] Kiểm tra backward và forward compatibility.
- [ ] Xác định cách xử lý unknown fields khi downgrade.
- [ ] Không thay đổi layout positional mà thiếu versioning.
- [ ] Validate file framing/checksum trước khi áp dụng default.
- [ ] Giữ source và backup khi migration.
- [ ] Ghi file mới qua temp/generation và atomic publish.
- [ ] Kiểm thử golden files của phiên bản cũ và mới.
- [ ] Fault-inject trong lúc migration và publish.
- [ ] Theo dõi lỗi version, default và migration trong vận hành.

Thêm trường tùy chọn an toàn đòi hỏi một hợp đồng rõ ràng về presence, null, default và version. Khi default được cố định theo schema, parser xác minh framing trước khi áp dụng, writer bảo toàn unknown fields hoặc từ chối downgrade, và migration được publish nguyên tử, chương trình có thể mở rộng định dạng tệp mà vẫn giữ nguyên ý nghĩa của dữ liệu đã lưu từ các phiên bản trước.
