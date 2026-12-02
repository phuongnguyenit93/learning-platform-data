# Bổ sung processor hoặc policy cho quy tắc metadata riêng

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Mở rộng backend  
> **Mục tiêu:** Xây dựng quy tắc metadata riêng cho Software Catalog bằng Catalog Processor và các cơ chế policy/validation của Backstage. Bài học hướng dẫn chuẩn hóa annotation, label, kiểm tra metadata theo loại entity, tạo relation, đăng ký backend module và kiểm thử quy tắc trước khi áp dụng cho toàn bộ developer portal.

## 1. Khi nào cần quy tắc metadata riêng?

Software Catalog cung cấp mô hình chung cho Component, API, Resource, System, User, Group và các entity khác. Mô hình chung giúp plugin Backstage hiểu và kết nối dữ liệu. Mỗi tổ chức vẫn có những quy tắc riêng, chẳng hạn:

- Component ở lifecycle production phải có runbook URL.
- Service thuộc miền thanh toán phải có nhãn team-area.
- API nội bộ phải khai báo mức phân loại dữ liệu.
- Component phải dùng annotation đúng namespace để liên kết tới CI/CD.
- Entity do template tạo ra phải có metadata phục vụ audit.
- Một số kind hoặc loại Component chỉ được phép xuất hiện khi có đủ trường nghiệp vụ.

Không nên để mỗi nhóm tự diễn giải các quy tắc này theo cách khác nhau. Một processor hoặc policy ở Catalog backend giúp áp dụng chúng nhất quán trong lúc entity được xử lý, kể cả khi dữ liệu đến từ Git, SCM discovery, provider hoặc API đăng ký Catalog.

Trong DEVOPS_BACKSTAGE, metadata có chất lượng giúp Software Catalog thể hiện ownership chính xác, Software Templates sinh entity theo chuẩn, TechDocs và plugin DevOps tìm đúng tài nguyên, còn các nhóm platform có thể kiểm tra mức độ tuân thủ trên toàn portal.

## 2. Catalog xử lý entity qua những giai đoạn nào?

Catalog không đưa descriptor vừa đọc lên API ngay lập tức. Entity đi qua ingestion, processing và stitching:

~~~mermaid
flowchart LR
  Source["Git / SCM / Provider"]
  Ingestion["Ingestion<br/>raw entity"]
  Policies["Baseline policies"]
  Pre["preProcessEntity<br/>normalize / enrich"]
  Validate["validateEntityKind<br/>check custom rules"]
  Post["postProcessEntity<br/>relations / child entities"]
  Stitch["Stitching"]
  API["Catalog API"]
  UI["Catalog / TechDocs / plugins"]

  Source --> Ingestion --> Policies --> Pre --> Validate --> Post --> Stitch --> API --> UI
~~~

- **Ingestion:** entity provider hoặc location processor đưa dữ liệu thô vào Catalog.
- **Policies:** áp dụng quy tắc nền về hình dạng và tính hợp lệ của entity.
- **Processing:** các Catalog Processor chuẩn hóa, kiểm tra, phân tích và có thể phát sinh relation hoặc entity con.
- **Stitching:** hợp nhất entity đã xử lý, relation và trạng thái lỗi thành kết quả cuối cùng.
- **Catalog API:** cung cấp entity đã hoàn tất cho Backstage UI và các plugin.

Entity chưa xuất hiện trong Catalog API cho tới khi hoàn tất processing và stitching. Vì vậy, một rule mới có thể khiến entity cũ chuyển sang trạng thái processing error nếu metadata hiện tại không đáp ứng quy tắc.

## 3. Chọn đúng cơ chế mở rộng

Backstage có nhiều điểm mở rộng liên quan đến metadata. Chọn theo loại quy tắc cần áp dụng:

| Nhu cầu | Cơ chế phù hợp | Phạm vi |
| --- | --- | --- |
| Bổ sung annotation hoặc label còn thiếu | CatalogProcessor.preProcessEntity | Chuẩn hóa/enrich entity |
| Bắt buộc field theo kind hoặc spec.type | CatalogProcessor.validateEntityKind | Quy tắc nghiệp vụ theo entity |
| Tạo relation hoặc entity con | CatalogProcessor.postProcessEntity | Graph và dữ liệu phát sinh |
| Điều chỉnh định dạng field envelope như metadata.name | catalogModelExtensionPoint.setFieldValidators | Validation định dạng field toàn Catalog |
| Khai báo baseline EntityPolicy | EntityPolicy với CatalogBuilder ở backend legacy | Policy áp dụng cho entity đầu vào |
| Giới hạn kind được phép ingest | catalog.rules | Allow-list kind |
| Kiểm soát ai được đọc/xóa/sửa entity | Permission policy | Authorization của request/API |
| Mô tả custom kind, schema và relation theo model | Catalog model layers | Model khai báo; hiện là Alpha |

Trong New Backend System, cách thông dụng để thêm quy tắc metadata theo nghiệp vụ là tạo Catalog Processor và đăng ký bằng catalogProcessingExtensionPoint. Nếu cần đổi validator cho field cơ sở, dùng catalogModelExtensionPoint. Hai extension point này không cung cấp phương thức addEntityPolicy; CatalogBuilder.addEntityPolicy() thuộc cách cấu hình CatalogBuilder của backend legacy.

## 4. Phân biệt EntityPolicy, CatalogProcessor và PermissionPolicy

Ba tên gọi có chữ policy hoặc processor nhưng giải quyết vấn đề khác nhau:

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| EntityPolicy | Entity có đáp ứng baseline về shape/validation khi đi vào Catalog không? | Chuẩn hóa namespace hoặc từ chối metadata không hợp lệ |
| CatalogProcessor | Cần chuẩn hóa, kiểm tra hoặc bổ sung dữ liệu gì trong các bước xử lý entity? | Component production phải có runbook |
| PermissionPolicy | Người dùng hiện tại có được phép thực hiện hành động trên entity không? | Chỉ owner được xóa Component |
| catalog.rules | Catalog được ingest những kind nào? | Cho phép Component, API, Template |

EntityPolicy không phải cơ chế phân quyền người dùng. PermissionPolicy cũng không phải nơi kiểm tra cấu trúc catalog-info.yaml. Không dùng một loại policy để thay thế loại còn lại.

## 5. Thiết kế metadata theo quy ước của tổ chức

Trước khi viết processor, xác định field nào nên dùng annotation, label hay spec:

| Vị trí | Mục đích | Ví dụ |
| --- | --- | --- |
| metadata.annotations | Liên kết plugin, hệ thống ngoài hoặc thông tin tích hợp | Runbook URL, dashboard URL, CI project key |
| metadata.labels | Phân loại và lọc entity | Team area, data tier, criticality |
| spec | Thuộc tính nghiệp vụ của kind | Type, lifecycle, owner, system |
| metadata.links | Link hiển thị trực tiếp cho người dùng | Runbook, architecture doc, migration guide |

Ví dụ Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý giao dịch thanh toán
  annotations:
    company.com/runbook-url: https://docs.example.com/payments/runbook
    company.com/data-classification: confidential
  labels:
    company.com/team-area: payments
    company.com/criticality: tier-1
  links:
    - url: https://docs.example.com/payments/runbook
      title: Operations runbook
      type: runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

Một số nguyên tắc:

- Dùng prefix thuộc domain của tổ chức cho annotation và label riêng, ví dụ company.com/....
- Không dùng prefix backstage.io cho field do tổ chức tự định nghĩa; prefix đó dành cho Backstage.
- Annotation thường dùng cho plugin hoặc integration cần đọc giá trị cụ thể.
- Label phù hợp cho phân loại, lọc và truy vấn.
- Giữ spec.owner là quan hệ ownership có thẩm quyền; không ghi đè owner bằng suy đoán từ tên repository.
- Không đưa token, secret, thông tin cá nhân hoặc dữ liệu nhạy cảm vào annotation/label.
- Chỉ thêm field riêng vào spec khi đó thực sự là thuộc tính của domain và có quy ước consumer rõ ràng.

Backstage cho phép thêm annotation và label tùy chỉnh. Hãy đặt tên có namespace để tránh xung đột với plugin hoặc model mới trong tương lai.

## 6. Hiểu các bước của CatalogProcessor

CatalogProcessor có một số method tùy chọn. Ba method thường dùng nhất:

| Method | Thời điểm | Công việc |
| --- | --- | --- |
| preProcessEntity | Sau ingestion, trước validation | Chuẩn hóa hoặc bổ sung metadata |
| validateEntityKind | Sau pre-processing và basic validation | Xác nhận kind và áp dụng quy tắc riêng |
| postProcessEntity | Sau khi entity hợp lệ | Emit relation, metadata hoặc child entity |

Các method khác:

- getProcessorName() trả về tên duy nhất; đây là method bắt buộc.
- getPriority() điều chỉnh thứ tự processor; mặc định là 20, số nhỏ hơn chạy sớm hơn.
- readLocation() đọc một loại location tùy chỉnh. Đây không phải lựa chọn mặc định để áp dụng metadata rule.

Catalog gọi các processor theo processing loop. Mỗi processor chạy trên mọi entity ở các bước mà nó triển khai; vì vậy cần kiểm tra kind sớm và trả entity nguyên trạng nếu không áp dụng.

## 7. Scaffold backend module cho Catalog Processor

Backstage CLI có template tạo processor module:

~~~bash
yarn new --select catalog-processor-module
~~~

Ví dụ cấu trúc package:

~~~text
plugins/
└── catalog-backend-module-metadata-rules/
    ├── package.json
    └── src/
        ├── index.ts
        ├── module.ts
        └── processor/
            ├── ComponentMetadataProcessor.ts
            └── ComponentMetadataProcessor.test.ts
~~~

Module gắn với plugin catalog. Nó phụ thuộc extension point mà Catalog plugin cung cấp, sau đó đăng ký processor.

Việc tách thành module giúp quy tắc metadata có package, test và phiên bản riêng. Các module khác có thể mở rộng Catalog mà không cần sửa trực tiếp code của Catalog backend.

## 8. Chuẩn hóa metadata bằng preProcessEntity

Ví dụ sau tự bổ sung label company.com/team-area từ tên Component nếu label chưa được khai báo. Nếu descriptor đã có giá trị, processor giữ nguyên giá trị đó để owner có thể override quy tắc mặc định.

~~~typescript
import type { Entity } from '@backstage/catalog-model';
import type { CatalogProcessor } from '@backstage/plugin-catalog-node';

const TEAM_AREA_LABEL = 'company.com/team-area';

export class ComponentMetadataProcessor implements CatalogProcessor {
  getProcessorName(): string {
    return 'ComponentMetadataProcessor';
  }

  async preProcessEntity(entity: Entity): Promise<Entity> {
    if (entity.kind !== 'Component') {
      return entity;
    }

    if (entity.metadata.labels?.[TEAM_AREA_LABEL]) {
      return entity;
    }

    const teamArea = entity.metadata.name.split('-')[0];

    if (!teamArea) {
      return entity;
    }

    return {
      ...entity,
      metadata: {
        ...entity.metadata,
        labels: {
          ...entity.metadata.labels,
          [TEAM_AREA_LABEL]: teamArea,
        },
      },
    };
  }
}
~~~

Ví dụ payments-checkout-api nhận label company.com/team-area: payments.

Điểm cần giữ:

- Kiểm tra kind trước khi xử lý.
- Chỉ bổ sung khi field chưa có giá trị.
- Giữ nguyên các label/annotation khác bằng object spread.
- Không thay kind, apiVersion, metadata.namespace hoặc metadata.name.
- Logic phải idempotent: chạy nhiều lần không làm metadata thay đổi liên tục.
- Chỉ suy ra giá trị từ quy ước tên nếu quy ước đó được tổ chức thống nhất.

## 9. Kiểm tra quy tắc nghiệp vụ bằng validateEntityKind

Giả sử tổ chức quy định mọi Component ở lifecycle production phải có runbook HTTPS. Đây là rule riêng của DEVOPS_BACKSTAGE, không phải schema bắt buộc chung của Backstage.

Có thể bổ sung method vào cùng processor:

~~~typescript
async validateEntityKind(entity: Entity): Promise<boolean> {
  if (entity.kind !== 'Component') {
    return false;
  }

  if (entity.spec?.lifecycle === 'production') {
    const runbookUrl =
      entity.metadata.annotations?.['company.com/runbook-url'];

    if (!runbookUrl) {
      throw new Error(
        'Production Components must define company.com/runbook-url',
      );
    }

    let parsedUrl: URL;

    try {
      parsedUrl = new URL(runbookUrl);
    } catch {
      throw new Error(
        'company.com/runbook-url must be a valid URL',
      );
    }

    if (parsedUrl.protocol !== 'https:') {
      throw new Error(
        'company.com/runbook-url must use HTTPS',
      );
    }
  }

  return true;
}
~~~

Ý nghĩa giá trị trả về:

- true: processor nhận diện kind này và entity hợp lệ theo rule của nó.
- false: processor không xử lý kind này, để processor khác kiểm tra.
- Throw error: processor nhận diện entity nhưng entity vi phạm quy tắc.

Không trả false khi Component thiếu runbook. Điều đó có nghĩa processor không nhận diện entity, chứ không phải từ chối entity. Hãy throw error để Catalog ghi nhận processing error.

## 10. Bổ sung relation bằng postProcessEntity

Nếu tổ chức muốn mô hình hóa quan hệ riêng, processor có thể emit relation sau khi entity đã hợp lệ. Ví dụ Component khai báo spec.maintainer để chỉ Group chịu trách nhiệm duy trì service, tách khỏi spec.owner.

~~~typescript
import {
  getCompoundEntityRef,
  parseEntityRef,
} from '@backstage/catalog-model';
import {
  processingResult,
  type CatalogProcessor,
  type CatalogProcessorEmit,
} from '@backstage/plugin-catalog-node';
import type { Entity } from '@backstage/catalog-model';
import type { LocationSpec } from '@backstage/plugin-catalog-common';

export class MaintainerRelationProcessor implements CatalogProcessor {
  getProcessorName(): string {
    return 'MaintainerRelationProcessor';
  }

  async postProcessEntity(
    entity: Entity,
    _location: LocationSpec,
    emit: CatalogProcessorEmit,
  ): Promise<Entity> {
    if (entity.kind !== 'Component') {
      return entity;
    }

    const maintainer = entity.spec?.maintainer;

    if (typeof maintainer === 'string') {
      emit(
        processingResult.relation({
          source: getCompoundEntityRef(entity),
          type: 'maintainedBy',
          target: parseEntityRef(maintainer, {
            defaultKind: 'Group',
            defaultNamespace: 'default',
          }),
        }),
      );
    }

    return entity;
  }
}
~~~

Relation là cạnh có hướng từ source tới target. Nếu Group đích chưa tồn tại, relation có thể trở thành dangling relation; hãy xác minh entity reference và đồng bộ User/Group trước hoặc cùng lúc.

Relation tùy chỉnh không tự động tạo quan hệ ngược. Nếu cần Catalog graph có cả hai chiều, khai báo relation pair trong Catalog model layer tương ứng. Model layers hiện là tính năng Alpha, vì vậy cần kiểm tra API version trước khi dùng.

## 11. Đăng ký processor bằng New Backend System

Tạo module cho Catalog plugin:

~~~typescript
import {
  createBackendModule,
} from '@backstage/backend-plugin-api';

import {
  catalogProcessingExtensionPoint,
} from '@backstage/plugin-catalog-node';

import {
  ComponentMetadataProcessor,
} from './processor/ComponentMetadataProcessor';

export const catalogModuleMetadataRules = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'metadata-rules',

  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
      },

      async init({ catalog }) {
        catalog.addProcessor(
          new ComponentMetadataProcessor(),
        );
      },
    });
  },
});
~~~

Đăng ký cả Catalog backend và module trong backend entrypoint:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));

backend.add(
  import('@internal/plugin-catalog-backend-module-metadata-rules'),
);

backend.start();
~~~

Các điểm quan trọng:

- pluginId: 'catalog' xác định plugin mà module mở rộng.
- moduleId phải duy nhất trong Catalog plugin.
- Module phụ thuộc catalogProcessingExtensionPoint.
- catalog.addProcessor() đăng ký processor vào processing chain.
- Backend phải cài cả Catalog plugin và module tùy chỉnh.

Trong New Backend System, module mở rộng plugin thông qua extension point. Không import trực tiếp implementation nội bộ của Catalog backend để tự sửa processing loop.

## 12. Điều chỉnh thứ tự và trạng thái processor

Processor mặc định có priority 20. Số nhỏ hơn chạy sớm hơn. Điều này hữu ích khi processor B cần đọc annotation mà processor A vừa bổ sung.

Ví dụ cấu hình:

~~~yaml
catalog:
  processorOptions:
    ComponentMetadataProcessor:
      disabled: false
      priority: 15
~~~

disabled cho phép tắt processor theo cấu hình; priority điều chỉnh thứ tự chạy. Tên key phải trùng với kết quả getProcessorName() của processor.

Tất cả processor vẫn chạy theo cùng Catalog processing loop. catalog.processingInterval điều khiển chu kỳ xử lý entity; không có frequency riêng cho từng processor. Trước khi thay đổi priority, xác định dependency giữa các processor và kiểm tra thứ tự thực tế khi có nhiều module.

## 13. EntityPolicy và CatalogBuilder ở backend legacy

EntityPolicy là abstraction để kiểm tra hoặc biến đổi entity khi entity đi vào Catalog. Interface có method:

~~~typescript
type EntityPolicy = {
  enforce(entity: Entity): Promise<Entity | undefined>;
};
~~~

Policy có thể trả entity ban đầu, trả entity đã biến đổi hoặc throw error để từ chối entity. Giá trị undefined thể hiện policy không xử lý entity đó.

Với backend legacy dùng CatalogBuilder, có thể thêm policy:

~~~typescript
const builder = await CatalogBuilder.create(env);

builder.addEntityPolicy(
  new RequireProductionRunbookPolicy(),
);
~~~

addEntityPolicy() bổ sung policy vào tập policy hiện có. replaceEntityPolicies() thay toàn bộ tập policy mặc định; thao tác này có rủi ro cao vì có thể loại bỏ những kiểm tra nền tảng của Catalog.

Trong New Backend System, extension point công khai hiện tại của Catalog cung cấp catalogProcessingExtensionPoint để thêm processor và catalogModelExtensionPoint để cấu hình model/field validators. Các extension point này không có method addEntityPolicy. Vì vậy, nếu đang dùng New Backend System và cần rule riêng theo entity, hãy triển khai rule bằng CatalogProcessor.validateEntityKind. Chỉ dùng CatalogBuilder.addEntityPolicy() khi ứng dụng còn dùng kiến trúc CatalogBuilder legacy và API tương ứng được phiên bản của dự án hỗ trợ.

## 14. Điều chỉnh field format bằng catalogModelExtensionPoint

Một số quy tắc không thuộc nghiệp vụ của Component mà thuộc format chung của entity envelope, ví dụ giới hạn ký tự cho metadata.name. Trong New Backend System, có thể cấu hình field validator qua catalogModelExtensionPoint.

Ví dụ:

~~~typescript
import { createBackendModule } from '@backstage/backend-plugin-api';
import {
  catalogModelExtensionPoint,
} from '@backstage/plugin-catalog-node/alpha';

export const catalogNameFormatModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'name-format',

  register(env) {
    env.registerInit({
      deps: {
        catalogModel: catalogModelExtensionPoint,
      },

      async init({ catalogModel }) {
        catalogModel.setFieldValidators({
          isValidEntityName(value) {
            return (
              typeof value === 'string' &&
              value.length >= 1 &&
              value.length <= 63 &&
              /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value)
            );
          },
        });
      },
    });
  },
});
~~~

Đây là ví dụ minh họa quy tắc tên entity chỉ gồm chữ thường, số và dấu gạch nối. Nó ảnh hưởng tới field format chung, không chỉ riêng Component.

Thay đổi validator có thể khiến entity cũ không còn hợp lệ và không thể cập nhật. Trước khi bật rule:

1. Kiểm tra toàn bộ entity hiện có có đáp ứng format mới không.
2. Lập danh sách entity sẽ bị ảnh hưởng.
3. Sửa dữ liệu nguồn trước khi triển khai validator.
4. Chạy kiểm thử với dữ liệu đại diện và dữ liệu biên.
5. Triển khai theo môi trường và theo dõi processing errors.

Đừng dùng field validator để kiểm tra rule như “Component production phải có runbook”; đó là kiểm tra nghiệp vụ theo kind, phù hợp với processor.

## 15. Phân biệt catalog.rules với metadata validation

catalog.rules quy định kind nào được phép ingest. Ví dụ:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Template
        - User
        - Group
~~~

Mặc định Catalog chỉ cho phép một tập kind cơ bản như Component, API và Location. Khi muốn ingest kind khác, cần khai báo rule phù hợp.

catalog.rules không kiểm tra annotation nào bắt buộc, URL có dùng HTTPS hay label có đúng taxonomy không. Những quy tắc đó cần processor, schema hoặc policy phù hợp.

Không mở rộng allow-list chỉ để bỏ qua lỗi metadata. Việc cho phép một kind được ingest và việc entity thuộc kind đó hợp lệ là hai bước khác nhau.

## 16. Khi nào cần custom kind hoặc Catalog model layer?

Nếu chỉ cần thêm metadata cho Component, ưu tiên annotation, label hoặc một field spec có quy ước rõ. Không tạo kind mới chỉ để tránh viết một processor nhỏ.

Khi cần một khái niệm thực sự khác, ví dụ Technology, DataProduct hoặc DeploymentEnvironment, hãy xác định:

- Kind có schema riêng và owner rõ ràng không?
- Plugin nào cần đọc kind đó?
- Entity reference và namespace được đặt ra sao?
- Relation nào kết nối kind mới với Component, Resource hoặc System?
- Các plugin hiện hữu có hiểu kind mới không?

Catalog model layers cho phép khai báo kind, JSON Schema, relation pairs, annotation và label theo mô hình. Đây là tính năng Alpha và dùng các export từ /alpha. Nếu không đăng ký model source, Catalog tiếp tục hành xử theo mô hình hiện có.

Khi đã đăng ký model source, model-driven processor có thể thay built-in kinds processor. Vì vậy cần bảo đảm model layer bao gồm default model hoặc dùng helper được Backstage cung cấp để bổ sung layer vào default model. Không tạo model source rỗng khiến các built-in kind biến mất khỏi validation.

## 17. Tránh gọi hệ thống ngoài trong mỗi processing cycle

Processor được gọi lặp lại trên mọi entity trong mỗi processing cycle. Một lời gọi HTTP chậm tới HR, SCM hoặc CMDB có thể làm chậm toàn bộ Catalog processing loop.

Quy tắc thực tế:

- Nếu dữ liệu đã nằm trong entity hoặc descriptor, dùng preProcessEntity.
- Nếu cần validate cấu trúc, dùng validateEntityKind.
- Nếu cần emit relation từ dữ liệu hiện có, dùng postProcessEntity.
- Nếu cần đồng bộ dữ liệu từ hệ thống ngoài theo lịch/webhook, ưu tiên Entity Provider.
- Chỉ gọi API ngoài từ processor khi không thể dùng provider và có cache/ETag, timeout, back-off rõ ràng.

CatalogProcessorCache cho phép lưu dữ liệu giữa các lần xử lý của cùng entity. Nếu dùng cache, đặt cache key có version để tránh đọc dữ liệu cũ sau khi thay đổi cấu trúc cache. Cache không thay thế cơ chế đồng bộ nguồn và không nên che giấu lỗi xác thực quan trọng.

## 18. Hiểu lỗi processing và ảnh hưởng đến entity đã có

Nếu processor throw error trong validation, Catalog ghi nhận processing error cho entity. Entity không được cập nhật thành bản hợp lệ mới cho tới khi lỗi được sửa.

Khi entity trước đó đã được xử lý thành công, lỗi processing mới không làm bản cuối cùng đã error-free bị thay thế bằng dữ liệu lỗi. Điều này giúp Catalog không công bố trạng thái metadata sai như thể đã hợp lệ, đồng thời cho operator thấy entity đang có vấn đề.

Một số nguyên tắc:

- Không bắt mọi lỗi rồi trả entity nguyên trạng nếu rule đó bắt buộc phải được thực thi.
- Không biến lỗi nguồn tạm thời thành metadata hợp lệ giả.
- Không xóa entity bằng processor; processor không trực tiếp xóa entity.
- Nếu processor ngừng emit child entity, child có thể trở thành orphan và được xử lý theo orphanStrategy.
- Theo dõi processing error events và trạng thái lỗi trên entity page.

Nếu rule mới nghiêm ngặt hơn dữ liệu đang tồn tại, hãy làm sạch descriptor trước hoặc triển khai theo từng giai đoạn. Bật rule cho toàn Catalog ngay có thể tạo nhiều processing errors cùng lúc.

## 19. Kiểm thử processor và policy

Kiểm thử nên tập trung vào cả dữ liệu hợp lệ, dữ liệu không hợp lệ và hành vi khi chạy lặp:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Entity không phải Component | Processor trả nguyên trạng hoặc false ở validation |
| Component đã có team-area label | Giữ nguyên giá trị được khai báo |
| Component thiếu label nhưng tên đúng quy ước | Processor bổ sung label |
| Component production có HTTPS runbook | Validation thành công |
| Component production thiếu runbook | Validation throw error |
| Runbook dùng HTTP hoặc URL sai | Validation throw error |
| Component staging thiếu runbook | Không áp dụng production-only rule |
| Entity xử lý nhiều lần | Metadata không bị thay đổi lặp hoặc nhân đôi |
| Relation trỏ tới Group tồn tại | Relation xuất hiện trong Catalog graph |
| Relation trỏ tới Group không tồn tại | Phát hiện dangling relation trong kiểm thử |

Ví dụ unit test:

~~~typescript
import type { Entity } from '@backstage/catalog-model';
import { describe, expect, it } from '@jest/globals';

import { ComponentMetadataProcessor } from './ComponentMetadataProcessor';

describe('ComponentMetadataProcessor', () => {
  const processor = new ComponentMetadataProcessor();

  it('adds a team area label when missing', async () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: {
        name: 'payments-checkout-api',
      },
      spec: {
        type: 'service',
        lifecycle: 'production',
        owner: 'group:default/payments',
      },
    } as Entity;

    const result = await processor.preProcessEntity(entity);

    expect(result.metadata.labels?.['company.com/team-area'])
      .toBe('payments');
  });

  it('preserves an explicitly declared label', async () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: {
        name: 'payments-checkout-api',
        labels: {
          'company.com/team-area': 'commerce-platform',
        },
      },
      spec: {
        type: 'service',
        lifecycle: 'production',
        owner: 'group:default/payments',
      },
    } as Entity;

    const result = await processor.preProcessEntity(entity);

    expect(result.metadata.labels?.['company.com/team-area'])
      .toBe('commerce-platform');
  });
});
~~~

Trong test thực tế, khai báo fixture với kiểu Entity hoặc helper fixture của dự án để TypeScript kiểm tra đầy đủ shape. Bổ sung test cho validateEntityKind, module registration và kết quả sau khi entity được Catalog xử lý.

## 20. Troubleshooting các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Processor không chạy | Module chưa được thêm vào backend | Kiểm tra backend.add(...) và package entrypoint |
| Processor không được gọi | Sai pluginId hoặc extension point | Dùng pluginId: catalog và catalogProcessingExtensionPoint |
| Entity bị processing error | Rule throw error hoặc entity không hợp lệ | Đọc error trên entity và kiểm tra descriptor |
| Label bị ghi đè | Processor không kiểm tra giá trị có sẵn | Chỉ bổ sung khi label chưa tồn tại |
| Metadata bị nhân đôi hoặc đổi liên tục | Logic không idempotent | Tạo kết quả ổn định và tránh append lặp |
| API ngoài làm Catalog chậm | Processor gọi remote API cho mọi entity | Chuyển sang provider hoặc dùng cache/ETag |
| Custom policy không được áp dụng | Đang dùng New Backend System nhưng code dùng CatalogBuilder legacy | Đăng ký processor qua extension point hiện hành |
| Tất cả entity lỗi sau khi đổi name validator | Field validator mới loại entity cũ | Audit và chuẩn hóa dữ liệu trước rollout |
| Kind mới không được ingest | catalog.rules chưa cho phép kind | Bổ sung allow-list có kiểm soát |
| Permission policy không sửa được metadata | Dùng sai cơ chế | Dùng Catalog Processor hoặc validator |
| Relation không hiển thị ngược | Chưa khai báo relation pair/model layer | Bổ sung relation pair nếu cần inverse relation |
| Entity con thành orphan | Processor không còn emit entity con | Kiểm tra logic emit và orphanStrategy |
| Processor chạy sai thứ tự | Priority hoặc module registration order không phù hợp | Kiểm tra getPriority() và catalog.processorOptions |

## 21. Bài thực hành: áp dụng metadata policy cho Payments API

### Tình huống

Platform team muốn mọi Component production phải có runbook HTTPS, đồng thời mỗi Component có label team-area để các plugin DevOps lọc theo nhóm.

### Bước 1 — Xác định quy tắc

- Component production bắt buộc có company.com/runbook-url.
- Runbook URL phải dùng HTTPS.
- Component thiếu company.com/team-area được bổ sung từ tên entity.
- Nếu descriptor đã khai báo team-area thì giữ nguyên.
- spec.owner tiếp tục là nguồn ownership chính.

### Bước 2 — Chuẩn bị descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-checkout-api
  annotations:
    company.com/runbook-url: https://docs.example.com/payments/runbook
  labels:
    company.com/criticality: tier-1
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

### Bước 3 — Tạo và đăng ký processor

- Scaffold package bằng yarn new --select catalog-processor-module.
- Implement preProcessEntity để bổ sung team-area.
- Implement validateEntityKind để kiểm tra production runbook.
- Đăng ký processor trong module có pluginId: catalog.
- Thêm module vào backend entrypoint.

### Bước 4 — Kiểm thử

- Descriptor production có runbook HTTPS phải xử lý thành công.
- Bỏ annotation runbook để xác nhận validation thất bại.
- Đổi URL thành HTTP để xác nhận validation thất bại.
- Chuyển lifecycle thành staging để xác nhận rule production-only không áp dụng.
- Khai báo sẵn team-area khác với giá trị suy ra để xác nhận processor không ghi đè.
- Chạy lại processing để xác nhận metadata ổn định.

### Bước 5 — Rollout

- Audit các Component production hiện có.
- Bổ sung runbook URL trong repository trước khi bật rule.
- Deploy module ở môi trường thử nghiệm.
- Theo dõi processing errors và entity status.
- Mở rộng rollout sau khi dữ liệu hiện hữu đã đáp ứng rule.

## 22. Checklist trước khi đưa metadata rule vào production

- [ ] Quy tắc có owner và mục đích rõ ràng.
- [ ] Chọn đúng giữa processor, EntityPolicy, field validator, Catalog rule và PermissionPolicy.
- [ ] Annotation/label riêng có prefix domain của tổ chức.
- [ ] Không sử dụng prefix backstage.io cho metadata riêng.
- [ ] Không lưu secret hoặc PII trong annotation/label.
- [ ] preProcessEntity chỉ enrich khi cần và giữ giá trị do owner khai báo.
- [ ] validateEntityKind trả false cho kind không xử lý và throw khi entity vi phạm rule.
- [ ] postProcessEntity chỉ emit relation/child entity có định danh hợp lệ.
- [ ] Processor không sửa identity fields của entity.
- [ ] Logic processor idempotent.
- [ ] Không gọi API ngoài chậm trong mỗi processing cycle.
- [ ] Dùng provider nếu cần đồng bộ dữ liệu ngoài theo lịch hoặc event.
- [ ] Processor được đăng ký qua module và extension point đúng.
- [ ] getProcessorName() ổn định, duy nhất.
- [ ] Priority được kiểm tra nếu processor phụ thuộc processor khác.
- [ ] Không thay toàn bộ EntityPolicy mặc định nếu không có lý do và kiểm thử đầy đủ.
- [ ] Field validators được rollout sau khi audit entity hiện có.
- [ ] catalog.rules chỉ được dùng để kiểm soát kind allow-list.
- [ ] Có unit test cho valid/invalid entity và giá trị metadata đã khai báo.
- [ ] Có integration test qua Catalog API và processing status.
- [ ] Có dashboard/alert cho processing errors sau rollout.
- [ ] Có kế hoạch sửa dữ liệu nguồn nếu rule mới làm entity cũ không hợp lệ.

## Tài liệu tham khảo

- [Backstage — Custom Processors](https://backstage.io/docs/next/features/software-catalog/external-integrations/processors/): lifecycle processor, preProcessEntity, validateEntityKind, postProcessEntity, priority và cache.
- [Backstage — Extending the Model](https://backstage.io/docs/features/software-catalog/extending-the-model/): annotation, label, relation, field validators và mở rộng entity model.
- [Backstage — Catalog Configuration](https://backstage.io/docs/next/features/software-catalog/configuration/): processor options, priority và catalog.rules.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend module và extension point.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, stitching, processing errors và orphaning.
- [Backstage API — EntityPolicy](https://backstage.io/api/stable/types/_backstage_catalog-model.index.EntityPolicy.html): contract enforce(entity).
- [Backstage — Catalog Model Layers](https://backstage.io/docs/next/features/software-catalog/catalog-model-layers/): schema-based model và relation pairs (Alpha).

> **Lưu ý phiên bản:** Ví dụ chính dùng New Backend System và Catalog Processor module. catalogModelExtensionPoint hiện được import từ /alpha; Catalog model layers cũng là Alpha. EntityPolicy/CatalogBuilder.addEntityPolicy() được trình bày trong phạm vi backend legacy; hãy đối chiếu API package trong lockfile trước khi áp dụng.
